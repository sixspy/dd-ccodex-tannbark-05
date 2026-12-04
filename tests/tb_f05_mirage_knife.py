"""tannbark-05 测乙：削匀页把断讯刷成可写假绿（须先红）。

削匀页（frontend/js/views/gauge.js）在刀次计数器断讯时，
必须把正式写入口禁用并呈红，不得刷成可写假绿；
纸卡表单只能投影子匣。本测只核削匀页与前端接口层，不动他页。
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAUGE_JS = ROOT / "frontend" / "js" / "views" / "gauge.js"
API_JS = ROOT / "frontend" / "js" / "api.js"


def _gauge_src() -> str:
    return GAUGE_JS.read_text(encoding="utf-8")


def test_削匀页拉取刀次链路状态():
    src = _gauge_src()
    assert "knifeStatus" in src, "削匀页未拉取刀次链路状态"


def test_断讯写入口禁用不得假绿():
    src = _gauge_src()
    assert "knifeWritable" in src, "削匀页无链路可写口径"
    assert ':disabled="!knifeWritable"' in src, "正式写入口未按链路禁用"
    assert "断讯" in src, "断讯态未上页"
    assert "knifeWritable ? 'ok' : 'bad'" in src, "断讯不得刷绿，须呈红"


def test_纸卡表单只投影子匣():
    src = _gauge_src()
    assert "knifePaperCard" in src, "纸卡表单未定向影子匣"
    assert "接通回执未落禁抬正式刀次" in src, "独核句未上页"


def test_接口层备齐刀次端点():
    src = API_JS.read_text(encoding="utf-8")
    for name in ["knifeStatus", "knifeToken", "knifeFormal", "knifePaperCard", "knifeLedger"]:
        assert name in src, f"接口层缺 {name}"
