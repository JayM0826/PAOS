# Resident identity / 常驻身份

The desktop and Edge retain separate device labels and consent in the isolated boot lab. The session belongs to one role and one enrollment. The Micro UART has no certificate or identity in this store.

桌面端和 Edge 在隔离启动实验中分别保存本机标识与授权。每个会话只属于一个角色和一次登记。Micro 串口在此库中没有证书或独立身份。

## Two lifetimes / 两种生命周期

The operator provisions the existing [fabric](../fabric/README.md) lab credentials once per run. Cold boots inside the same run reuse them. At startup the guest checks the canonical role manifest, exact peer set, local certificate pin, matching private key, certificate chain, name and validity against the guest clock. The domain is the SHA-256 of the CA PEM bytes. The enrollment digest also includes the role, local certificate and complete pin manifest. The [Core ledger](core.py) binds to that digest. The private key is matched at startup and at transport setup. The admission property rechecks only its metadata and the public binding. Peer authentication and service authorization still happen at dispatch.

操作者每轮实验配发一次已有的 [fabric](../fabric/README.md) 凭据。同一轮内的冷启动沿用该登记。启动时来宾检查规范化角色清单、对端集合、本机证书摘要、匹配私钥、证书链、名称和来宾时钟下的有效期。域标识为 CA 的 PEM 文件字节的 SHA-256。登记摘要另包含角色、本机证书和完整固定摘要清单。[Core 账本](core.py) 与该登记摘要绑定。私钥匹配检查在启动和建立传输时执行。准入属性只复核其元数据与公共材料绑定。实际派发仍须验证对端身份与服务授权。

The local device label shows 16 lowercase hexadecimal characters from the SHA-256 of a random 32-byte value. It is for display only. Rotation changes that value, advances the generation and clears admission. It keeps the enrolled transport keys, the boot count and the existing Core account. It cannot reset the budget or rotate a TLS certificate.

本机标识显示一个 32 字节随机值的 SHA-256 前 16 个小写十六进制字符，仅供显示。轮换会更新随机值、增加代次并清除准入，同时保留已登记的传输密钥、启动计数和现有 Core 账户。轮换不能重置预算或更换 TLS 证书。

| Operation / 操作 | Result / 结果 |
|---|---|
| `boot(role)` | First boot starts at generation 1, count 1. Desktop denies by default. Edge initially accepts only its pinned desktop. On reopen only the count advances among the displayed fields. / 首次启动代次和计数均为 1。桌面端默认拒绝，Edge 初始只接受已固定的桌面端。重开时显示字段中仅启动计数递增。 |
| `read(role)` | Read a snapshot without another lock, including after revocation. / 无需重复加锁即可读取快照，撤销后仍可读取。 |
| `.allow()`, `.revoke()` | The caller owns confirmation. Persist the admission decision across cold boots. Revocation does not undo a completed effect. / 由调用方负责确认，准入决定跨冷启动保留。撤销不会撤回已完成的效果。 |
| `.allowed` | Recheck previously granted snapshots against disk, including revision and enrollment. Old handles cannot regain access after revoke and re-approve. / 对已授权快照复读磁盘，核对修订号与登记绑定。撤销再授权后旧句柄不能恢复访问。 |
| `.rotate()` | Change the local label and require fresh consent. / 变更本机标识，须重新授权。 |

## Storage boundary / 存储边界

[PID 1](init.sh) checks the role-bound volume and tells the guest whether it just created the private session. The initial process renames the volume seed when it creates the role binding. Losing the session and role together cannot turn that consumed marker into a fresh volume. Only `RESIDENT_FRESH=1` and an empty directory permit first enrollment. A resume requires `RESIDENT_FRESH=0` and an existing valid `/persist/session/identity.json`. Missing state, mismatched enrollment, unexpected entries and incomplete writes stop startup. A successful identity open counts even if a later service fails to start. The count does not certify completed boots.

[初始进程](init.sh) 核验角色绑定卷，告知来宾私有会话是否刚创建。初始进程创建角色绑定时同时更名卷上的首次启动标记。此后即使会话和角色标记同时丢失，已使用的卷也不会因此重获首次登记资格。仅当 `RESIDENT_FRESH=1` 且目录为空时才准许首次登记。恢复须满足 `RESIDENT_FRESH=0` 且存在有效的 `/persist/session/identity.json`。状态缺失、登记不符、目录含未知条目或写入中断都会阻止启动。身份打开成功即计数，即便随后服务未启动。该数值不能证明完整启动成功。

The trusted guest account owns both directories (0700) and regular identity files (0600, single link). Writers take the same nonblocking directory lock as Core dispatch. A new boot also checks that no live Core holds the session lease. Between dispatches consent can change without closing Core. Each update synchronizes a fresh file, atomically replaces the old record and synchronizes the directory. If the last step fails, publication is uncertain. Stop and inspect instead of retrying. The checksum detects accidental damage. The account and host remain trusted. Replacement, rollback and cloned volumes by a privileged operator are outside this test. No private key is written to the identity record. Transport credentials remain in the guest's private temporary filesystem. This lab provides no hardware custody or production revocation service.

可信来宾账户独占两个目录（0700）与身份普通文件（0600，单链接）。写入与 Core 派发使用同一个非阻塞目录锁。重新启动还会确认没有运行中的 Core 持有会话锁。派发间隙允许修改授权，无需关闭 Core。更新先同步新文件，再原子替换旧记录并同步目录。最后一步失败时，发布结果不明，应停止并核验。校验和只检测意外损坏。实验信任来宾账户与宿主，未覆盖特权操作者替换、回滚或克隆卷。身份记录不写入私钥，传输凭据留在来宾私有临时文件系统内。尚无硬件密钥托管或生产吊销服务。

## Verification / 验证

From the repository root on unprivileged Linux with Python 3.11+ and OpenSSL 3, run the following command. It exercises local enrollment, process restarts, ten successive reopens, role and certificate mismatches, stale snapshots, unsafe paths and failed publication. These host tests do not boot a guest. Physical activation and formal CTS remain unrun.

在 Linux 普通账户下使用 Python 3.11 以上版本与 OpenSSL 3，在仓库根目录运行以下命令。覆盖本地登记、进程重启、连续十次重开、角色和证书不匹配、旧快照、危险路径及发布失败。这些宿主测试不启动来宾，实机激活与正式 CTS 仍未执行。

```sh
python3 -B -W error -m unittest -v distribution.resident.test_identity
```
