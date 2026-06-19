#!/usr/bin/env python3
"""
hermes-mux — 入口点

一个微信连接，多个 Hermes Profile。
"""

import sys
import os
import time
import signal

# 确保包在路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hermes_mux import profiles, bindings, router


def main():
    print("🧩 Hermes Mux v0.1.0")
    print("=" * 40)

    # 1. 发现可用 Profile
    available = profiles.discover()
    print(f"📋 发现 {len(available)} 个 Profile: {', '.join(available)}")

    # 2. 确保所有 Gateway 在运行
    print("🚀 检查 Gateway 状态...")
    statuses = profiles.ensure_all_running(available)
    running = [p for p, s in statuses.items() if s]
    print(f"✅ {len(running)}/{len(available)} Gateway 运行中")

    # 3. 启动 iLink 轮询（MVP 阶段用 stdin 模拟）
    #    正式版：参考 HermesClaw 的 iLink 轮询逻辑
    print("\n📡 等待消息...（输入 exit 退出）")
    print("-" * 40)

    def handle_message(chat_id, text):
        reply = router.route(chat_id, text)
        print(f"\n回复:\n{reply}\n")
        print("-" * 40)

    # 简单交互循环 — 开发调试用
    # 正式版替换为 iLink 长轮询
    while True:
        try:
            line = input("> ").strip()
            if line.lower() in ("exit", "quit", "/exit"):
                break
            if line:
                handle_message("debug_chat", line)
        except (EOFError, KeyboardInterrupt):
            break

    print("\n👋 再见")


if __name__ == "__main__":
    main()
