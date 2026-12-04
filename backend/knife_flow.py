"""削匀刀次计数服务（tannbark-05 主链路）。

主链路：削匀刀次计数器断讯禁用纸卡顶替。
独核句：纸卡只能进影子匣，接通回执未落禁抬正式刀次。

取舍段（正确性口径写死）——择甲路径单轨，禁双轨并行：
  甲路径＝计数器接通核验＋令牌核验＋正式刀次写入＋台账校验同事务，
          任一失败整体回滚，正式区不增行；断讯即废旧回执。
  弃乙路径（影子升正原子迁入）：影子匣永不升正，纸卡无第二写轨。
"""
from __future__ import annotations

import secrets
import sqlite3

from backend import identity, knife_counter_stub, knife_ledger, mutex, policy

# 争用键（交接簿同录）
KNIFE_TOKEN_KIND = "刀次写入令牌"

CORE_RULE = "纸卡只能进影子匣，接通回执未落禁抬正式刀次"


def _batch_or_raise(conn: sqlite3.Connection, batch_id: int) -> sqlite3.Row:
    batch = conn.execute("SELECT * FROM tan_batches WHERE id=?", (batch_id,)).fetchone()
    if not batch:
        raise policy.RuleError("鞣制场次不存在")
    return batch


def knife_status(conn: sqlite3.Connection, batch_id: int | None = None) -> dict:
    """链路状态：断讯即不可写、无回执；削匀页据此置写入口。"""
    link = knife_counter_stub.probe()
    receipt = knife_counter_stub.ensure_receipt() if link["ok"] else None
    data = {
        "ok": True,
        "link": link,
        "writable": bool(link["ok"] and receipt),
        "receipt_id": receipt,
        "core_rule": CORE_RULE,
        "boxes": knife_ledger.boxes(),
    }
    if batch_id is not None:
        data["formal_count"] = knife_ledger.formal_count(conn, batch_id)
        data["shadow_count"] = knife_ledger.shadow_count(conn, batch_id)
        data["token"] = mutex.token_status(conn, KNIFE_TOKEN_KIND, batch_id)
    return data


def ledger_snapshot(conn: sqlite3.Connection, batch_id: int | None = None) -> dict:
    return {"ok": True, **knife_ledger.ledger_snapshot(conn, batch_id)}


def acquire_write_token(conn: sqlite3.Connection, user: dict, *, batch_id: int) -> dict:
    """取「刀次写入令牌」：非重入，同场次并发双取恰一成。"""
    _batch_or_raise(conn, batch_id)
    nonce = secrets.token_urlsafe(12)
    with mutex.write_critical():
        mutex.acquire_token(conn, KNIFE_TOKEN_KIND, batch_id, user["display_name"], nonce)
        identity.audit(conn, user["username"], "刀次写入令牌", f"取令牌 场次{batch_id}")
    return {"kind": KNIFE_TOKEN_KIND, "ref_id": batch_id, "nonce": nonce}


def release_write_token(conn: sqlite3.Connection, user: dict, *, batch_id: int, nonce: str) -> None:
    with mutex.write_critical():
        mutex.release_token(conn, KNIFE_TOKEN_KIND, batch_id, nonce or "")
        identity.audit(conn, user["username"], "刀次写入令牌", f"还令牌 场次{batch_id}")


def record_paper_card(
    conn: sqlite3.Connection,
    user: dict,
    *,
    batch_id: int,
    card_no: str,
    passes: int,
    note: str = "",
) -> dict:
    """纸卡落账：只能进影子匣，任何链路状态下都不得抬正式刀次。"""
    card_no = policy.require_text(card_no, "纸卡号")
    passes = int(policy.require_positive(passes, "刀次"))
    _batch_or_raise(conn, batch_id)
    link = knife_counter_stub.probe()
    with mutex.write_critical():
        sid = knife_ledger.insert_shadow_card(
            conn,
            batch_id=batch_id,
            card_no=card_no,
            passes=passes,
            link_state="接通" if link["ok"] else "断讯",
            operator=user["display_name"],
            note=note,
        )
        conn.commit()
        identity.audit(conn, user["username"], "纸卡落影子匣", f"{card_no} 场次{batch_id} {passes}刀")
    row = conn.execute("SELECT * FROM knife_shadow_cards WHERE id=?", (sid,)).fetchone()
    return {"item": dict(row), "box": knife_ledger.SHADOW_BOX_KEY}


def record_formal_count(
    conn: sqlite3.Connection,
    user: dict,
    *,
    batch_id: int,
    passes: int,
    receipt_id: str,
    nonce: str,
    note: str = "",
) -> dict:
    """甲路径：接通核验＋令牌核验＋正式写入＋台账校验同事务。

    任一环节失败整体回滚，正式区不增行；令牌随事务了结归还。
    """
    passes = int(policy.require_positive(passes, "刀次"))
    _batch_or_raise(conn, batch_id)
    with mutex.write_critical():
        try:
            # 一核：计数器接通回执（断讯、旧回执、逾窗皆拒）
            if not knife_counter_stub.verify_receipt(receipt_id):
                raise policy.RuleError("计数器接通回执未落，禁抬正式刀次")
            # 二核：刀次写入令牌
            mutex.verify_token(conn, KNIFE_TOKEN_KIND, batch_id, nonce)
            # 三写：正式匣唯一入口
            fid = knife_ledger.insert_formal_count(
                conn,
                batch_id=batch_id,
                passes=passes,
                receipt_id=receipt_id,
                token_nonce=nonce,
                operator=user["display_name"],
                note=note,
            )
            # 四校：台账边界同事务校验
            knife_ledger.assert_formal_boundary(conn, batch_id)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            mutex.release_token(conn, KNIFE_TOKEN_KIND, batch_id, nonce or "")
        identity.audit(conn, user["username"], "正式刀次", f"场次{batch_id} {passes}刀 回执{receipt_id}")
    row = conn.execute("SELECT * FROM knife_formal_counts WHERE id=?", (fid,)).fetchone()
    return {"item": dict(row), "box": knife_ledger.FORMAL_BOX_KEY}
