# Offline withdrawal / 离线撤回

Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

Run `python -B -m tools.service_directory`. Both clients select cloud, then a personal-domain peer after cloud denial. Blocking both yields `NO_MATCH` for patch because local coding scores 90 against 100 required. Standalone suggest case 3 selects local under the same egress restrictions. It has no directory binding. / 两个客户端先选云端，禁云后本地重选个人域设备。禁止全部外发时，本机编码评分 90 未达补丁要求 100，无匹配。独立建议用例 3 在同样限制下选本机，无目录映射。

After withdrawal both old cursors and both pre-send reviews fail. Only the reader remains visible. Invocation checks deny both clients even before withdrawal. Zero sends by construction, no transport. / 撤回后双方旧游标和发送前复核均被拒，仅阅读器仍可见。撤回前双方也无调用权。无传输路径，零发送。

## Synthetic directory suggestion / 合成目录建议对比

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Only the harness compares editor revision 1 (dev-tools r3) suggest, coding minimum 90. Local upfront cost and ceiling are fixed at 4000 fictional units for both decisions, cloud estimate 3000, cap 9000. No real cost. Only egress narrows. Each call checks visibility, expiry and the full declaration before recomputing shared-clock ratings at the same instant. Revocation, altered declarations and clock rewind fail closed. The patch-only mapping, base pricing, grants and evidence remain unchanged. Zero sends. / 仅测试环境对比编辑器版本 1（dev-tools r3）的建议操作，编码下限 90。两次本机预估费用与上限均为虚构的 4000 单位，云端预估 3000，预算 9000，不产生实际费用。仅收紧外发，每次先检查可见性、有效期与完整声明，再按同一时刻重算评分。拒绝撤权、声明篡改和时间回退。补丁专用映射、基础定价、授权与证据不变，零发送。
