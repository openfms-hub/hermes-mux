"""
hermes-mux bindings — chat_bindings.json 管理模块

负责聊天↔Profile 绑定关系的持久化存储、读写、自动修复。
"""

import json
import os
import fcntl
from datetime import datetime, timezone

BINDINGS_PATH = os.path.expanduser("~/.hermes/profiles/chat_bindings.json")


def load():
    """加载 chat_bindings.json，如不存在则返回空字典"""
    if not os.path.exists(BINDINGS_PATH):
        return {}
    with open(BINDINGS_PATH, "r") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_SH)
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}


def save(bindings):
    """持久化写入 chat_bindings.json"""
    os.makedirs(os.path.dirname(BINDINGS_PATH), exist_ok=True)
    with open(BINDINGS_PATH, "w") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        json.dump(bindings, f, indent=2, ensure_ascii=False)


def get_binding(chat_id, available_profiles):
    """获取指定聊天的 Profile 绑定，首次聊天自动绑定"""
    bindings = load()
    if chat_id not in bindings:
        bindings[chat_id] = {
            "profile": available_profiles[0] if available_profiles else "default",
            "mode": "single",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "history": {},
        }
        save(bindings)
    return bindings[chat_id]


def set_binding(chat_id, profile_name, mode="single"):
    """设置指定聊天的 Profile 绑定"""
    bindings = load()
    bindings[chat_id] = {
        "profile": profile_name,
        "mode": mode,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "history": bindings.get(chat_id, {}).get("history", {}),
    }
    save(bindings)


def resolve(chat_id, message_text, available_profiles):
    """
    解析消息，返回 (target_profile, mode, should_persist)

    - /coder xxx → ("coder", "single", False)  临时指定
    - /profile coder → ("coder", "single", True) 持久切换
    - /all xxx → (None, "all", False)  全部回复
    - /whoami → (None, "whoami", False) 状态查询
    - xxx → (默认绑定, "single", False) 普通消息
    """
    text = message_text.strip()

    # /whoami
    if text == "/whoami":
        return (None, "whoami", False)

    # /profile ls
    if text == "/profile ls":
        return (None, "profile_ls", False)

    # /profile <name>
    if text.startswith("/profile "):
        name = text[len("/profile "):].strip()
        if name in available_profiles:
            return (name, "single", True)
        return (None, "profile_not_found", False)

    # /all <message>
    if text.startswith("/all "):
        return (None, "all", False)

    # /coder xxx / /operator xxx / /writer xxx — 临时指定
    for p in available_profiles:
        prefix = f"/{p} "
        if text.startswith(prefix):
            return (p, "single_temp", False)

    # 普通消息 → 默认绑定
    binding = get_binding(chat_id, available_profiles)
    return (binding["profile"], binding["mode"], False)
