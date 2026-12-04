"""实体级互斥，防止并发结批与重复扣面积。"""
from __future__ import annotations

import contextlib
import sqlite3
import threading
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# 争用面临界区：共享连接上的写＋提交串行化，防并发双请求事务交错。
_op_lock = threading.RLock()


@contextlib.contextmanager
def write_critical():
    """刀次链写临界区（可重入）：同一时刻只许一路写事务落库。"""
    with _op_lock:
        yield


def acquire(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str, ttl_sec: int = 900) -> None:
    kind = kind.strip()
    conn.execute(
        """
        INSERT INTO mutex_locks (kind, ref_id, holder, acquired_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(kind, ref_id) DO UPDATE SET
          holder=excluded.holder,
          acquired_at=excluded.acquired_at
        WHERE mutex_locks.holder = excluded.holder
        """,
        (kind, ref_id, holder, _now()),
    )
    row = conn.execute(
        "SELECT holder FROM mutex_locks WHERE kind=? AND ref_id=?",
        (kind, ref_id),
    ).fetchone()
    if row and row["holder"] != holder:
        raise PermissionError(f"资源被 {row['holder']} 占用")
    conn.commit()


def release(conn: sqlite3.Connection, kind: str, ref_id: int, holder: str) -> None:
    conn.execute(
        "DELETE FROM mutex_locks WHERE kind=? AND ref_id=? AND holder=?",
        (kind, ref_id, holder),
    )
    conn.commit()


def list_locks(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT id, kind, ref_id, holder, acquired_at FROM mutex_locks ORDER BY acquired_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


# ---- 刀次写入令牌（tannbark-05 争用面） ----
# 与上位互斥不同：令牌按 nonce 非重入，同席位并发双取也只成一路，
# 双成即事故（争用测 tb_f05_race_knife 把守）。


def acquire_token(
    conn: sqlite3.Connection, kind: str, ref_id: int, holder: str, nonce: str
) -> None:
    """非重入令牌：纯 INSERT，占坑即唯一；同人不同 nonce 也不得重入。"""
    kind = kind.strip()
    nonce = nonce.strip()
    if not nonce:
        raise PermissionError("令牌 nonce 不能为空")
    with write_critical():
        try:
            conn.execute(
                """
                INSERT INTO mutex_tokens (kind, ref_id, holder, nonce, acquired_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (kind, ref_id, holder, nonce, _now()),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            row = conn.execute(
                "SELECT holder FROM mutex_tokens WHERE kind=? AND ref_id=?",
                (kind, ref_id),
            ).fetchone()
            who = row["holder"] if row else "他人"
            raise PermissionError(f"刀次写入令牌被 {who} 持有") from exc


def verify_token(conn: sqlite3.Connection, kind: str, ref_id: int, nonce: str) -> None:
    """令牌核验：无令牌或 nonce 不符皆拒。"""
    row = conn.execute(
        "SELECT nonce FROM mutex_tokens WHERE kind=? AND ref_id=?",
        (kind, ref_id),
    ).fetchone()
    if not row or not nonce or row["nonce"] != nonce:
        raise PermissionError("刀次写入令牌未落或不符")


def release_token(conn: sqlite3.Connection, kind: str, ref_id: int, nonce: str) -> None:
    with write_critical():
        conn.execute(
            "DELETE FROM mutex_tokens WHERE kind=? AND ref_id=? AND nonce=?",
            (kind, ref_id, nonce),
        )
        conn.commit()


def token_status(conn: sqlite3.Connection, kind: str, ref_id: int) -> dict:
    row = conn.execute(
        "SELECT holder, acquired_at FROM mutex_tokens WHERE kind=? AND ref_id=?",
        (kind, ref_id),
    ).fetchone()
    if not row:
        return {"held": False, "holder": ""}
    return {"held": True, "holder": row["holder"], "acquired_at": row["acquired_at"]}