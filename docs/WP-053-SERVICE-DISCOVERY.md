# Offline withdrawal / 离线撤回

Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

Run `python -B -m tools.service_directory`. Both clients select cloud, then a personal-domain peer after cloud denial. Blocking both yields `NO_MATCH` for patch because local coding scores 90 against 100 required. Standalone suggest case 3 selects local under the same egress restrictions. It has no directory binding. / 两个客户端先选云端，禁云后本地重选个人域设备。禁止全部外发时，本机编码评分 90 未达补丁要求 100，无匹配。独立建议用例 3 在同样限制下选本机，无目录映射。

After withdrawal both old cursors and both pre-send reviews fail. Only the reader remains visible. Invocation checks deny both clients even before withdrawal. Zero sends by construction, no transport. / 撤回后双方旧游标和发送前复核均被拒，仅阅读器仍可见。撤回前双方也无调用权。无传输路径，零发送。
