"""仅登记本项目的回合摘要并检查收尾回执。无网络或发布功能。"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".private"


def digest(s):
    return hashlib.sha256(("PLAN-B/" + s).encode()).hexdigest()


def current_turn():
    for thread in (os.environ.get("CODEX_THREAD_ID"), os.environ.get("CODEX_SESSION_ID")):
        if not thread:
            continue
        f = STATE / "active" / digest(thread)
        if f.is_file():
            key = f.read_text(encoding="ascii")
            if re.fullmatch("[0-9a-f]{64}", key):
                return key
    return ""


def handle(event):
    kind = event.get("hook_event_name")
    session, turn = event.get("session_id"), event.get("turn_id")
    if (not session or not turn or event.get("agent_id") or event.get("agent_type")
            or kind not in ("UserPromptSubmit", "Stop") or event.get("stop_hook_active")
            or (STATE / "PAUSE").exists() or not event.get("cwd")):
        return
    cwd = Path(event["cwd"]).resolve()
    if not cwd.is_relative_to(ROOT) or any((d / ".git").exists()
            for d in (cwd, *cwd.parents) if d != ROOT and d.is_relative_to(ROOT)):
        return
    key = digest(session + "/" + turn)
    receipt = STATE / "turns" / (key + ".json")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    if kind == "UserPromptSubmit":
        active = STATE / "active" / digest(session)
        active.parent.mkdir(parents=True, exist_ok=True)
        active.write_text(key, encoding="ascii")
        if not receipt.exists():
            receipt.write_text('{"state":"pending"}', encoding="ascii")
        return
    if not receipt.exists():
        receipt.write_text('{"state":"pending"}', encoding="ascii")
    if receipt.exists():
        obj = json.loads(receipt.read_text(encoding="utf-8"))
        if obj.get("state") == "verified" and re.fullmatch("[0-9a-f]{40}", obj.get("sha", "")):
            return
    marker = receipt.with_suffix(".reminded")
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        return
    return {"decision": "block", "reason": "PLAN-B 本回合缺核验回执。按 AGENTS.md 核查并补做一次，遵守暂停与保密。已有记录只复核，不重复发布。无法补传则说明原因并结束。"}


if __name__ == "__main__":
    try:
        result = handle(json.load(sys.stdin.buffer))
        if result:
            print(json.dumps(result))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
