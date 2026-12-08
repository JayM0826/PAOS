# Publishing PAOS | PAOS 发布指南

The public developer preview lives at [JayM0826/PAOS](https://github.com/JayM0826/PAOS). [ADR-020](../spec/adr/ADR-020-publication-license.md) records the approval and original-material license. See [LICENSE](../LICENSE), [third-party notices](../NOTICE), and the [private reporting instructions](../SECURITY.md).

## Prepare a reviewable revision

1. Run the four Python checks in the [README](../README.md) and the pinned Cargo format, test, build, and lint checks. Recheck the lockfile against available advisories after dependency changes.
2. Review the staged changes for credentials, personal data, and generated databases or binaries. Review new dependencies and preserve their notices.
3. Include linked REQ/CTS IDs, evidence, and unresolved work as appropriate. Record the exact target and revision for any GitHub Actions result. Keep developer-preview claims tied to the observed behavior.
4. Use a small branch and pull request for subsequent changes. Treat release tags, published binaries, signing roots, compatibility programs, and governance changes as separate release decisions.

Contributors can see starter tasks in the [call for contributors](CALL-FOR-CONTRIBUTORS.md). Send suspected vulnerabilities through the repository’s private channel.

---

## 中文

公开开发预览发布在 [JayM0826/PAOS](https://github.com/JayM0826/PAOS)。[ADR-020](../spec/adr/ADR-020-publication-license.md) 记录公开决策和原创内容许可。参见[许可证](../LICENSE)、[第三方声明](../NOTICE)及[私密报告说明](../SECURITY.md)。

1. 运行[中文 README](../README.zh-CN.md) 的四项 Python 检查，以及固定 Rust 版本的格式、测试、构建和静态检查。更新依赖后按可用漏洞库复查锁文件。
2. 检阅待发布改动，排查凭据、私人数据、生成的数据库和二进制。审查新依赖，保留适用的声明。
3. 按改动附上相关 REQ/CTS、验证证据及剩余事项。记录 GitHub Actions 验证的平台和提交。开发预览的功能描述以实测为准。
4. 后续以小分支和 Pull Request 提交改动。版本标签、二进制分发、签名根、兼容计划及治理变更另行决策。

入门任务见[双语招募公告](CALL-FOR-CONTRIBUTORS.md)。疑似漏洞通过仓库私密渠道报告。
