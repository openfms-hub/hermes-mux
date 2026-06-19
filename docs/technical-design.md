# Hermes Multi-Profile WeChat Bridge — 技术设计文档

> 基于 HermesClaw 改造，让多个 Hermes Profile 在同一微信账号上独立运行、按需切换。

---

## 一、背景与动机

### 1.1 问题

在日常使用 Hermes Agent 的过程中，一个"全能助手"越来越吃力——写代码、做运营、写内容、做研究全部塞在一起，上下文互相干扰，记忆混杂。

Hermes 本身提供了 **Profile（配置文件）** 机制来隔离不同角色：

```bash
hermes profile create coder --clone
hermes profile create operator --clone
hermes profile create writer --clone
```

但 Profile 在 CLI 中切换方便（`hermes -p coder chat`），在 **微信/IM 环境**中却无法直接切换——一个 WeChat bot 只能绑定一个 Gateway。

### 1.2 灵感来源：HermesClaw

[AaronWong1999/hermesclaw](https://github.com/AaronWong1999/hermesclaw) 解决了另一个类似的问题：**Hermes Agent、OpenClaw、OpenCode 三个 AI 共用同一个微信账号**。

其核心思路是：

```
iLink → HermesClaw（唯一轮询者）
         ├─ Proxy A → OpenClaw Gateway
         ├─ Proxy B → Hermes Gateway
         └─ ACP Bridge → OpenCode
```

用 `/hermes`、`/openclaw`、`/opencode`、`/both`、`/three` 命令切换或组合。

**改造思路**：将 HermesClaw 的"不同 Agent"切换，改为"同一 Hermes 的不同 Profile"切换。

---

## 二、架构设计

### 2.1 整体架构（路径一：多 Gateway 模式）

```
                   ┌── iLink API ──┐
                   │  ilink.weixin  │
                   └──────┬────────┘
                          │（唯一轮询者）
                ┌─────────▼──────────┐
                │   Profile Router    │  ← 新增组件，~500行 Python
                │  （解析命令前缀）    │
                │  路由到对应 Gateway  │
                ├────┬────┬────┬─────┤
                │    │    │    │     │
         ┌──────▼┐ ┌▼──┐ ┌▼──┐ │     Proxy
         │ coder  │ │op.│ │wri│ │    (可选)
         │Gateway │ │GW │ │GW │ │
         └───┬───┘ └┬──┘ └┬──┘ │
             │      │     │     │
        ┌────▼──┐ ┌─▼──┐ ┌▼──┐ │
        │coder/ │ │op/ │ │wr/│ │
        │profile│ │pr. │ │pr.│ │
        └───────┘ └────┘ └───┘ │
                               │
                     ┌─────────▼──────────┐
                     │  回复 → iLink API  │
                     └────────────────────┘
```

**架构图源文件**：`Downlaod/20260619/hermes-multi-profile-mvp.excalidraw`
https://excalidraw.com/#json=TJqFIugHTbXL82aF8KLMC,jCUaXtiD3qbUem_OM9smnw

### 2.2 两种实现路径对比

| 维度 | 路径一：多 Gateway 模式 | 路径二：单 Gateway 动态切换 |
|:----|:----------------------|:--------------------------|
| **原理** | 每个 Profile 启动独立 Gateway 进程 | 一个 Gateway 动态切换 HERMES_HOME |
| **隔离性** | 进程级隔离，一个挂了不影响其他 | 共享进程，需 Hermes 底层支持 |
| **资源占用** | ~200MB × N 个 Profile | 仅 1 个 Gateway |
| **依赖 Hermes 版本** | 当前版本即可 | 需等待 Issue #24913 的 IM 适配器 |
| **开发量** | ~500 行 Router | ~500 行 Router + 改 Hermes 源码 |
| **可做性** | ✅ 立即能做 | ❌ 需等上游功能稳定 |

**建议**：MVP 走路径一，待 `/profile` 命令在 IM 中稳定后再迁移到路径二。

### 2.3 相比 HermesClaw 的关键区别

| | HermesClaw | 本 MVP |
|:--|:-----------|:--------|
| **切换目标** | Hermes / OpenClaw / OpenCode | **同一 Hermes 的不同 Profile** |
| **架构** | 多 Proxy + ACP Bridge | **统一 Router + 多 Gateway 进程** |
| **隔离机制** | 不同 Agent 天然隔离 | Hermes 原生 Profile 隔离 |
| **代码量** | ~870 行 Python | ~500 行 Python |
| **/all 模式** | 三个完全不同 Agent 回复 | **同一 Hermes 生态，各自擅长领域** |

---

## 三、核心组件：Profile Router

### 3.1 职责

Router 是新增的核心组件，职责单一：

1. **轮询 iLink 消息**（借鉴 HermesClaw 的 iLink 轮询逻辑）
2. **解析命令前缀**（`/coder`、`/operator`、`/writer`、`/all`、`/whoami`）
3. **路由消息**到对应 Profile 的 Gateway
4. **维护 chat_bindings.json**（持久化聊天↔Profile 绑定关系）
5. **汇总回复**（`/all` 模式下将多个 Gateway 的回复合并返回）

### 3.2 路由规则

```
消息到达 Router
│
├─ 以 /coder 开头 → 路由到 coder Gateway
├─ 以 /operator 开头 → 路由到 operator Gateway
├─ 以 /writer 开头 → 路由到 writer Gateway
├─ 以 /all 开头 → 同时路由到所有 Gateway，汇总回复
├─ 以 /whoami → 读取 chat_bindings.json，返回当前绑定状态
├─ 以 /profile ls → 列出所有可用 Profile
├─ 以 /profile <name> → 切换当前聊天的默认绑定
├─ 其他（无前缀）→ 按 chat_bindings.json 中的默认 Profile 路由
```

### 3.3 响应格式约定

```text
# 单 Profile 模式（无前缀 或 /coder 等）
普通回复，不加前缀

# /all 模式
[coder] 这个功能可以用 Python 的 os.listdir 实现...
[operator] 今天 Reddit 上关于 lawn mower 的讨论有 3 条新帖...
[writer] 帮你润色了一下，语感更自然...

# /whoami
📋 当前绑定: operator（运营助手）
🖥️ 模式: single
👤 可用 Profile: coder, operator, writer
💡 输入 /coder 切换到编码助手

# 切换 Profile
✅ 已切换到 coder Profile 🖥️
```

---

## 四、数据存储：chat_bindings.json

### 4.1 作用

**聊天会话 → Profile 的映射持久化文件**。是整个 MVP 的"当前状态存储箱"。

存储位置：`~/.hermes/profiles/chat_bindings.json`

### 4.2 数据结构

```json
{
  "o9cq804d...o9I@im.wechat": {
    "profile": "operator",
    "mode": "single",
    "updated_at": "2026-06-19T05:00:00Z",
    "history": {
      "coder": "session_id_abc",
      "operator": "session_id_def"
    }
  }
}
```

| 字段 | 类型 | 说明 |
|:----|:----|:------|
| `profile` | string | 当前绑定的 Profile 名称 |
| `mode` | string | `"single"`（单发）或 `"all"`（全部回复） |
| `updated_at` | ISO 8601 | 最后切换时间 |
| `history` | object | 每个 Profile 的独立会话 ID（切换回来时可续上对话）|

### 4.3 生命周期

```python
# Router 启动时：自动创建（如不存在）
if not os.path.exists(BINDINGS_PATH):
    write_json(BINDINGS_PATH, {})

# 首次聊天时：自动绑定默认 Profile
if chat_id not in bindings:
    bindings[chat_id] = {
        "profile": available_profiles[0],  # 或 "default"
        "mode": "single",
        "updated_at": now(),
        "history": {}
    }

# 切换时：更新绑定 + 持久化
bindings[chat_id]["profile"] = "coder"
bindings[chat_id]["updated_at"] = now()
write_json(BINDINGS_PATH, bindings)

# Profile 被删除时：自动回退到默认
if bindings[chat_id]["profile"] not in available:
    bindings[chat_id]["profile"] = "default"
```

### 4.4 设计原则

```
chat_bindings.json 是"状态存储"，不是"配置"

✅ Router 自动创建和维护
✅ 可手动编辑（应急用）
✅ 删了也不怕（自动重建，所有聊天回到默认 Profile）
❌ 不应纳入版本管理（.gitignore）
❌ 不应多进程同时写（加文件锁）
```

---

## 五、微信命令设计

### 5.1 切换命令

```text
/coder                    → 后续消息全部走 coder Profile
/operator                 → 后续消息全部走 operator Profile
/writer                   → 后续消息全部走 writer Profile
/profile <name>           → 切换到指定 Profile
/profile ls               → 列出所有可用 Profile
/profile default          → 切回默认 Profile
```

### 5.2 临时指定（不改变默认绑定）

```text
/coder 帮我写个脚本        → 本条走 coder，不影响默认
/operator 今天有啥热点     → 本条走 operator，不影响默认
```

### 5.3 多 Profile 组合

```text
/all <query>               → 所有 Profile 同时回复
/whoami                    → 显示当前绑定 + 可用列表
```

---

## 六、部署与运维

### 6.1 前提条件

```bash
# 1. Hermes Agent 已安装并配置微信 Gateway
# 2. 至少创建了 2 个以上 Profile
hermes profile create coder --clone
hermes profile create operator --clone
hermes profile create writer --clone
```

### 6.2 配置每个 Profile 的 Gateway

```bash
cd ~/.hermes/profiles/coder
coder gateway setup   # 配置微信绑定
coder gateway start   # 启动 Gateway

operator gateway setup
operator gateway start

writer gateway setup
writer gateway start
```

### 6.3 Router 启动

```bash
# Router 启动时自动执行：
# 1. 检测所有可用 Profile
# 2. 确保对应 Gateway 在运行（如未运行则自动拉起）
# 3. 开始轮询 iLink 消息

python3 ~/hermes-profile-router/router.py
```

### 6.4 Gateway 状态管理

```bash
# 一键查看所有 Profile 状态
hermes profile list

# 单个 Profile 管理
coder gateway status
coder gateway stop
coder gateway restart

# 批量启动（Router 内置）
routerctl start     # 启动 Router + 所有 Gateway
routerctl stop      # 停止所有
routerctl status    # 查看全部状态
```

---

## 七、边界情况处理

| 场景 | 处理方式 |
|:----|:---------|
| **Profile 被删除** | Router 检测到不存在 → 自动切回 default，通知用户 |
| **新增 Profile** | Router 下次启动时自动发现，无需配置 |
| **Gateway 崩溃** | Router 检测到无响应 → 自动重启该 Gateway |
| **chat_bindings.json 损坏** | 删除后 Router 自动重建，所有聊天回到默认 |
| **多群隔离** | 不同群 ID 独立存储，互不影响 |
| **文件锁** | 使用 `fcntl.flock` 防止多进程同时写入 |

---

## 八、MVP 开发路线图

### Phase 1：Core Router（2-3 天）

- [ ] Fork/参考 HermesClaw 的 iLink 轮询代码
- [ ] 实现 Router 核心：命令解析 + 路由转发
- [ ] 实现 `chat_bindings.json` 读写
- [ ] 支持单 Profile 路由和 `/whoami`

### Phase 2：Profile 管理（1-2 天）

- [ ] 自动发现可用 Profile
- [ ] Gateway 健康检查 + 自动重启
- [ ] `/profile ls`、`/profile <name>` 命令
- [ ] 临时指定（不改变默认绑定）

### Phase 3：多 Profile（1-2 天）

- [ ] `/all` 多 Profile 同时回复
- [ ] 回复前缀 `[Profile名]`
- [ ] 会话历史隔离

### Phase 4：稳定化（1 天）

- [ ] 错误处理 + 重试
- [ ] systemd 服务配置
- [ ] 日志记录
- [ ] 测试

---

## 九、参考资源

- [HermesClaw GitHub](https://github.com/AaronWong1999/hermesclaw) — 原始参考项目
- [Hermes Agent Profile 文档](https://hermes-agent.nousresearch.com/docs/user-guide/profiles) — 官方 Profile 指南
- [Profile 命令参考](https://hermes-agent.nousresearch.com/docs/reference/profile-commands) — 命令详解
- [HermesClaw 分析报告](../20260619/hermesclaw-analysis.md) — 本项目之前的分析
- [MVP 架构图](../20260619/hermes-multi-profile-mvp.excalidraw) — Excalidraw 架构草图

---

## 十、附录：核心伪代码

### Router 主循环（伪代码）

```python
def main():
    bindings = load_bindings()
    available = detect_profiles()
    ensure_gateways(available)
    
    while True:
        messages = poll_ilink()
        for msg in messages:
            cmd = parse_command(msg.text)
            
            if cmd.type == "switch":
                # /coder, /operator, /writer
                bindings[msg.chat_id].profile = cmd.profile
                save_bindings(bindings)
                reply(msg, f"已切换到 {cmd.profile}")
                
            elif cmd.type == "temp":
                # /coder do_something（临时指定）
                gateway = get_gateway(cmd.profile)
                result = gateway.send(msg.text_without_prefix)
                reply(msg, f"[{cmd.profile}] {result}")
                
            elif cmd.type == "all":
                # /all query（全部回复）
                results = []
                for p in available:
                    gw = get_gateway(p)
                    results.append(f"[{p}] {gw.send(msg.text)}")
                reply(msg, "\n\n".join(results))
                
            elif cmd.type == "whoami":
                bind = bindings[msg.chat_id]
                reply(msg, format_status(bind, available))
                
            else:
                # 默认路由
                profile = bindings[msg.chat_id].profile
                gateway = get_gateway(profile)
                result = gateway.send(msg.text)
                reply(msg, result)
```

---

*文档版本：v0.1（MVP 设计草案）*
*编写时间：2026-06-19*
*状态：待评审*
