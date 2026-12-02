# DR-0105 自动只读波次退出前落实停止

范围：DR-0086 的进程内自动调度。控制请求被接收不表示已停止。最后一波已合并、Run 正在等待、停止已请求且没有运行中或预留的工作项时，调度器走既有停止收尾流程。调度任务已结束则允许启动收尾任务；旧任务的退出回调只移除自己的登记。不增加 API、模型调用、权限或自动续办。

来源与红绿证据：[SCENARIO-088](../scenarios/SCENARIO-088-stop-and-recover-one-failed-work-item.md)、[受控对照](../evidence/DEMO2-RECOVERY-ISOLATION-20261121.md)。限定为单进程验证，不代表多实例或重启恢复。
