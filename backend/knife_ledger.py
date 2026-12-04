"""刀次台账服务（tannbark-05）：正式匣与影子匣的落库边界。

独核句：纸卡只能进影子匣，接通回执未落禁抬正式刀次。
- 正式刀次匣 knife_formal_counts：唯甲路径同事务可写，每行必带有效回执与令牌 nonce。
- 影子刀次匣 knife_shadow_cards：纸卡唯一去向，永不升正（无迁入正式匣路径，禁双轨）。
落库边界可断言：行数、口令均可对照。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from backend import policy

# 匣子口令（交接簿对照栏同录）
FORMAL_BOX_KEY = "knife-formal-box"
SHADOW_BOX_KEY = "knife-shadow-box"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def boxes() -> dict[str, str]:
    return {"formal": FORMAL_BOX_KEY, "shadow": SHADOW_BOX_KEY}


def formal_count(conn: sqlite3.Connection, batch_id: int | None = None) -> int:
    if batch_id is None:
        return int(conn.execute("SELECT COUNT(*) FROM knife_formal_counts").fetchone()[0])
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM knife_formal_counts WHERE batch_id=?", (batch_id,)
        ).fetchone()[0]
    )


def shadow_count(conn: sqlite3.Connection, batch_id: int | None = None) -> int:
    if batch_id is None:
        return int(conn.execute("SELECT COUNT(*) FROM knife_shadow_cards").fetchone()[0])
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM knife_shadow_cards WHERE batch_id=?", (batch_id,)
        ).fetchone()[0]
    )


def list_formal(conn: sqlite3.Connection, batch_id: int | None = None) -> list[dict]:
    sql = "SELECT * FROM knife_formal_counts"
    args: tuple = ()
    if batch_id is not None:
        sql += " WHERE batch_id=?"
        args = (batch_id,)
    sql += " ORDER BY id DESC"
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def list_shadow(conn: sqlite3.Connection, batch_id: int | None = None) -> list[dict]:
    sql = "SELECT * FROM knife_shadow_cards"
    args: tuple = ()
    if batch_id is not None:
        sql += " WHERE batch_id=?"
        args = (batch_id,)
    sql += " ORDER BY id DESC"
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def insert_shadow_card(
    conn: sqlite3.Connection,
    *,
    batch_id: int,
    card_no: str,
    passes: int,
    link_state: str,
    operator: str,
    note: str = "",
) -> int:
    """影子匣唯一入口：纸卡只能进影子匣。"""
    cur = conn.execute(
        """
        INSERT INTO knife_shadow_cards
        (batch_id, card_no, passes, link_state, operator, carded_at, note)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (batch_id, card_no, passes, link_state, operator, _now(), note or ""),
    )
    return int(cur.lastrowid)


def insert_formal_count(
    conn: sqlite3.Connection,
    *,
    batch_id: int,
    passes: int,
    receipt_id: str,
    token_nonce: str,
    operator: str,
    note: str = "",
) -> int:
    """正式匣唯一入口：仅削匀计数服务甲路径同事务调用。"""
    cur = conn.execute(
        """
        INSERT INTO knife_formal_counts
        (batch_id, passes, source, receipt_id, token_nonce, operator, counted_at, note)
        VALUES (?, ?, '计数器', ?, ?, ?, ?, ?)
        """,
        (batch_id, passes, receipt_id, token_nonce, operator, _now(), note or ""),
    )
    return int(cur.lastrowid)


def assert_formal_boundary(conn: sqlite3.Connection, batch_id: int) -> None:
    """台账校验（同事务内）：正式匣每行必带有效回执与令牌 nonce。"""
    rows = conn.execute(
        """
        SELECT id FROM knife_formal_counts
        WHERE batch_id=? AND (receipt_id='' OR token_nonce='')
        """,
        (batch_id,),
    ).fetchall()
    if rows:
        raise policy.RuleError("正式刀次匣边界失守：存在无回执或无令牌行")


def ledger_snapshot(conn: sqlite3.Connection, batch_id: int | None = None) -> dict:
    """台账对照：两匣行数与明细，落库边界可断言。"""
    return {
        "boxes": boxes(),
        "formal_count": formal_count(conn, batch_id),
        "shadow_count": shadow_count(conn, batch_id),
        "formal": list_formal(conn, batch_id),
        "shadow": list_shadow(conn, batch_id),
    }
