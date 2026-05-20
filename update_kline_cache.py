import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIXED_LIST_PATH = os.path.join(BASE_DIR, "chip_fixed_list.json")
WATCH_POOL_PATH = os.path.join(BASE_DIR, "chip_watch_pool.json")
DAILY_SELECTIONS_PATH = os.path.join(BASE_DIR, "chip_daily_selections.json")
KLINE_CACHE_PATH = os.path.join(BASE_DIR, "kline_cache.json")

MAX_ROWS = 80
MAX_WORKERS = 6
TIMEOUT = 40_000


def load_json(path, default):
    if not os.path.isfile(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_code(code):
    return str(code or "").strip().zfill(6)


def collect_target_codes(today="", explicit_codes=None):
    codes = set()

    for item in load_json(FIXED_LIST_PATH, []):
        code = normalize_code(item.get("code"))
        if code:
            codes.add(code)

    for item in load_json(WATCH_POOL_PATH, []):
        code = normalize_code(item.get("code"))
        if code:
            codes.add(code)

    daily_selections = load_json(DAILY_SELECTIONS_PATH, {})
    if today and today in daily_selections:
        for item in daily_selections.get(today, []):
            code = normalize_code(item.get("code"))
            if code:
                codes.add(code)

    for code in explicit_codes or []:
        code = normalize_code(code)
        if code:
            codes.add(code)

    return sorted(codes)


def normalize_rows(rows):
    normalized = []
    for row in rows:
        dt = row.get("datetime", "")
        if "T" in dt:
            dt = dt.split("T", 1)[0]
        elif hasattr(dt, "strftime"):
            dt = dt.strftime("%Y-%m-%d")
        normalized.append(
            {
                "date": dt,
                "open": float(row["open"]),
                "close": float(row["close"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "volume": float(row["vol"]),
                "amount": float(row["amount"]),
                "turnover": float(row["turnover"]),
                "chg": 0.0,
                "amplitude": 0.0,
            }
        )

    for index, row in enumerate(normalized):
        prev_close = normalized[index - 1]["close"] if index > 0 else row["open"]
        if prev_close:
            row["chg"] = (row["close"] / prev_close - 1) * 100
        mid = (row["high"] + row["low"]) / 2 if (row["high"] + row["low"]) else 0
        if mid:
            row["amplitude"] = (row["high"] - row["low"]) / mid * 100
    return normalized


def fetch_one(code):
    if code.startswith("6"):
        market = "SH"
    elif code.startswith(("8", "9")):
        market = "BJ"
    else:
        market = "SZ"
    command = [
        "opentdx",
        "kline",
        market,
        code,
        "--period",
        "DAILY",
        "--count",
        str(MAX_ROWS),
        "--adjust",
        "QFQ",
        "--json",
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=TIMEOUT / 1000)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "opentdx failed")
    rows = json.loads(result.stdout)
    return code, normalize_rows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=datetime.now().strftime("%Y-%m-%d"))
    parser.add_argument("--codes", nargs="*", default=[])
    args = parser.parse_args()

    target_codes = collect_target_codes(today=args.today, explicit_codes=args.codes)
    if not target_codes:
        print("no target codes for kline refresh")
        return

    existing = load_json(KLINE_CACHE_PATH, {})
    cache = dict(existing)
    success = 0
    failed = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(fetch_one, code): code for code in target_codes}
        for future in as_completed(futures):
            code = futures[future]
            try:
                _, rows = future.result()
                if rows:
                    cache[code] = rows
                    success += 1
                elif code in existing:
                    cache[code] = existing[code]
                    failed.append(f"{code}(empty, use old)")
                else:
                    failed.append(f"{code}(empty)")
            except Exception as exc:
                if code in existing:
                    cache[code] = existing[code]
                    failed.append(f"{code}(use old)")
                else:
                    failed.append(f"{code}({exc})")

    with open(KLINE_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

    print(f"kline cache updated: {success}/{len(target_codes)}")
    if failed:
        print(f"kline refresh failed: {failed[:10]} ... total {len(failed)}")


if __name__ == "__main__":
    main()


