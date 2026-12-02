---
title: OfficeVal · 本机 Docker 配置
subtitle: WSL 3.0.5 已安装，需重启后继续
lang: zh
---

## A Windows 改了什么

```callout warn 请先重启 Windows
已启用 Virtual Machine Platform 和 Windows Subsystem for Linux。两项安装均返回 3010，表示需要重启。没有自动重启。
```

已安装 WSL 3.0.5，默认使用 WSL 2。当前虚拟化运行环境尚未启动。

没有修改系统代理。没有安装 Docker Desktop。

## B 重启后怎么验收

| 步骤 | 通过标准 |
|---|---|
| WSL 2 | Ubuntu 能以 WSL 2 启动。 |
| Docker Engine | 能启动 Linux amd64 测试容器。 |
| OfficeVal | 官方镜像能生成成果。官方验收器能给首题评分。 |

Ubuntu 和 Docker Engine 尚未安装。100 题的输入已准备好，正式跑分尚未开始。

参考：[微软 WSL 安装](https://learn.microsoft.com/windows/wsl/install-manual) · [Docker Engine 安装](https://docs.docker.com/engine/install/ubuntu/)
