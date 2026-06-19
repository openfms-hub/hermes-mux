"""
hermes-mux profiles — Profile 发现与 Gateway 管理模块

负责检测 ~/.hermes/profiles/ 下的 Profile、管理 Gateway 生命周期。
"""

import os
import subprocess
import json
import time

HERMES_HOME = os.path.expanduser("~/.hermes")
PROFILES_DIR = os.path.join(HERMES_HOME, "profiles")


def discover():
    """
    扫描 ~/.hermes/profiles/ 目录，返回可用 Profile 名称列表。
    排除 default（作为默认兜底）。
    """
    if not os.path.isdir(PROFILES_DIR):
        return ["default"]
    profiles = []
    for d in sorted(os.listdir(PROFILES_DIR)):
        dpath = os.path.join(PROFILES_DIR, d)
        if os.path.isdir(dpath) and os.path.exists(os.path.join(dpath, "config.yaml")):
            profiles.append(d)
    if "default" not in profiles:
        profiles.insert(0, "default")
    return profiles


def gateway_start(profile_name):
    """启动指定 Profile 的 Gateway"""
    return subprocess.run(
        ["hermes", "-p", profile_name, "gateway", "start"],
        capture_output=True, text=True
    )


def gateway_stop(profile_name):
    """停止指定 Profile 的 Gateway"""
    return subprocess.run(
        ["hermes", "-p", profile_name, "gateway", "stop"],
        capture_output=True, text=True
    )


def gateway_status(profile_name):
    """检查指定 Profile 的 Gateway 是否在运行"""
    result = subprocess.run(
        ["hermes", "-p", profile_name, "gateway", "status"],
        capture_output=True, text=True
    )
    return result.returncode == 0


def ensure_all_running(profiles):
    """确保所有 Profile 的 Gateway 都在运行，未运行的自动拉起"""
    statuses = {}
    for p in profiles:
        running = gateway_status(p)
        statuses[p] = running
        if not running:
            print(f"  🚀 启动 {p} Gateway...")
            result = gateway_start(p)
            time.sleep(2)
            if result.returncode == 0:
                print(f"  ✅ {p} Gateway 已启动")
            else:
                print(f"  ❌ {p} Gateway 启动失败: {result.stderr.strip()}")
    return statuses
