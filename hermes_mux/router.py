"""
hermes-mux router — 核心路由逻辑

解析微信消息，根据命令前缀路由到对应 Profile 的 Gateway。
"""

import time
import subprocess
import shlex

from . import bindings
from . import profiles


def format_whoami(chat_id, binding, available):
    """格式化 /whoami 回复"""
    current = binding.get("profile", "unknown")
    mode = binding.get("mode", "single")
    lines = [
        "📋 **Hermes Mux 状态**",
        f"当前绑定: **{current}**",
        f"模式: {'单发' if mode == 'single' else '全部回复'}",
        "",
        "👤 可用 Profile:",
    ]
    for p in available:
        marker = " ✅" if p == current else ""
        lines.append(f"  `/{p}` — {p}{marker}")
    lines.extend([
        "",
        "💡 输入 `/<name> 消息` 临时指定 Profile",
        "💡 输入 `/profile <name>` 持久切换",
        "💡 输入 `/all 消息` 同时发给所有 Profile",
    ])
    return "\n".join(lines)


def format_profile_list(available):
    """格式化 /profile ls 回复"""
    lines = ["👤 **可用 Profile**", ""]
    for p in available:
        lines.append(f"  `/{p}` → `{p}` Profile")
    lines.append("")
    lines.append("💡 输入 `/profile <name>` 切换到指定 Profile")
    return "\n".join(lines)


def route(chat_id, message_text):
    """
    路由一条消息到正确的 Profile Gateway。

    返回回复消息文本（由外部负责发送到 iLink）。
    """
    available = profiles.discover()

    # 解析消息
    target, mode, should_persist = bindings.resolve(
        chat_id, message_text, available
    )

    # /whoami
    if mode == "whoami":
        binding = bindings.get_binding(chat_id, available)
        return format_whoami(chat_id, binding, available)

    # /profile ls
    if mode == "profile_ls":
        return format_profile_list(available)

    # /profile <name> — Profile 不存在
    if mode == "profile_not_found":
        return f"❌ Profile '{message_text.replace('/profile ', '')}' 不存在。可用: {', '.join(available)}"

    # /profile <name> — 持久切换
    if should_persist:
        bindings.set_binding(chat_id, target)
        return f"✅ 已切换到 **{target}** Profile"

    # /all — 发给所有 Profile
    if mode == "all":
        # 去掉 /all 前缀
        query = message_text[len("/all "):]
        results = []
        for p in available:
            reply = send_to_profile(p, query)
            results.append(f"[{p}] {reply.strip()}")
        return "\n\n---\n\n".join(results)

    # /coder xxx / /operator xxx — 临时指定
    if mode == "single_temp":
        # 去掉 /coder 前缀
        query = message_text[len(f"/{target} "):]
        return send_to_profile(target, query)

    # 普通消息 → 默认绑定
    binding = bindings.get_binding(chat_id, available)
    return send_to_profile(binding["profile"], message_text)


def send_to_profile(profile_name, message):
    """
    发送消息到指定 Profile 的 Gateway 并获取回复。

    MVP 使用 hermes chat -q 方式（单次查询）。
    后续可以改为 HTTP 请求 Gateway API。
    """
    # 构造安全的命令
    cmd = ["hermes", "-p", profile_name, "chat", "-q", message]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )
        output = result.stdout.strip()
        if not output:
            output = result.stderr.strip()
        return output if output else "(无回复)"
    except subprocess.TimeoutExpired:
        return "(超时)"
    except Exception as e:
        return f"(错误: {e})"
