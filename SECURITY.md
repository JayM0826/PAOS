# Security policy (draft)

## Supported status

Developer preview only. No production release, security warranty, supported production version, real credentials, network listener, device commands, or arbitrary-code execution. The local simulation trusts the OS account and SQLite database; do not use it as a sandbox or a security product.

## Reporting

Before public release the owner must enable GitHub private vulnerability reporting (or publish a real private security contact) and document response ownership. Until a channel is configured, do not post exploitable vulnerabilities, credentials or private user data publicly. Request a private channel from the project maintainer. No fictitious email address or response SLA is provided.

Report affected revision, assumptions, reproducible harmless steps, impact and potential mitigation. Redact secrets. Coordinate fixes and disclosure; do not test third-party devices or systems without authorization. Security-sensitive PRs require review, negative tests, threat-model update and no silent downgrade. Use reviewed standard cryptography and isolation mechanisms rather than home-grown crypto. See spec sections 7, 18, 26-29.

---

# 安全政策（草案）

## 支持状态
仅开发预览；无生产发布、安全保证、支持中的生产版本、真实凭据、网络监听、设备命令或任意代码执行。本地模拟信任操作系统账户和 SQLite，不可充当沙箱或安全产品。

## 报告
公开前所有者须启用 GitHub 私密漏洞报告或真实私密联系人，确定响应责任。渠道未建立前，不公开可利用漏洞、凭据或私人数据，向维护者请求私密渠道；不虚构邮箱或 SLA。

报告受影响版本、假设、可复现无害步骤、影响及缓解；遮蔽秘密，协调修复与披露，未经授权不测试第三方系统。安全 PR 需审查、负向测试、威胁模型更新，不默默降级。使用经审查的标准密码和隔离，见规范 7、18、26–29。
