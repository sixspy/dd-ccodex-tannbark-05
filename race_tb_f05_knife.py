"""tannbark-05 争用夹具：并发双请求「刀次写入令牌」。

对活栈双发同一批次的刀次写入令牌申请，恰一成方绿，双成即事故（红）。

用法：
    python race_tb_f05_knife.py --base http://localhost:13240 --batch 2

退出码：0=恰一成（绿）；1=双成（红，令牌失守）；2=双败或异常（红，链路缺失）。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import urllib.error
import urllib.request

TOKEN_PATH = "/api/gauge/knife/token"


def fire_pair(post_a, post_b, path: str, payload: dict) -> list[dict]:
    """并发双请求：post_a / post_b 为同一路径的两路提交。"""
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        fut_a = ex.submit(post_a, path, payload)
        fut_b = ex.submit(post_b, path, payload)
        return [fut_a.result(), fut_b.result()]


def count_success(results: list[dict]) -> int:
    return sum(1 for r in results if 200 <= int(r.get("status", 0)) < 300)


def verdict(results: list[dict]) -> str:
    n = count_success(results)
    if n >= 2:
        return "双成"
    if n == 1:
        return "恰一成"
    return "双败"


def _urllib_post(base: str, token: str):
    def post(path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            base.rstrip("/") + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "X-Token": token},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return {"status": resp.status, "body": json.loads(resp.read().decode("utf-8") or "{}")}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8") or "{}"
            try:
                body = json.loads(raw)
            except json.JSONDecodeError:
                body = {"raw": raw}
            return {"status": e.code, "body": body}

    return post


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="tannbark-05 刀次写入令牌并发双请求")
    ap.add_argument("--base", default="http://localhost:13240")
    ap.add_argument("--batch", type=int, default=2)
    ap.add_argument("--user", default="tanner")
    ap.add_argument("--password", default="bark-demo")
    args = ap.parse_args(argv)

    login = _urllib_post(args.base, "")
    r = login("/api/login", {"username": args.user, "password": args.password})
    token = (r.get("body") or {}).get("token")
    if not token:
        print(f"登录失败：{r}")
        return 2

    post = _urllib_post(args.base, token)
    results = fire_pair(post, post, TOKEN_PATH, {"batch_id": args.batch})
    v = verdict(results)
    print(f"争用面：刀次写入令牌 · 批次 {args.batch}")
    for i, res in enumerate(results, 1):
        print(f"  请求{i}: status={res.get('status')} body={res.get('body')}")
    print(f"判定：{v}")
    # 收尾：胜者令牌归还，免碍后续班次复跑
    for res in results:
        body = res.get("body") or {}
        if res.get("status") == 200 and body.get("nonce"):
            rel = post("/api/gauge/knife/token/release", {"batch_id": args.batch, "nonce": body["nonce"]})
            print(f"  令牌归还: status={rel.get('status')}")
    return {"恰一成": 0, "双成": 1}.get(v, 2)


if __name__ == "__main__":
    sys.exit(main())
