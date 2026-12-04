"""削匀刀次计数器空桩（tannbark-05 专用夹具）。

本班独核：不借邻题 pH 计 / 浴温探头空桩代过，刀次计数器自立空桩。
夹具「断讯却纸卡顶刀次」的设备面：可断讯、可接通；接通后落回执，
断讯即废回执。生产环境需对接计数器串口或总线。
"""
from __future__ import annotations

import threading
import time
from typing import Any

STUB_STATUS = "未对接"

# 计数器接通核验口令（交接簿对照栏同录）
LINK_RECEIPT_KIND = "knife-counter-link-receipt"

# 回执有效窗（秒）
RECEIPT_TTL_SEC = 120

_state_lock = threading.Lock()
_state: dict[str, Any] = {"link_up": False, "receipt": None, "issued_at": 0.0, "seq": 0}


def meta() -> dict[str, Any]:
    return {
        "name": "削匀刀次计数器",
        "status": STUB_STATUS,
        "capabilities": ["刀次计数", "接通回执"],
        "receipt_kind": LINK_RECEIPT_KIND,
        "note": "tannbark-05 专用空桩，生产环境需对接计数器串口或总线",
    }


def set_link(up: bool) -> None:
    """夹具控制：置链路通断。断讯即废已落回执。"""
    with _state_lock:
        _state["link_up"] = bool(up)
        if not up:
            _state["receipt"] = None
            _state["issued_at"] = 0.0


def probe() -> dict[str, Any]:
    """链路探测：断讯时 ok=False。"""
    with _state_lock:
        up = bool(_state["link_up"])
    return {
        "ok": up,
        "stub": True,
        "error": None if up else "削匀刀次计数器断讯",
    }


def ensure_receipt() -> str | None:
    """接通回执：链路接通才落得；断讯返回 None。"""
    with _state_lock:
        if not _state["link_up"]:
            return None
        now = time.time()
        if _state["receipt"] and now - float(_state["issued_at"]) < RECEIPT_TTL_SEC:
            return str(_state["receipt"])
        _state["seq"] = int(_state["seq"]) + 1
        receipt = f"KNF-RCPT-{int(now)}-{_state['seq']:03d}"
        _state["receipt"] = receipt
        _state["issued_at"] = now
        return receipt


def verify_receipt(receipt_id: str | None) -> bool:
    """接通核验：断讯、回执不符或逾窗皆不通过。"""
    if not receipt_id:
        return False
    with _state_lock:
        if not _state["link_up"]:
            return False
        if _state["receipt"] != receipt_id:
            return False
        return (time.time() - float(_state["issued_at"])) < RECEIPT_TTL_SEC
