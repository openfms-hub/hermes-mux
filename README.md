# Hermes Mux 🧩

> **一个微信连接，复用多个 Hermes Profile。**
>
> 基于 HermesClaw 改造，让多个 Hermes Profile 在同一微信账号上独立运行、按需切换。

## 背景

日常使用 Hermes Agent 时，一个"全能助手"越来越吃力——写代码、做运营、写内容混在一起。Hermes 提供了 Profile 机制来隔离不同角色，但在微信中无法灵活切换。

**Hermes Mux** 解决这个问题：像一个多路复用器（Mux），一个微信连接分发到多个 Hermes Profile。

## 架构

```
iLink → Hermes Mux（唯一轮询者）
         ├─ /coder     → coder Profile（编码助手 🖥️）
         ├─ /operator  → operator Profile（运营助手 📊）
         ├─ /writer    → writer Profile（写作助手 ✍️）
         ├─ /all       → 所有 Profile 同时回复
         └─ /whoami    → 显示当前绑定状态
```

详见 [技术设计文档](docs/technical-design.md) 和 [架构图](docs/architecture.excalidraw)。

## 快速安装

```bash
# 前提：已安装 Hermes Agent 并配置微信
# 已创建至少一个 Profile

curl -fsSL https://raw.githubusercontent.com/openfms-hub/hermes-mux/main/install.sh | bash
```

## 微信命令

| 命令 | 作用 |
|:----|:------|
| `/coder <消息>` | 切换到编码助手（或临时指定）|
| `/operator <消息>` | 切换到运营助手 |
| `/writer <消息>` | 切换到写作助手 |
| `/profile <name>` | 切换到指定 Profile |
| `/profile ls` | 列出所有可用 Profile |
| `/all <消息>` | 所有 Profile 同时回复 |
| `/whoami` | 显示当前绑定状态 |

## 管理命令

```bash
mux gateway start       # 启动所有 Profile Gateway
mux gateway stop        # 停止所有
mux gateway status      # 查看全部状态
mux profile list        # 列出可用 Profile
```

## 许可证

MIT

## 参考

- [HermesClaw](https://github.com/AaronWong1999/hermesclaw) — 原始参考项目
- [Hermes Agent](https://hermes-agent.nousresearch.com/) — Hermes 官方
