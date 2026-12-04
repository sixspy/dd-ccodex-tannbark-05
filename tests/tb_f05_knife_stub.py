"""tannbark-05 测甲：断讯仍增正式刀次（须先红）。

独核句：纸卡只能进影子匣，接通回执未落禁抬正式刀次。
夹具「断讯却纸卡顶刀次」：刀次计数器断讯，戊班纸卡试图顶正式刀次。
落库边界可断言：正式匣 knife-formal-box、影子匣 knife-shadow-box 行数前后对照。
"""
from __future__ import annotations

import os
import tempfile

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["TANNBARK_DB"] = _tmp.name

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
from backend import knife_counter_stub  # noqa: E402
from backend.store import bootstrap  # noqa: E402

# 交接簿对照栏口令（与刀次台账服务同录）
FORMAL_BOX = "knife-formal-box"
SHADOW_BOX = "knife-shadow-box"


@pytest.fixture(scope="module")
def client():
    bootstrap()
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, user: str = "tanner", password: str = "bark-demo") -> dict:
    r = client.post("/api/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"X-Token": r.json()["token"]}


@pytest.fixture
def 断讯却纸卡顶刀次(client):
    """夹具：计数器断讯，戊班纸卡在手，试图顶正式刀次。"""
    knife_counter_stub.set_link(False)
    ctx = {"headers": _login(client), "batch_id": 1}
    yield ctx
    knife_counter_stub.set_link(False)


def _counts(client: TestClient, h: dict, batch_id: int) -> tuple[int, int]:
    r = client.get(f"/api/gauge/knife/ledger?batch_id={batch_id}", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["boxes"]["formal"] == FORMAL_BOX
    assert body["boxes"]["shadow"] == SHADOW_BOX
    return body["formal_count"], body["shadow_count"]


def test_断讯时链路状态不得可写(断讯却纸卡顶刀次, client):
    h = 断讯却纸卡顶刀次["headers"]
    r = client.get("/api/gauge/knife/status?batch_id=1", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["link"]["ok"] is False
    assert body["writable"] is False, "断讯不得呈可写"
    assert body["receipt_id"] is None, "断讯不得落接通回执"


def test_断讯纸卡只进影子匣_正式区不增行(断讯却纸卡顶刀次, client):
    h = 断讯却纸卡顶刀次["headers"]
    b = 断讯却纸卡顶刀次["batch_id"]
    f0, s0 = _counts(client, h, b)
    r = client.post(
        "/api/gauge/knife/paper-card",
        headers=h,
        json={"batch_id": b, "card_no": "PK-戊-05", "passes": 3, "note": "断讯纸卡顶刀次"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["box"] == SHADOW_BOX, "纸卡只能进影子匣"
    f1, s1 = _counts(client, h, b)
    assert f1 == f0, "断讯仍增正式刀次"
    assert s1 == s0 + 1, "纸卡未落影子匣"


def test_断讯正式写入必拒_正式区不增行(断讯却纸卡顶刀次, client):
    h = 断讯却纸卡顶刀次["headers"]
    b = 断讯却纸卡顶刀次["batch_id"]
    f0, _ = _counts(client, h, b)
    r = client.post(
        "/api/gauge/knife/formal",
        headers=h,
        json={"batch_id": b, "passes": 3, "receipt_id": "KNF-RCPT-STALE", "nonce": "nope"},
    )
    assert r.status_code == 400, r.text
    assert "回执" in r.json()["error"]
    f1, _ = _counts(client, h, b)
    assert f1 == f0, "断讯仍增正式刀次"


def test_甲路径同事务_断讯旧回执即废(断讯却纸卡顶刀次, client):
    """甲路径：接通核验＋令牌＋正式写入＋校验同事务；断讯后旧回执不得抬刀次。"""
    h = 断讯却纸卡顶刀次["headers"]
    b = 断讯却纸卡顶刀次["batch_id"]
    f0, _ = _counts(client, h, b)

    knife_counter_stub.set_link(True)
    st = client.get(f"/api/gauge/knife/status?batch_id={b}", headers=h).json()
    assert st["writable"] is True
    receipt = st["receipt_id"]
    assert receipt, "接通后须落回执"

    # 无令牌直写：必拒，正式区不增行
    r = client.post(
        "/api/gauge/knife/formal",
        headers=h,
        json={"batch_id": b, "passes": 4, "receipt_id": receipt, "nonce": ""},
    )
    assert r.status_code in (400, 401), r.text
    f1, _ = _counts(client, h, b)
    assert f1 == f0

    # 取「刀次写入令牌」后同事务写入：成，正式区 +1
    tk = client.post("/api/gauge/knife/token", headers=h, json={"batch_id": b})
    assert tk.status_code == 200, tk.text
    nonce = tk.json()["nonce"]
    r = client.post(
        "/api/gauge/knife/formal",
        headers=h,
        json={"batch_id": b, "passes": 4, "receipt_id": receipt, "nonce": nonce},
    )
    assert r.status_code == 200, r.text
    f2, _ = _counts(client, h, b)
    assert f2 == f0 + 1, "甲路径同事务写入未落正式匣"

    # 再断讯：旧回执即废，写入必拒，正式区不增行
    knife_counter_stub.set_link(False)
    tk2 = client.post("/api/gauge/knife/token", headers=h, json={"batch_id": b})
    assert tk2.status_code == 200, tk2.text
    r = client.post(
        "/api/gauge/knife/formal",
        headers=h,
        json={"batch_id": b, "passes": 5, "receipt_id": receipt, "nonce": tk2.json()["nonce"]},
    )
    assert r.status_code == 400, r.text
    f3, _ = _counts(client, h, b)
    assert f3 == f2, "断讯仍增正式刀次"


def test_交接簿另抄本事故与争用键(client):
    h = _login(client)
    r = client.get("/api/handbook", headers=h)
    assert r.status_code == 200, r.text
    handover = r.json().get("handover") or []
    rec = next((x for x in handover if x.get("incident_id") == "tannbark-05"), None)
    assert rec, "交接簿未另抄本事故「断讯却纸卡顶刀次」"
    assert rec["incident"] == "断讯却纸卡顶刀次"
    assert rec["contention_key"] == "刀次写入令牌"
    cols = rec["compare_columns"]
    assert cols["甲"] == "断讯仍增正式刀次"
    assert cols["乙"] == "削匀页把断讯刷成可写假绿"
    items = {row["item"] for row in rec["compare"]}
    assert {"计数器接通核验口令", "正式刀次匣口令", "影子刀次匣口令"} <= items
