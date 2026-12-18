# WP-053 → WP-033 directory references / 目录引用映射

[中文](#zh) · [ADR-027](../spec/adr/ADR-027-service-discovery.md) · [ADR-029](../spec/adr/ADR-029-intelligence.md) · [Offline check / 离线检查](../tools/verify_wp033_directory.py)

**Candidate for review, G3/G5.** This example compares references between two draft message formats. It changes no schema, registered method or grant. REQ-101/102 and CTS-113/114/117 guide the review. The system cases remain `not_run`.

| Source / 来源 | Directory / 目录 | Listing / 条目 | Revision / 修订号 | Operation / 操作 |
|---|---|---|---|---|
| [WP-053 search](../spec/proposals/wp-053-service-discovery.schema.json) | `dir:offline` | `listing:editor` | `1` (integer / 整数) | `patch` (from the mapping / 由映射提供) |
| [WP-033 request](../spec/proposals/wp-033-intelligence.schema.json) | retained separately / 另行保留 | `dev-tools` | `"r3"` (string / 字符串) | `patch` |

The [original search](../spec/proposals/wp-053-service-discovery.json) returns a PDF converter. Pairing it with the [editor request](../spec/proposals/wp-033-exchange.json) must fail. The positive case derives a fictional editor search by changing the category, label, listing reference and provider. The provider stays unverified.

1. In this experiment the local test author supplies the single active mapping and a fixed clock. The expected publisher, audience and [complete operation map](../spec/proposals/wp-033-intelligence.json) are checked independently of the incoming listing. Clients and search results cannot supply mappings. Never strip prefixes, convert revision types or infer a relationship from matching names.
2. Validate the query and response against WP-053 and both planning bodies against WP-033. Require a complete search with one result from the requested directory. The simulated time is 2029-01-01 00:00 UTC. The result must still be valid and may not extend beyond the snapshot limit of 2030-01-01 00:00 UTC.
3. Match the directory, listing, integer revision and operation to exactly one active row. Check the destination listing, string revision and full approved declaration. Reject duplicate or competing active rows, changes under an old revision, a different directory with the same name, and calls to another operation even if listed.

This check covers one fixed operation. It cannot authenticate the directory or publisher, verify permissions, handle pagination or establish live freshness. Before runtime use, review authenticated mapping ownership, publication, revocation and revalidation under WP-002. A match confers no execution, payment or transfer rights. Removing this example requires no data migration.

<a id="zh"></a>
## 中文 · 目录引用如何对应调度请求

**G3/G5 候选方案，待评审。** 本例比较两套草案消息中的引用，不修改结构、注册方法或授权。评审关联 REQ-101/102 和 CTS-113/114/117，系统用例仍为 `not_run`。

上表保留目录和调度各自的条目标识及修订号类型。[原始搜索](../spec/proposals/wp-053-service-discovery.json)返回 PDF 转换服务，直接关联[编辑器请求](../spec/proposals/wp-033-exchange.json)必须失败。正例在原搜索基础上更换类别、名称、条目引用和提供方，构造虚拟编辑器服务。提供方仍未经核验。

1. 本实验由本地测试作者给出唯一有效映射和固定时钟。发布者、受众及[完整操作清单](../spec/proposals/wp-033-intelligence.json)独立于收到的服务条目进行核对。客户端和搜索结果均不能提供映射。禁止去掉前缀、转换修订号类型或按名称猜测对应关系。
2. 用 WP-053 校验查询与响应，用 WP-033 校验服务条目和调度请求。只接受来自请求目录、仅含一条结果且无分页的完整搜索。模拟时间为 UTC 2029-01-01 00:00。结果须在有效期内，到期时间不得超过快照上限 UTC 2030-01-01 00:00。
3. 用目录、条目、整数修订号和操作名唯一匹配有效记录，核对目标条目、字符串修订号和获准的完整声明。拒绝重复或冲突记录、旧版本下更换声明、跨目录重名替换和改用其他操作，即使该操作已列入清单。

本例仅检查一个固定操作，不能认证目录或发布者、验证权限、处理分页或证明实时有效性。进入运行时前须在 WP-002 下评审映射来源认证、归属、发布、撤销和复核流程。匹配结果不授予执行、支付或传输权限。移除此示例无需迁移数据。

## Reproduce / 复现

The [directory exercise](../tools/service_directory/README.md) preserves the expired original exchange. A [separate scenario](../tools/service_directory/selection.py) starts on 2029-01-01 UTC with its own ratings. It rechecks the whole declaration and the same mapping after selection. Transfer withdrawal moves the choice to a personal-domain device. If that device also goes offline, no configuration qualifies. A separate run checks rating revocation, the exact expiry boundary at 60 seconds and clock rollback. No invocation grant is issued.

[目录实验](../tools/service_directory/README.md)保留原交互样例过期的回归。[另一场景](../tools/service_directory/selection.py)从 2029 年 1 月 1 日 UTC 开始，使用独立评级。选型后重新核验完整声明与同一映射。撤销云端外发许可后改选个人域设备，该设备也离线后无可用配置。独立运行检查撤销评级、恰好第 60 秒失效以及时钟回拨。实验不签发调用授权。

Run from the repository root with [spec dependencies](../spec/requirements.txt). / 安装[规范依赖](../spec/requirements.txt)后在仓库根目录运行。

```sh
python -B tools/verify_wp033_directory.py
python -B -m unittest discover -s tools/service_directory
python -B cts/run.py intelligence
```

Expected / 预期结果 · 1 synthetic match, 29 mismatches and 3 ambiguous tables rejected / 1 个虚构匹配，拒绝 29 个不匹配输入和 3 组歧义映射。

## Offline withdrawal / 离线撤回

Run `python -B -m tools.service_directory`. Both clients select cloud, then a personal-domain peer after cloud denial. Blocking both yields `NO_MATCH` for patch because local coding scores 90 against 100 required. Standalone suggest case 3 selects local under the same egress restrictions. It has no directory binding. / 两个客户端先选云端，禁云后本地重选个人域设备。禁止全部外发时，本机编码评分 90 未达补丁要求 100，无匹配。独立建议用例 3 在同样限制下选本机，无目录映射。

After withdrawal both old cursors and both pre-send reviews fail. Only the reader remains visible. Invocation checks deny both clients even before withdrawal. Zero sends by construction, no transport. / 撤回后双方旧游标和发送前复核均被拒，仅阅读器仍可见。撤回前双方也无调用权。无传输路径，零发送。

## Synthetic directory suggestion / 合成目录建议对比

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Only the harness compares editor revision 1 (dev-tools r3) suggest, coding minimum 90. Local upfront cost and ceiling are fixed at 4000 fictional units for both decisions, cloud estimate 3000, cap 9000. No real cost. Only egress narrows. Each call checks visibility, expiry and the full declaration before recomputing shared-clock ratings at the same instant. Revocation, altered declarations and clock rewind fail closed. The patch-only mapping, base pricing, grants and evidence remain unchanged. Zero sends. / 仅测试环境对比编辑器版本 1（dev-tools r3）的建议操作，编码下限 90。两次本机预估费用与上限均为虚构的 4000 单位，云端预估 3000，预算 9000，不产生实际费用。仅收紧外发，每次先检查可见性、有效期与完整声明，再按同一时刻重算评分。拒绝撤权、声明篡改和时间回退。补丁专用映射、基础定价、授权与证据不变，零发送。

## Historical review / 历史复核

G3/G5 · WP-033B/053A · ADR-027/029 · REQ-101–105 (partial / 部分覆盖)

Run `python -B -m tools.service_directory.audit_demo` from the repository root.
The editor patch keeps its coding minimum of 100. Blocking cloud transfer excludes
the fast choice and the device falls below the minimum. Both lookup clients reproduce
cloud (6000) and personal-domain (9000) ceilings from retained restrictions, time
and pinned fixture inputs. Only the original client sees the sanitized choice.
Withdrawal denies fresh selection before and after replay. A removed fixture reference
or edited restriction gives `UNVERIFIABLE`. A checksum detects drift without proving
authenticity. Host simulation only, with no durable audit, grant, invocation, dispatch or billing.

在仓库根目录运行上述命令。编辑器补丁的编码门槛保持 100。禁止向云端传输后快速方案
被排除，本机未达门槛。两个查询客户端均可依据保留的限制、时间和固定样例输入复现云端
（上限 6000）与个人域（上限 9000）的选择。仅原客户端可查看脱敏结果。撤回后，复核
前后均拒绝当前选择。删除样例引用或修改限制均返回 `UNVERIFIABLE`。校验和可发现
变更，不能证明真实性。仅限主机模拟，无持久审计、授权、调用、派发或计费。
