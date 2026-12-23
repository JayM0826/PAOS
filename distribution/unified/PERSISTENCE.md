# Save, renew and reopen / 保存、续期与重开

[Build once / 一次构建](README.md) · [Keyboard / 键盘](INTERACTIVE.md) · [ADR-048](../../spec/adr/ADR-048-renewal.md)

Use the same reviewed checkout, bundle, independent pin, reader and Bash variables from the build guide. Run as an ordinary Linux user on a private filesystem with Linux rename support. Use synthetic data only. Never publish the directory, frames or volumes. The lab trusts its local operator, checkpoint and clock. Keep an independent backup before maintenance.

沿用构建指南的同一份已审源码、制品、独立保管的摘要、读取器和 Bash 变量。使用 Linux 普通用户和支持 Linux 重命名语义的私有文件系统。仅使用合成数据。目录、画面和卷均不得公开。实验信任本机操作者、检查点和时钟，维护前独立备份。

## Keyboard workflow / 键盘流程

```bash
"${base[@]}" "$D/work" --approve --fresh --mode workspace
# After a clean checkpoint / 正常生成检查点后
"${base[@]}" "$D/work" --approve --mode workspace
```

F2 opens Notes. Up and Down select among three slots of 90 ASCII letters, digits or spaces each. F6 saves only the active slot. F7 hides and suspends the service until pressed again in this session. The host preview stays in RAM. In the lab, use Esc twice to reach the dashboard, A then Y to approve the synthetic comparison, Enter to run it, R to revoke and Q to quit. For notes alone, skip the comparison and quit with access off. A clean, revoked session can resume with zero tasks. Dashboard quit, timeout and window close request revocation before shutdown when needed. A still-authorized exit cannot resume. Keep workspace and scripted roots separate. Check for a new checkpoint before reopening. At 100 comparisons per session the window requests revocation and shutdown. At 512 total comparisons only non-comparison controls remain. The 32nd boot is final.

F2 打开便签，上下键切换三个槽，每槽最多 90 个英文字母、数字或空格。F6 只保存当前槽，F7 隐藏并停用便签，本次会话再按恢复。宿主预览仅用内存。实验中按两次 Esc 到仪表盘，依次按 A、Y 授权合成比较，回车执行，R 撤权，Q 退出。仅写便签时可跳过比较，在未授权状态按 Q 退出。正常关机且授权关闭的零任务会话也能续开。仪表盘退出、超时或关闭窗口时，如仍有授权，先请求撤权再关机。授权仍开启的终态不能续开。工作区和脚本须使用独立目录。重开前须确认新检查点。每次完成 100 项比较时请求撤权和关机。累计 512 项后禁用比较，仍可操作便签。第 32 次启动为末次。

## Reproducible stopped rotation / 可复验的停机换证

```bash
root="$D/save"
"${base[@]}" "$root" --fresh --approve --mode save-note
r=(python3 -B -m distribution.unified.renew "$D/images" "$pin" "$D/paos" "$root")
"${r[@]}" status
proposal=$("${r[@]}" request --approve)
printf '%s\n' "$proposal"
req=$(python3 -c 'import json,sys;print(json.dumps(json.load(sys.stdin)["request"]))' <<<"$proposal")
read -r -p 'Reviewed fingerprint / 已复核指纹 > ' confirm
"${r[@]}" apply --approve --request "$req" --confirm "$confirm"
"${r[@]}" status
"${base[@]}" "$root" --approve --mode reopen-note
python3 -B -m distribution.unified.check_saved "$root"
```

Review both device IDs, build, epoch, counters and expiry before entering the displayed confirm value. The local request lasts at most 300 seconds, capped by credential expiry. Both peers must be stopped with access off and valid credentials. The host checks both histories and stages new credentials on copies. The enrollment anchor retains logical IDs while transport credentials and volume pins change. Restart authenticates again. Expect two reports, two boots and five matching Notes frames. Micro remains a separate, volatile link. This path performs no online inference.

输入显示的确认指纹前核对两端设备标识、构建、代次、计数与到期时间。本机请求最长有效 300 秒，且不得晚于凭据到期。双端须停机、已撤权、凭据仍有效。宿主核对双端历史，在副本上暂存新凭据。登记锚点保留逻辑身份，通信凭据和卷摘要更新，重启重新认证。预期两份报告、两次启动和五幅便签画面一致。Micro 使用独立易失链路。流程不调用线上模型。

## Interrupted maintenance / 中断处理

Stop at any error. Keep the entire private directory. If and only if a published `cutover.json` matches the consumed authorization, inspect both layouts and use the original fingerprint for explicit forward reconciliation with `"${r[@]}" recover --approve --confirm "$confirm"`. Expired old credentials can block recovery. Unpublished replacement directories, ambiguous saves, pending launches and unknown layouts require separate inspection. Never delete markers or replay a launch. Retired copies contain sensitive material. This does not protect against a malicious host or whole-directory rollback.

任何错误均停止并保留完整私有目录。仅当已发布的切换记录与已消费授权一致时，检查双端布局，使用原指纹执行上述 recover 命令向前对账。旧证书过期可能阻止恢复。未发布副本、保存结果未决、启动未完成或未知布局均须另行检查。禁止删除标记或重放启动。退役副本仍有敏感材料。此机制无法抵御恶意宿主或整个目录回滚。
