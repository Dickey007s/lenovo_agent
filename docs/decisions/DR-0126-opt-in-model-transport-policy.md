# DR-0126：模型连接路径由本次 API 进程显式选择

状态：Limited Verified。来源：MT-B1 的两条 Demo 1 实跑预设及其连接对照；场景：[SCENARIO-046](../scenarios/SCENARIO-046-account-for-explicit-requirements-and-recover-analysis.md) 的受限失败恢复；[新证据](../evidence/DEMO1-STOP-TRANSPORT-20261122.md)。

Windows 环境下，没有进程级代理变量也可能读到系统代理。测得沿用系统设置时，两条预设的四次规划请求连接失败，无 HTTP 响应；在同机器的隔离进程选择不读取环境设置后，原任务可运行。对照不证明每次历史失败同源。

新增 `LLM_TRUST_ENV`，默认 `true`，保持既有行为。显式设为 `false` 时，仅该 API 进程的 Planner、Analyst、调整评估和纪要拆分 HTTP 客户端不读取 HTTPX 环境设置。包括代理及环境自定义 CA 路径；TLS 校验不关闭。不更改操作系统、浏览器或已有服务进程的配置。不存在失败后自动换线路的逻辑。

传输失败是 `provider_transport`，不是模型返回了非法 JSON。回执中的 `called` 仍表示尝试调用；没有响应时显示 `analysis_no_response`，不产生结构修正反馈。保留原有预算、有限重试、候选采用、引用与人工门。没有新接口、不变更风险策略、不把配置字段暴露给浏览器。
