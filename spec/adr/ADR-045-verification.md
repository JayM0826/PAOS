# ADR-045 · Independent verification / 独立验证

2026-12-22 · Engineering decision / 研发决策 · [#300](https://github.com/JayM0826/PAOS/issues/300)

Dot's short-lived computer, a reusable cloud setup and a persistent Linux host provide different evidence. A cloud sandbox may map filesystem ownership differently. A green mock test cannot establish service survival or device readiness.

Dot 短时计算环境、可复用云配置和持久 Linux 宿主提供不同证据。云端文件系统的属主映射可能不同。模拟测试通过不能证明服务持续运行或设备就绪。

Adopt the [verification procedure](../../management/QA.md). The coordinator owns dispatch and merge. Dot independently checks the candidate. Cloud runs bounded development checks. Linux owns full runtime coverage, virtual failures and endurance. Keep environment-specific failures visible. This changes no product permissions, protocol, formal CTS verdict or architecture gate. Continue [ADR-044](ADR-044-unified.md).

执行[研发验证流程](../../management/QA.md)。主进程负责派单和合并，Dot 独立审核候选，云环境负责有界开发检查，Linux 负责完整运行时覆盖、虚拟故障与长测。保留环境相关的失败记录。不改变产品权限、协议、正式 CTS 结论或架构门槛，沿用 ADR-044。
