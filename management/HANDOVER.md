# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `relay/batch-21-8758769d61`
Baseline / 基线 · `0b9cd4504024428ddebaa9f10ef7fe870b043606`

## Scope / 范围

Batch 21 · x86_64 UEFI PC Live · partial / 第二十一批 · 部分演示 · G6 · WP-060/061/062 · REQ-089–093 · ADR-021/028. Offline routing / 离线路由 · G3/G5/G6 · WP-033B/053A · REQ-098/104 · ADR-029.

Final scope review against VISION, §1 and the PC contract found a separate removable profile and offline checks. Fixtures grant no authority. Core identity, grants, revocation, quotas, retry and recovery rules are unchanged. No shell, inference or external dispatch. / 按愿景、第 1 节和 PC 约定复核，配置独立可移除，检查离线执行。夹具不授权，核心身份、授权、撤权、配额、重试和恢复规则不变。无通用命令行、推理或外部派发。

## Evidence / 证据

At `8758769d61` the PC directory had build inputs and interfaces only. At `0b9cd45040`, Windows preview declares a 64 MiB tmpfs reset on boot. The C fixture accepts `12301R?Q`, visits device, tasks, services and home, reuses sample 1, refreshes to 2 and stops. Restart begins at 1. / 起点的 PC 目录仅有构建输入与接口。集成版 Windows 预览声明每次启动重置的 64 MiB 内存文件系统。C 夹具依次显示设备、任务、服务和主页，返回时复用样本 1，刷新至 2 后停止，重启从 1 开始。

Second repair · At `7800c2f` the Windows pipe fixture stayed open after `ESC ]`, 500 ms idle and `2q` until a terminator and fresh keys arrived. At `0b9cd45040` Linux waits up to 150 ms between escape bytes. The new pseudo-terminal test expects tasks and controlled shutdown after 500 ms idle without EOF. Linux recovery remains unverified. / 第二次修复 · 旧版 Windows 管道夹具收到上述序列、空闲 500 毫秒再按 `2q` 后仍等待，补发终止符并重新按键后才退出。新版 Linux 转义字节间最多等待 150 毫秒。新增伪终端测试要求空闲 500 毫秒后无需关闭输入即可查看任务并正常关机，Linux 恢复效果待验证。

Windows fixture comparison with `ESC [ 17 ~` followed by `2q` showed one unintended device read at `dd9ef73` and zero at `f434f80a7a`. The bilingual guide now uses `route_audit.py` for both lab architectures and includes its tests. / Windows 夹具输入上述转义序列后按 `2q`，修复前误读设备一次，修复后为零。双语指南现对两种实验架构均使用路由审计工具并列出测试。

- `python -B distribution/pc/target.py` · synthetic ranking, physical activation blocked / 合成排序，禁止实机激活。
- `python -B -m unittest discover -s distribution/pc` · 12 passed including missing display driver and shared rescue controller rejection. Two Linux tests skipped (static build with terminal restart, incomplete sequence recovery). / 12 项通过，含拒绝缺显示驱动及共用救援控制器。跳过两项 Linux 测试（静态构建与终端重启、残缺序列恢复）。
- `python -B -m unittest discover -s distribution/qemu -p test_route_audit.py` · 4 passed on synthetic lab records, including rejection of dispatch on refusal and divergent scores across boots. / 双架构合成记录 4 项通过，拦截拒绝回执中伪造的派发及跨启动评分不一致。

Budget checked at intake, midpoint and delivery against 240 minutes, 24 turns and 2 repairs. Aggregate usage and cost unknown. Reserve review and main CI. / 接收、中途和交付时核对上限 240 分钟、24 轮、2 次修复。总用量与成本未知，预留评审与主线 CI。

## Pending and blockers / 遗留与阻塞

Coordinator review, pinned Linux build, both lab regressions, real archive replay, merge and main CI remain unverified. No emulator run here. USB assembly and boot follow in 22, disk protection and rescue in 23, graphics in 24 and confirmed query in 25. Physical boot and recovery remain blocked and untested. Gates unchanged, 118 CTS and 10 language evaluations remain not_run. / 协调方评审、锁定环境 Linux 构建、双架构回归、真实归档回放、合并及主线 CI 待核。本次未运行模拟器。第 22 批组装镜像并验证 USB 启动，第 23 批验证磁盘保护与救援，第 24 批图形界面，第 25 批确认查询。实机启动和恢复受阻未测。门禁不变，118 项 CTS 与 10 项语言评估仍未运行。

## Resume / 恢复

Check [memory](README.md), [batch rules](BATCHES.md) and [roadmap](../docs/PAOS-LIVE-ROADMAP.md). Coordinator verifies the baseline and handover before review. Batch 22 proposed only. Stop after 25. / 核对研发记忆、批次规则与路线。协调方在评审前验证基线和交接。第 22 批仅提议，第 25 批后停止。

## Next batch / 下一批

- Batch / 批次 · 22
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Cold-boot a virtual USB disk on an offline x86_64 UEFI PC. / 离线 x86_64 UEFI 虚拟机从虚拟 U 盘冷启动。
- Acceptance / 验收 · Match two clean builds. Show local display, keyboard queries and shutdown without internal or state disks, optical media, preset entries or direct kernel loading. / 两次干净构建一致，无内盘、状态盘、光盘、预设启动项或直载内核，演示本地显示、键盘查询和关机。
- Budget / 预算 · Up to 240 minutes, 24 turns and 2 repairs. Cost unknown. / 最多 240 分钟、24 轮、2 次修复，成本未知。
- Architecture / 架构 · Preserve both lab paths, use fresh firmware variables and volatile PC state. No physical access. / 保留双架构实验路径，使用全新固件变量与易失状态，不接触实机。
- Evidence / 证据 · Compare digests, capture USB source, screenshots and key markers, test negative controls and both labs. / 比对摘要，记录 USB 启动来源、截图与按键标记，验证反例及双架构回归。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify exact main and CI, then check locked inputs against the PC contract. / 核验主线精确提交及 CI，再按 PC 约定检查锁定输入。
