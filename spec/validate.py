#!/usr/bin/env python3
"""Validate draft artifacts. This is NOT a cryptographic or system conformance test."""
from pathlib import Path
from collections import Counter
import copy, hashlib, json, re
from datetime import datetime
from jsonschema import Draft202012Validator, FormatChecker, ValidationError
P=Path(__file__).resolve().parent

def load(name): return json.loads((P/name).read_text(encoding='utf-8'))
def check(x, msg):
    if not x: raise AssertionError(msg)
def digest(x): return 'sha256:'+hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
schema=load('schemas/paos-core.schema.json')
contract=load('contract.json')
fixture=load('examples/domain-fixture.json')
tests=load('tests/acceptance.json')['cases']
Draft202012Validator.check_schema(schema)
v=Draft202012Validator(schema,format_checker=FormatChecker())
rows=fixture['records']; check(fixture['fixture_only'],'fixture flag')
for r in rows: v.validate(r)
byid={r['id']:r for r in rows}
check(len(byid)==len(rows),'duplicate record IDs')
print(f'PASS schema: {len(rows)} fictional records, {len(contract["record_kinds"])} record types')
def lookup(i,k=None,d=None):
    r=byid.get(i); check(r is not None,f'unknown ref {i}')
    check(k is None or r['kind']==k,f'wrong kind {i} expected {k}')
    check(d is None or r.get('domain_id')==d,f'domain mismatch {i} expected {d}')
    return r
members={(r['domain_id'],r['principal_id']) for r in rows if r['kind']=='membership' and r['status']=='active'}
for r in rows:
    d=r.get('domain_id'); k=r['kind']
    if d: lookup(d,'domain')
    if k=='principal' and r['home_domain_id']: lookup(r['home_domain_id'],'domain')
    elif k=='domain':
        a=lookup(r['authority_node_id'],'device'); check(a['profile']=='full','authority not Full')
        check(any(b['domain_id']==r['id'] and 'authority' in b['roles'] for b in a['role_bindings']),'authority role mismatch')
        for i in r['owner_ids']:
            lookup(i,'principal'); check((r['id'],i) in members,'owner membership')
    elif k=='membership': lookup(r['principal_id'],'principal')
    elif k=='device':
        p=lookup(r['principal_id'],'principal'); check(p['principal_type']=='device','device principal type')
        check(set(contract['profiles'][r['profile']]['required_features'])<=set(r['features']),'required profile features missing')
        for b in r['role_bindings']:
            lookup(b['domain_id'],'domain'); check((b['domain_id'],r['principal_id']) in members,'device membership')
        for c in r['capability_ids']: check(lookup(c,'capability')['provider_id']==p['id'],'cap provider mismatch')
    elif k=='capability':
        lookup(r['provider_id'],'principal'); check((d,r['provider_id']) in members,'provider not enrolled')
        Draft202012Validator.check_schema(r['input_schema']); Draft202012Validator.check_schema(r['output_schema'])
    elif k=='grant':
        for f in ('issuer_id','subject_id','audience_id'):
            lookup(r[f],'principal'); check((d,r[f]) in members,f'grant {f} not member')
        domain=lookup(d,'domain'); authority=lookup(domain['authority_node_id'],'device')
        check(r['issuer_id']==authority['principal_id'],'fixture issuer mismatch')
        check(r['policy_epoch']==domain['policy_epoch'] and r['authority_term']==domain['authority_term'],'stale grant')
        check(datetime.fromisoformat(r['not_before'])<datetime.fromisoformat(r['expires_at']),'bad grant window')
        check(set(r['capability_versions'])==set(r['capability_ids']),'grant version map mismatch')
        for c in r['capability_ids']:
            cap=lookup(c,'capability',d); check(cap['provider_id']==r['audience_id'],'grant audience mismatch'); check(cap['version']==r['capability_versions'][c],'grant version mismatch')
        for rid in r['resource_ids']: lookup(rid,'resource',d)
        if r['parent_grant_id']: lookup(r['parent_grant_id'],'grant',d)
    elif k=='resource':
        lookup(r['owner_id'],'principal'); check((d,r['owner_id']) in members,'resource owner not member')
    elif k=='memory':
        lookup(r['resource_id'],'resource',d); lookup(r['author_id'],'principal')
        for s in r['source_refs']: lookup(s,'resource',d)
    elif k=='task':
        lookup(r['owner_id'],'principal'); check((d,r['owner_id']) in members,'task owner membership')
    elif k=='run':
        lookup(r['task_id'],'task',d)
        if r['harness_id']: lookup(r['harness_id'],'principal')
        if r['owner_node_id']: lookup(r['owner_node_id'],'device')
        if r['checkpoint_id']: check(lookup(r['checkpoint_id'],'checkpoint',d)['run_id']==r['id'],'checkpoint points elsewhere')
    elif k=='invocation':
        run=lookup(r['run_id'],'run',d); cap=lookup(r['capability_id'],'capability',d); grant=lookup(r['grant_id'],'grant',d)
        check(r['actor_id']==grant['subject_id'] and cap['id'] in grant['capability_ids'],'invocation outside grant')
        check(r['capability_version']==cap['version']==grant['capability_versions'][cap['id']],'invocation version mismatch')
        check(r['fencing_token']==run['fencing_token'],'fixture fencing mismatch')
        check(r['arguments_digest']==digest(r['arguments']),'fixture argument digest mismatch')
        check(grant['not_before']<=r['created_at']<=grant['expires_at'],'fixture invocation outside grant time')
        Draft202012Validator(cap['input_schema'],format_checker=FormatChecker()).validate(r['arguments'])
        if r['status']=='succeeded': Draft202012Validator(cap['output_schema'],format_checker=FormatChecker()).validate(r['result'])
    elif k=='event': lookup(r['source_id'],'principal'); lookup(r['correlation_id'],d=d)
    elif k=='checkpoint':
        lookup(r['run_id'],'run',d); res=lookup(r['resource_id'],'resource',d); check(r['digest']==res['digest'],'checkpoint digest mismatch')
        for i in r['outstanding_invocation_ids']: lookup(i,'invocation',d)
    elif k=='transaction':
        inv=lookup(r['invocation_id'],'invocation',d); cap=lookup(inv['capability_id'],'capability',d)
        check(r['mock'] and cap['provider_id']==r['provider_id'],'transaction mock/provider mismatch')
        check(inv['idempotency_key']==r['idempotency_key'],'transaction key mismatch')
        for i in r['approved_by']: check((d,i) in members,'approver not a member')
        if r['receipt_resource_id']: lookup(r['receipt_resource_id'],'resource',d)
        if r['status']=='settled': check(r['receipt_resource_id'] is not None and len(r['approved_by'])>=2,'mock transaction evidence missing')
    elif k=='package':
        lookup(r['publisher_id'],'principal'); [lookup(i,'capability',d) for i in r['capability_ids']]; [lookup(i,'package',d) for i in r['dependency_ids']]
    elif k=='envelope':
        lookup(r['sender_id'],'principal'); lookup(r['recipient_id'],'principal'); inv=lookup(r['correlation_id'],'invocation',d)
        cap=lookup(inv['capability_id'],'capability',d)
        check(r['sender_id']==inv['actor_id'] and r['recipient_id']==cap['provider_id'],'envelope identity mismatch')
        check(r['body']=={'invocation_id':inv['id'],'capability_id':cap['id'],'grant_id':inv['grant_id'],'arguments':inv['arguments']},'envelope body mismatch')
print('PASS fixture cross-references: domain, membership, capability, grant, invocation, checkpoint, mock transaction, envelope')
# Negative structural cases. Actual semantic enforcement is not being executed.
negative=[]
for rid,field,value in [('grant:temp','delegation_depth',-1),('device:sensor','profile','unknown'),('inv:temp-01','status','magic_success'),('msg:temp-01','protocol_version','9.9'),('tx:mock-01','total',{'amount_minor':1.5,'currency':'CNY'})]:
    obj=copy.deepcopy(byid[rid]);obj[field]=value;negative.append(obj)
obj=copy.deepcopy(byid['grant:temp']);del obj['audience_id'];negative.append(obj)
obj=copy.deepcopy(byid['msg:temp-01']);obj['raw_secret']='bad';negative.append(obj)
for obj in negative: check(not v.is_valid(obj),'invalid structural record accepted')
print(f'PASS {len(negative)} negative structural schema cases')
# Packaged document requirement traceability and coverage.
req=[x['id'] for x in contract['requirements']]; check(req==[f'REQ-{i:03}' for i in range(1,79)],'requirement sequence')
paths=list(P.glob('PAOS-Architecture-v0.3-*.md'))
if paths:
    check(len(paths)==1,'one localized document in standalone package')
else:
    paths=[P/lang/f'PAOS-Architecture-v0.3-{lang}.md' for lang in ['en','zh']]
    check(all(p.is_file() for p in paths),'both localized docs required in monorepo')
for docpath in paths:
    lang=docpath.stem.rsplit('-',1)[1]
    text=docpath.read_text(encoding='utf-8')
    found=re.findall(r'\*\*\[(REQ-\d+)\]\*\*',text)
    check(found==req,f'{lang} requirement IDs mismatch')
    for item in contract['requirements']:
        if int(item['id'].split('-')[1])>=42: check('**['+item['id']+']** '+item[lang] in text,'new requirement text drift '+item['id'])
    check(re.findall(r'^## (\d\d)\.',text,re.M)==[f'{i:02}' for i in range(1,36)],f'{lang} section IDs')
check(len({t['id'] for t in tests})==len(tests),'duplicate tests')
coverage=Counter(r for t in tests for r in t['requirements']);check(set(coverage)==set(req),'test requirement coverage')
check(all(t['status']=='not_run' for t in tests),'misrepresented system test status')
for k,machine in contract['state_machines'].items():
    allowed=set(schema['$defs'][k]['properties']['status']['enum'])
    check(set(machine)==allowed and all(set(v)<=allowed for v in machine.values()),f'{k} transitions inconsistent')
for k in ['run','invocation']:
    for state in ['succeeded','failed','canceled']:check(contract['state_machines'][k][state]==[],f'{k} terminal state')
print(f'PASS document/contract alignment: 35 section IDs and {len(req)} requirement IDs in packaged document(s)')
print(f'PASS CTS traceability: {len(tests)} planned acceptance cases cover {len(coverage)}/{len(req)} requirements; all NOT RUN')
print('PASS state machine enum/edge consistency (run, invocation, transaction)')

# Supplemental 0.2 structures and cross-file references. No execution of grants/code.
es=load('schemas/paos-components.schema.json'); ex=load('examples/component-fixture.json')
Draft202012Validator.check_schema(es); ev=Draft202012Validator(es,format_checker=FormatChecker())
check(ex['fixture_only'],'extension fixture flag'); erows=ex['records']; eb={r['id']:r for r in erows}
check(len(eb)==len(erows),'duplicate extension IDs'); check(set(r['kind'] for r in erows)==set(contract['extension_record_kinds']),'extension kinds')
for r in erows: ev.validate(r)
for r in erows:
    k=r['kind']; d=r.get('domain_id')
    if d: lookup(d,'domain')
    if k=='component_manifest': lookup(r['publisher_id'],'principal')
    if k=='deployment':
        m=eb[r['manifest_id']]; node=lookup(r['node_id'],'device'); p=lookup(r['principal_id'],'principal')
        check(m['kind']=='component_manifest' and m['artifact_digest']==r['artifact_digest'],'deployment artifact')
        check(node['profile'] in m['supported_profiles'] and set(m['requires_features'])<=set(node['features']),'declared deployment compatibility')
        check((d,p['id']) in members and any(b['domain_id']==d for b in node['role_bindings']),'deployment domain membership')
        check(r['policy_epoch']==lookup(d,'domain')['policy_epoch'],'deployment epoch')
        check(not r['active_grant_ids'],'fixture must not claim deployment authorization')
        for i in r['locked_dependency_deployments']: check(eb[i]['kind']=='deployment','dependency kind')
    if k=='removal_plan':
        dep=eb[r['deployment_id']]; check(dep['kind']=='deployment' and dep['domain_id']==d,'removal scope')
        check((d,r['requested_by']) in members,'removal requester')
        for i in r['affected_run_ids']: lookup(i,'run',d)
        for i in r['unresolved_invocation_ids']: lookup(i,'invocation',d)
    if k=='compute_job':
        run=lookup(r['run_id'],'run',d); dep=eb[r['runtime_deployment_id']]
        check(dep['kind']=='deployment' and dep['domain_id']==d and dep['node_id']==r['executor_node_id']==run['owner_node_id'],'compute placement references')
        check((d,r['requested_by']) in members,'job requester')
        for i in [r['script_resource_id']]+r['input_resource_ids']+r['planned_output_resource_ids']: lookup(i,'resource',d)
        check(not r['grant_ids'] and r['status']=='waiting_approval' and dep['status']=='installed_disabled','fixture must not imply executable job')
    if k=='communication_policy': check((d,r['owner_id']) in members,'communication owner')
# Negative structural cases for new records.
neg=[]
for kind,field,value in [('compute_job','budget',{**next(r for r in erows if r['kind']=='compute_job')['budget'],'max_network_bytes':1024}),('component_manifest','artifact_digest','unverified'),('deployment','status','magic_active'),('removal_plan','preserve_user_assets',False),('removal_plan','required_provider_blocked',True),('compute_job','script_resource_id','not a resource id')]:
    a=copy.deepcopy(next(r for r in erows if r['kind']==kind));a[field]=value;neg.append(a)
a=copy.deepcopy(next(r for r in erows if r['kind']=='deployment'));a['status']='removed';a['active_grant_ids']=['grant:temp'];neg.append(a)
for a in neg: check(not ev.is_valid(a),'bad extension record accepted')
life=contract['deployment_state_machine'];states=set(es['$defs']['deployment']['properties']['status']['enum'])
check(set(life)==states and all(set(x)<=states for x in life.values()) and life['removed']==[],'deployment state machine')
check('removed' not in life['active'],'direct active-to-removed forbidden')
check(contract['product_strategy']['security_floor_independent_of_tier'],'security floor')
check(set(contract['platform_interfaces'])=={'KAL','HAL','RAL','TAL','SAL'},'platform interfaces')
check(all(x in contract['profiles']['full']['required_features'] for x in ['component.manage','component.remove','compute.interface','storage.quota','emergency.stop','data.egress_control']),'new Full features')
check(len({x for xs in contract['services'].values() for x in xs})==sum(len(xs) for xs in contract['services'].values()),'duplicate API name')
print(f'PASS extension schema: {len(erows)} fictional records, {len(contract["extension_record_kinds"])} supplemental kinds; references to core fixture valid')
print(f'PASS {len(neg)} negative extension structural cases; deployment state/enum consistency; feature/API catalog checks')
# v0.3 design metadata: validation of consistency, not runtime execution.
strategy=contract['language_strategy']; matrix=load(strategy['matrix_file']); evaluation=load(strategy['evaluation_file'])
check(contract['version']=='0.3.0-draft' and contract['schema_version']=='0.1' and contract['extension_schema_version']=='0.2','architecture vs schema versions')
check(strategy['adr']=='ADR-022' and not strategy['mandatory_language_for_third_party'] and strategy['runtime_optional'] and not strategy['untrusted_native_in_core'],'language baseline or trust drift')
check(strategy['gate_ids']==[f'G{i}' for i in range(8)] and strategy['product_gate_ids']==[f'V{i}' for i in range(5)],'canonical Gate drift')
mods=matrix['modules']; ids=[m['id'] for m in mods]; check(len(ids)==48 and len(set(ids))==48,'module IDs')
trust={'trusted','platform_trusted','trusted_host','constrained','mixed','external','client','build_only','untrusted','untrusted_runtime'}
for m in mods:
    check(m['trust'] in trust and all(m[k] for k in ['preferred','alternatives','name_en','name_zh','rationale_en','rationale_zh']),'module metadata')
    for g in re.findall(r'G[0-9]+',m['gate']): check(g in strategy['gate_ids'],'module Gate')
    for docpath in paths:
        lang=docpath.stem.rsplit('-',1)[1]
        row=f"| `{m['id']}` {m['name_'+lang]} | {m['preferred']} | {m['alternatives']} | {m['trust']} / {m['gate']} | {m['rationale_'+lang]} |"
        check(row in docpath.read_text(encoding='utf-8'),'matrix/doc module drift')
check(len(evaluation['tasks'])==10 and len({t['id'] for t in evaluation['tasks']})==10 and all(t['module_id'] in ids and t['status']=='not_run' for t in evaluation['tasks']),'language evaluation task references/status')
check(evaluation['status']=='proposed_not_run' and evaluation['results']==[] and evaluation['design']['paired_trials_per_candidate_min']>=5,'unexecuted evaluation status')
for t in evaluation['tasks']:
    for docpath in paths:
        lang=docpath.stem.rsplit('-',1)[1]
        row=f"| {t['id']} | {', '.join(t['candidates'])} | {t['task_'+lang]} |"
        check(row in docpath.read_text(encoding='utf-8'),'evaluation/doc drift')
check(len(tests)==89 and [t['id'] for t in tests]==[f'CTS-{i:03}' for i in range(1,90)],'CTS sequence')
print(f'PASS language strategy: {len(mods)} modules, {len(evaluation["tasks"])} planned evaluations, stable Gates and open language policy; no results claimed')
print('RESULT: all static checks passed. No live OS, crypto, isolation, hardware, installation, communications, compute, language benchmark or CTS behavior was executed.')
