# ADR-024 | Separate Linux daemon and client accounts

Status — Proposed for maintainer review. This decision extends the local simulated temperature profile from [ADR-023](ADR-023-first-local-daemon.md).

- An opt-in deployment uses one unprivileged service UID and one explicitly allowed, distinct client UID in the same Linux user namespace. The administrator provisions an access group and configures its GID. The daemon reads connection-time kernel peer credentials before the handshake. Group access gives a process permission to reach the socket. The configured UID supplies the peer identity.
- The database and its SQLite sidecars stay under a service-owned directory with mode `0700`. The database is a regular, singly linked service-owned file with mode `0600`. A separate service-owned socket directory has mode `02710` and the configured group. It gives group members search permission and passes the group to new inodes. The daemon verifies the socket owner and group before publishing owner access and group write access at mode `0620`. Its normal process runs without privileged file or account setup. The existing single-account deployment keeps its own `0700` directory and `0600` socket. [Linux inode semantics](https://man7.org/linux/man-pages/man7/inode.7.html) · [Linux Unix socket semantics](https://man7.org/linux/man-pages/man7/unix.7.html)
- The client pins the configured service UID and group and verifies the server credentials on connection. Authorizations and run preparation continue through the service account's local operator commands. The separately admitted client can call only the mock method. This profile trusts processes sharing an admitted account and credentials at connection establishment. A process given an already-connected descriptor inherits that connection's established authority.
- Verify first invocation, durable replay, and rejection after revocation across the accounts. A third UID in the socket group must be refused before the handshake. Check that the admitted client cannot read or write the database, create state or replace the socket. Provision fixture accounts only in a disposable CI environment and launch both binaries as unprivileged users. Tests exercise the mock profile, with canonical system CTS results tracked separately.

---

# ADR-024｜Linux 后台与客户端分账户

状态 — 待维护者评审。此决策扩展 [ADR-023](ADR-023-first-local-daemon.md) 的本地模拟温度配置。

- 显式启用后，后台和客户端分别使用同一 Linux 用户命名空间内的两个普通 UID，并由管理员预置接入组和 GID。后台在握手前读取连接建立时的内核对端凭据。组权限控制能否触及套接字，实际对端身份由内核 UID 与配置的匹配决定。
- 数据库和 SQLite 附属文件位于后台账户独占的 `0700` 目录，数据库是后台拥有的单链接普通文件，权限为 `0600`。独立的套接字目录由后台所有，权限为 `02710`，归配置的接入组。组成员能按路径进入，目录的 setgid 位将组传给新文件。后台核对套接字属主和继承的组，再以 `0620` 开放属主权限与组写权限。后台进程以普通账户运行。原单账户配置继续使用 `0700` 目录和 `0600` 套接字。[Linux inode 语义](https://man7.org/linux/man-pages/man7/inode.7.html) · [Linux Unix 套接字语义](https://man7.org/linux/man-pages/man7/unix.7.html)
- 客户端固定使用配置的后台 UID 与组，连接时检查内核提供的后台身份。授权、撤权及准备执行继续由后台账户经独立操作者命令办理。客户端只获得模拟调用入口。信任边界包括同一获准账户下的进程以及连接建立时的凭据，转交已连接的描述符会带上该连接原有权威。
- 实测跨账户首次调用、持久重放及撤权后拒绝。套接字组内的第三个 UID 须在握手前被拒绝。核对已获准的客户端无法读写数据库、创建状态文件或替换套接字。仅在一次性 CI 中预置测试账户，后台与客户端均以普通用户启动。测试结果限于此模拟配置，规范 CTS 单独追踪。
