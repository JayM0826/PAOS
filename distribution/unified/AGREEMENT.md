# Offline agreement / 离线一致性核对

Use a non-root Linux account and trusted local inputs that are no longer being modified. Keep the image bundle and the two private trial directories disjoint. Retain the manifest SHA-256 independently.

在非 root Linux 下使用可信且停止写入的本地副本。镜像目录和两组私有试验目录之间互不嵌套，独立保管清单摘要。

```bash
python3 -B -m distribution.unified.agreement "$BUNDLE" "$COLD" "$ENDURANCE" "$PIN"
```

This combines [candidate checks](PC_PREFLIGHT.md), [two stopped-pair checks](RECONCILE.md) and [timeline verification](../../cts/CONTINUITY.md). The pin must match a manifest listing all three profiles. The cold and endurance records must have separate bindings. Any incomplete check fails. Never erase a pending marker or restart an interrupted operation on the basis of this result.

联合核对[候选制品](PC_PREFLIGHT.md)、[两组停止写入的卷](RECONCILE.md)及[时间线](../../cts/CONTINUITY.md)。摘要须对应三规格清单。冷启动和长测分别使用不同的绑定。任何一项不完整即拒绝。不得据此擦除未决标记或重放中断的操作。

Agreement is limited to the supplied files. It does not prove provenance, validate a live grant or replace the offline Core audit. No startup, real model call, physical operation or CTS verdict follows.

结果只说明输入文件之间的一致性。来源真实性、实时授权及核心离线审计均须另验。检查不触发启动、真实推理、实机操作或正式 CTS 判定。
