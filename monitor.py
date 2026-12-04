#!/usr/bin/env python3
"""VPS 捡漏监控: 每 10 分钟检查 CloudCone / RackNerd, 有变化才经 PushPlus 推微信.

用法: python3 monitor.py
环境变量 PUSHPLUS_TOKEN: PushPlus 一对一推送 token, 没有则只打印不推送.
状态文件 state.json: 记录上次结果, 只有状态变化才推送, 首次运行只保存不推送.
只用标准库, 不用装任何依赖.
"""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
TIMEOUT = 25
BASE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE, "state.json")
TARGETS_FILE = os.path.join(BASE, "targets.json")


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.status, r.read().decode("utf-8", "ignore")


def check_cloudcone(t):
    # 官方黑五页面: 有 "BF-26-SSD-VPS-1" 且有 "13.89" 且无售罄词 = 有货
    try:
        status, html = fetch(t["url"])
    except Exception as e:
        return {"status": "error", "error": str(e)}
    if status != 200:
        return {"status": "error", "error": f"HTTP {status}"}
    low = html.lower()
    sold_out = any(w in low for w in ("out of stock", "sold out", "unavailable"))
    has_plan = "BF-26-SSD-VPS-1" in html
    has_price = "13.89" in html
    return {
        "status": "ok",
        "in_stock": bool(has_plan and has_price and not sold_out),
        "price": 13.89 if has_price else None,
        "plan_found": has_plan,
        "sold_out_word": sold_out,
    }


def check_racknerd(t):
    # 官方 specials 页: 找到 1 GB 套餐块里的价格
    try:
        status, html = fetch(t["url"])
    except Exception as e:
        return {"status": "error", "error": str(e)}
    if status != 200:
        return {"status": "error", "error": f"HTTP {status}"}
    m = re.search(r"1 GB</span>.*?\$(\d+\.\d{2})", html, re.S)
    if not m:
        return {"status": "unknown", "error": "1GB plan block not found"}
    return {"status": "ok", "in_stock": True, "price": float(m.group(1))}


CHECKS = {"cloudcone": check_cloudcone, "racknerd": check_racknerd}


def push(title, content):
    token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    if not token:
        print(f"[push skipped, no token] {title}\n{content}")
        return
    data = json.dumps(
        {"token": token, "title": title, "content": content, "template": "txt"}
    ).encode()
    req = urllib.request.Request(
        "https://www.pushplus.plus/send",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        print("pushplus:", r.status, r.read().decode()[:200])


def main():
    targets = json.load(open(TARGETS_FILE, encoding="utf-8"))["targets"]
    old = {}
    if os.path.exists(STATE_FILE):
        try:
            old = json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            old = {}
    new = {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for t in targets:
        tid = t["id"]
        fn = CHECKS.get(tid)
        res = fn(t) if fn else {"status": "error", "error": "no checker"}
        res["checked_at"] = now
        new[tid] = res
        prev = old.get(tid, {})
        print(f"[{tid}] {res}")
        if res.get("status") != "ok":
            print(f"  -> skip notify (status {res.get('status')})")
            continue
        if not prev:
            print("  -> first run, save state only")
            continue
        if tid == "cloudcone":
            if prev.get("in_stock") and not res["in_stock"]:
                push(
                    "CloudCone $13.89 没了",
                    "BF-26-SSD-VPS-1 的 $13.89 标价不见了, 可能是涨价、下架或售罄, 快去官网看一眼: https://hello.cloudcone.com/bf-2026-ssd-vps-sale/",
                )
            elif not prev.get("in_stock") and res["in_stock"]:
                push(
                    "CloudCone $13.89 有货了",
                    "BF-26-SSD-VPS-1 $13.89/年又出现了, 链接: https://hello.cloudcone.com/bf-2026-ssd-vps-sale/",
                )
        elif tid == "racknerd":
            prev_price = prev.get("price")
            price = res.get("price")
            target = t.get("alert_below", 15.98)
            if price is not None and price <= target and (prev_price is None or prev_price > target):
                push(
                    f"RackNerd 1GB 降到 ${price} 了",
                    f"1GB KVM 现在 ${price}/年, 达到你的目标价 ${target}, 链接: https://www.racknerd.com/specials/",
                )
            elif prev_price is not None and price is not None and price < prev_price:
                push(
                    f"RackNerd 1GB 降价: ${prev_price} -> ${price}",
                    f"1GB KVM 现在 ${price}/年, 链接: https://www.racknerd.com/specials/",
                )
    json.dump(new, open(STATE_FILE, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print("state saved")


if __name__ == "__main__":
    main()
