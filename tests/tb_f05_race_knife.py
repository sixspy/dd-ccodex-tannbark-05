"""tannbark-05 争用测：刀次写入令牌双成须红（须先红）。

争用面「刀次写入令牌」：同一场次并发双取令牌，恰一成一败；
双成即事故。并发双请求脚本见 race_tb_f05_knife.py。
"""
from __future__ import annotations

import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["TANNBARK_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend.store import bootstrap  # noqa: E402
from race_tb_f05_knife import count_success, fire_pair  # noqa: E402

RACE_BATCH_ID = 2  # 争用测专用场次，避开测甲的 1 号场次


def _login(client: TestClient, user: str = "tanner", password: str = "bark-demo") -> dict:
    r = client.post("/api/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


def _post(client: TestClient, headers: dict):
    def post(path: str, payload: dict) -> dict:
        r = client.post(path, json=payload, headers=headers)
        try:
            body = r.json()
        except Exception:
            body = {}
        return {"status": r.status_code, "body": body}

    return post


def test_刀次写入令牌双成须红():
    bootstrap()
    with TestClient(app) as c1, TestClient(app) as c2:
        h = _login(c1)
        results = fire_pair(
            _post(c1, h),
            _post(c2, h),
            "/api/gauge/knife/token",
            {"batch_id": RACE_BATCH_ID},
        )
        ok = count_success(results)
        # 收尾：胜者令牌归还，免碍他测
        for res in results:
            body = res.get("body") or {}
            if res.get("status") == 200 and body.get("nonce"):
                c1.post(
                    "/api/gauge/knife/token/release",
                    json={"batch_id": RACE_BATCH_ID, "nonce": body["nonce"]},
                    headers=h,
                )
        assert ok == 1, f"刀次写入令牌双成须红（实际成功 {ok} 路）"
        assert count_success(results) + sum(
            1 for r in results if r.get("status") != 200
        ) == 2
