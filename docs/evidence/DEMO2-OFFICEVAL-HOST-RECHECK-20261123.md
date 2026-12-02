---
title: Demo 2 · 实验恢复检查
subtitle: Windows 评分侧已实测；Linux 执行侧仍缺一次内核重启
lang: zh
---

## A 本轮实际跑过什么

| 检查 | 实测结果 | 不代表什么 |
|---|---|---|
| 冻结数据复核 | 对照原清单逐个计算摘要，100 题和 220 份附件全部匹配。 | 不是 Agent 成绩。 |
| Windows 评分环境 | 隔离 Python 环境装入 pywin32 312。Word 16 新建并保存 DOCX，再只读打开并导出 PDF。读取 PDF，核对为一页且正文匹配。 | 六道依赖 Office 的题没有逐题评分。 |
| 委派路由 | 现有两项路由单元测试通过。 | 没有证明独立复核优于单 Agent。 |
| Ubuntu 安装包 | 已取得完整 amd64 镜像，388,975,696 字节。SHA-256 匹配微软发行清单。 | 尚未注册发行版，也没有 Docker 容器。 |

[渲染验收回执](../../outputs/officeval-full-20261123/word-render-smoke-01/receipt.json) · [冻结清单](../../outputs/officeval-full-20261123/inputs-verified-02.json) · [微软镜像目录](https://github.com/microsoft/WSL/blob/master/distributions/DistributionInfo.json)

## B 执行卡在哪里

11 月 23 日 19:23:01，Windows 记录了「关闭电源」（事件 1074）。19:24:41，系统记录了引导类型 0x1（事件 27）。用户确实关机并重新开机。快速启动恢复了原内核，所以内核启动时间仍为 11 月 13 日 01:37。

两项 WSL 功能在 11 月 23 日 15:40 启用，安装返回 3010。CPU 固件虚拟化已开启，但系统报告没有活动 hypervisor。[微软对关机与重启的说明](https://learn.microsoft.com/en-us/windows/win32/power/system-power-states)

用已校验摘要的镜像注册 WSL 2 发行版。创建虚拟机时返回 `HCS_E_SERVICE_NOT_AVAILABLE`。再次列举，仍无发行版。本轮没有改 BIOS、引导配置或系统代理。

直接重试 `wsl.exe --exec /bin/true`：退出码为 -1，提示没有已安装的发行版。该命令未进入 Linux。再次从本地镜像安装 Ubuntu：退出码为 -1。失败位置仍为 `RegisterDistro/CreateVm/HCS`。

## C 下一道验收

Windows 安装日志给出了更直接的依据。15:40:03 和 15:40:06 的两条 Servicing 事件（ID 13）分别点名虚拟机平台和 WSL：必须重启才能启用。22:06 复查时，组件服务仍标记等待重启。

WSL 客户端和 WslService 正常响应；Windows 未注册虚拟机计算服务 vmcompute。当前账户没有已注册的 Linux 发行版，也没有用户级 .wslconfig。这不证明其他位置没有旧虚拟磁盘。未注销或删除任何发行版。

普通权限无法读取 BCD，尚不能排除旧配置禁用了 hypervisor。若完整重启后仍失败，先核对组件是否成功启用。再按[微软排查步骤](https://learn.microsoft.com/en-us/windows/wsl/troubleshooting)只读检查引导设置和计算服务。

1. 保存工作，从 Windows 电源菜单选「重启」。
2. 复核内核启动时间和 hypervisor 状态。
3. 从已校验镜像注册 Ubuntu，在 E 盘配置 Docker。
4. 验收隔离容器和模型接口，再跑开发题 033。
5. 冻结首份交付，交给官方评分器。通过后再跑配对。

单 Agent 和自适应路线均为 0/100 已执行。未运行不记零分。第 033 题只验证从生成到评分的流程，不用来证明委派提分。

[微软 WSL 故障排查](https://learn.microsoft.com/en-us/windows/wsl/troubleshooting#installation-issues)
