import csv
import json
import os
import re
import sys
from datetime import datetime, timedelta


sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FIXED_LIST_PATH = os.path.join(BASE_DIR, "chip_fixed_list.json")
WATCH_POOL_PATH = os.path.join(BASE_DIR, "chip_watch_pool.json")
DAILY_SELECTIONS_PATH = os.path.join(BASE_DIR, "chip_daily_selections.json")
HISTORY_PATH = os.path.join(BASE_DIR, "chip_history.csv")
KLINE_CACHE_PATH = os.path.join(BASE_DIR, "kline_cache.json")
INDEX_PATH = os.path.join(BASE_DIR, "index.html")
PANEL_PATH = os.path.join(BASE_DIR, "panel.html")
NEWS_PATH = os.path.join(BASE_DIR, "news.html")
ALERTS_PATH = os.path.join(BASE_DIR, "alerts_latest.json")
INTRADAY_SNAPSHOTS_PATH = os.path.join(BASE_DIR, "intraday_snapshots.json")
MARKET_NEWS_PATH = os.path.join(BASE_DIR, "market_news.json")
BOARD_HOTSPOTS_PATH = os.path.join(BASE_DIR, "board_hotspots.json")
STOCK_INDUSTRY_MAP_PATH = os.path.join(BASE_DIR, "stock_industry_map.json")
INDUSTRY_HOTSPOTS_PATH = os.path.join(BASE_DIR, "industry_hotspots.json")
PANEL_CORE_DATA_PATH = os.path.join(BASE_DIR, "panel_core_data.json")
PANEL_SNAPSHOTS_DATA_PATH = os.path.join(BASE_DIR, "panel_snapshots_data.json")
PANEL_DETAIL_KLINES_PATH = os.path.join(BASE_DIR, "panel_detail_klines.json")


def format_release_version(dt):
    return f"{dt.year}.{dt.month}.{dt.day}"


def to_float(value, default=0.0):
    if value in (None, ""):
        return default
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return default


def clean_text(value):
    text = "" if value is None else str(value).strip()
    if text.lower() in {"nan", "none", "null"}:
        return ""
    return text


def looks_mojibake(text):
    text = clean_text(text)
    if not text:
        return True
    bad_tokens = ("锟", "鈪", "涓", "鐢", "鍏", "闆", "绔", "鍖", "鏈", "琛")
    return any(token in text for token in bad_tokens)


def normalize_label(text):
    text = clean_text(text)
    if not text:
        return ""
    text = text.replace("Ⅲ", "").replace("Ⅱ", "").replace("Ⅰ", "").replace("I", "")
    text = text.replace("（", "(").replace("）", ")")
    text = re.sub(r"[\s\-\(\)（）/·&、,，\.]", "", text)
    return text.lower()


def resolve_industry_hot_entry(industry_entry, industry_hotspots):
    by_name = (industry_hotspots or {}).get("by_name", {})
    if not by_name:
        return {}

    alias_map = {
        "光电子器件": ["光学光电子", "消费电子", "元件"],
        "汽车电子电气系统": ["汽车零部件", "汽车服务及其他"],
        "电子设备与仪器": ["通用设备", "仪器仪表"],
        "其他专用设备": ["专用设备", "通用设备"],
        "机床": ["通用设备"],
        "IT服务Ⅲ": ["IT服务", "软件开发"],
        "线缆部件及其他": ["电网设备", "塑料制品"],
    }

    candidates = []
    for key in ("industry_name", "industry_mid", "industry_large"):
        value = clean_text((industry_entry or {}).get(key))
        if value:
            candidates.append(value)
            candidates.extend(alias_map.get(value, []))

    for name in candidates:
        if name in by_name:
            return by_name[name]

    normalized_map = {normalize_label(name): entry for name, entry in by_name.items() if clean_text(name)}
    for name in candidates:
        normalized = normalize_label(name)
        if normalized and normalized in normalized_map:
            return normalized_map[normalized]

    for name in candidates:
        normalized = normalize_label(name)
        if not normalized:
            continue
        for hot_name, entry in by_name.items():
            hot_normalized = normalize_label(hot_name)
            if not hot_normalized:
                continue
            if normalized in hot_normalized or hot_normalized in normalized:
                return entry
    return {}


def avg(values):
    clean = [v for v in values if v not in (None, 0)]
    return sum(clean) / len(clean) if clean else None


def pct_change(current, base):
    if current in (None, 0) or base in (None, 0):
        return None
    return (current / base - 1) * 100


def days_between(date1, date2):
    try:
        d1 = datetime.strptime(date1, "%Y-%m-%d")
        d2 = datetime.strptime(date2, "%Y-%m-%d")
        return abs((d1 - d2).days)
    except Exception:
        return None


def load_market_news():
    if os.path.isfile(MARKET_NEWS_PATH):
        with open(MARKET_NEWS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"updated_at": "", "cls": [], "em": []}


def save_market_news(payload):
    with open(MARKET_NEWS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def load_board_hotspots():
    if os.path.isfile(BOARD_HOTSPOTS_PATH):
        with open(BOARD_HOTSPOTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"updated_at": "", "by_code": {}, "top_boards": []}


def fetch_board_hotspots():
    """Market-data provider integration is omitted in the sanitized share repo."""
    return load_board_hotspots()

def load_stock_industry_map():
    if os.path.isfile(STOCK_INDUSTRY_MAP_PATH):
        with open(STOCK_INDUSTRY_MAP_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"updated_at": "", "by_code": {}}


def save_stock_industry_map(payload):
    with open(STOCK_INDUSTRY_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def fetch_stock_industry_map(codes):
    """Industry provider integration is omitted in the sanitized share repo."""
    payload = load_stock_industry_map()
    by_code = payload.get("by_code", {})
    for code in codes:
        by_code.setdefault(str(code).zfill(6), {"industry_name": "", "industry_large": "", "industry_mid": "", "industry_standard": "", "changed_at": ""})
    return {"updated_at": payload.get("updated_at", ""), "by_code": by_code}

def load_industry_hotspots():
    if os.path.isfile(INDUSTRY_HOTSPOTS_PATH):
        with open(INDUSTRY_HOTSPOTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"updated_at": "", "by_name": {}, "top_industries": []}


def fetch_industry_hotspots():
    """Industry hotspot provider integration is omitted in the sanitized share repo."""
    return load_industry_hotspots()

def fetch_market_news():
    """News provider integration is omitted in the sanitized share repo."""
    return load_market_news()

def to_signal_result(
    score=0,
    tags=None,
    summary="暂无明确信号",
    detail="K线未出现有效突破或量价配合",
    startup=False,
    grade="-",
    phase_label="观察",
    phase_rank=0,
    metrics=None,
):
    return {
        "score": score,
        "tags": tags or [],
        "summary": summary,
        "detail": detail,
        "startup": startup,
        "grade": grade,
        "phase_label": phase_label,
        "phase_rank": phase_rank,
        "metrics": metrics or {},
    }


with open(FIXED_LIST_PATH, "r", encoding="utf-8") as f:
    fixed_list = json.load(f)

watch_pool = []
if os.path.isfile(WATCH_POOL_PATH):
    with open(WATCH_POOL_PATH, "r", encoding="utf-8") as f:
        watch_pool = json.load(f)
if not watch_pool:
    watch_pool = [{"code": item["code"], "name": item["name"], "first_selected_date": "", "source": "base"} for item in fixed_list]

daily_selections = {}
if os.path.isfile(DAILY_SELECTIONS_PATH):
    with open(DAILY_SELECTIONS_PATH, "r", encoding="utf-8") as f:
        daily_selections = json.load(f)

history = {}
with open(HISTORY_PATH, "r", encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        date = row.get("日期", "")
        code = row.get("代码", "")
        if not date or not code:
            continue
        history.setdefault(code, {})[date] = {
            "price": to_float(row.get("最新价", "")),
            "chg": to_float(row.get("涨跌幅", "")),
            "profit": to_float(row.get("获利盘", ""), default=None),
            "turnover": to_float(row.get("换手率", ""), default=None),
            "high": to_float(row.get("最高价", ""), default=None),
            "low": to_float(row.get("最低价", ""), default=None),
            "volume": to_float(row.get("成交量", ""), default=None),
            "amount": to_float(row.get("成交额", ""), default=None),
            "liangbi": to_float(row.get("量比", ""), default=None),
            "chip": to_float(row.get("筹码集中度", ""), default=None),
        }

kline_cache = {}
if os.path.isfile(KLINE_CACHE_PATH):
    with open(KLINE_CACHE_PATH, "r", encoding="utf-8") as f:
        kline_cache = json.load(f)

intraday_snapshots = {}
if os.path.isfile(INTRADAY_SNAPSHOTS_PATH):
    with open(INTRADAY_SNAPSHOTS_PATH, "r", encoding="utf-8") as f:
        intraday_snapshots = json.load(f)

market_news = fetch_market_news()
board_hotspots = fetch_board_hotspots()

all_dates = sorted({date for stock_history in history.values() for date in stock_history.keys()})
latest_date = all_dates[-1] if all_dates else ""
selection_date = all_dates[0] if all_dates else ""
watch_pool_map = {item["code"]: item for item in watch_pool}
stock_industry_map = fetch_stock_industry_map(list(watch_pool_map.keys()))
industry_hotspots = fetch_industry_hotspots()


def calc_core_signal(klines):
    if len(klines) < 10:
        return {
            "score": 0,
            "tags": [],
            "details": [],
            "startup": False,
            "grade": "-",
            "metrics": {},
        }

    latest = klines[-1]
    prev = klines[:-1]
    lookback = prev[-20:] if len(prev) >= 20 else prev
    tags = []
    details = []
    score = 0
    startup = False
    grade = "-"
    metrics = {}

    if len(lookback) >= 8:
        highs = [row["high"] for row in lookback]
        lows = [row["low"] for row in lookback]
        closes = [row["close"] for row in lookback]
        volumes = [row["volume"] for row in lookback[-5:]]
        turnovers = [row["turnover"] for row in lookback[-5:]]

        pressure = max(highs)
        support = min(lows)
        mid = (pressure + support) / 2 if pressure and support else 0
        box_range_pct = ((pressure - support) / mid * 100) if mid else 999
        volume_avg_5 = avg(volumes)
        turnover_avg_5 = avg(turnovers)
        volume_ratio = (latest["volume"] / volume_avg_5) if volume_avg_5 else None
        prior_gain = pct_change(closes[-1], closes[0]) if len(closes) >= 2 else None
        body_pct = ((latest["close"] - latest["open"]) / latest["open"] * 100) if latest["open"] else 0
        close_near_high = ((latest["high"] - latest["close"]) / latest["close"] * 100) if latest["close"] else 99

        if latest["close"] > pressure and latest["chg"] >= 2:
            tags.append("突破压力")
            details.append(f"收盘 {latest['close']:.2f} > 平台高点 {pressure:.2f}")
            score += 2

        if volume_ratio and volume_ratio >= 1.8 and latest["chg"] >= 3:
            tags.append("放量上涨")
            details.append(f"成交量放大 {volume_ratio:.1f} 倍")
            score += 2

        if turnover_avg_5 and latest["turnover"] >= turnover_avg_5 * 1.5:
            tags.append("换手放大")
            details.append(f"换手率 {latest['turnover']:.2f}%")
            score += 1

        if (
            box_range_pct <= 12
            and volume_ratio
            and volume_ratio >= 1.8
            and latest["close"] > pressure
            and latest["chg"] >= 4
            and body_pct >= 2
            and close_near_high <= 1.5
            and (prior_gain is None or prior_gain <= 12)
        ):
            tags.insert(0, "启动信号")
            details.insert(0, f"横盘区间 {box_range_pct:.1f}% 后放量突破")
            score += 4
            startup = True
            grade = "S" if (box_range_pct <= 8 and volume_ratio >= 2.5 and close_near_high <= 1.0 and latest["chg"] >= 5) else "A"

        metrics = {
            "pressure": round(pressure, 2) if pressure else None,
            "support": round(support, 2) if support else None,
            "box_range_pct": round(box_range_pct, 2) if box_range_pct not in (None, 999) else None,
            "volume_ratio": round(volume_ratio, 2) if volume_ratio else None,
            "turnover_avg_5": round(turnover_avg_5, 2) if turnover_avg_5 else None,
            "body_pct": round(body_pct, 2),
            "close_near_high": round(close_near_high, 2),
            "prior_gain": round(prior_gain, 2) if prior_gain is not None else None,
        }

    return {
        "score": score,
        "tags": tags,
        "details": details,
        "startup": startup,
        "grade": grade,
        "metrics": metrics,
    }


def build_priority_profile(signal, daily, since_gain):
    metrics = signal.get("metrics", {}) or {}
    chip = daily.get("chip")
    profit = daily.get("profit")
    turnover = daily.get("turnover")
    chg = daily.get("chg") or 0
    box_range_pct = metrics.get("box_range_pct")
    volume_ratio = metrics.get("volume_ratio")
    close_near_high = metrics.get("close_near_high")
    prior_gain = metrics.get("prior_gain")
    phase_label = signal.get("phase_label", "观察")
    grade = signal.get("grade", "-")

    score = 0
    reasons = []
    risks = []

    if grade == "S":
        score += 34
        reasons.append("S级启动")
    elif grade == "A":
        score += 28
        reasons.append("A级启动")
    elif grade == "B":
        score += 18
        reasons.append("B级异动")
    else:
        score += min(signal.get("score", 0) * 3, 15)

    if phase_label == "首次启动":
        score += 10
        reasons.append("首次启动")
    elif phase_label == "二次启动":
        score += 8
        reasons.append("二次启动")
    elif phase_label == "加速段":
        score += 5
        reasons.append("加速段")

    if chip is not None:
        if chip <= 6:
            score += 10
            reasons.append("筹码极集中")
        elif chip <= 8:
            score += 8
            reasons.append("筹码集中")
        elif chip <= 10:
            score += 6
    if profit is not None:
        if profit >= 95:
            score += 10
            reasons.append("获利盘很高")
        elif profit >= 90:
            score += 8
        elif profit >= 80:
            score += 6

    if box_range_pct is not None:
        if box_range_pct <= 6:
            score += 10
            reasons.append("平台很紧")
        elif box_range_pct <= 9:
            score += 8
            reasons.append("平台收敛")
        elif box_range_pct <= 12:
            score += 5
    if volume_ratio is not None:
        if volume_ratio >= 2.8:
            score += 10
            reasons.append("量能爆发")
        elif volume_ratio >= 2.0:
            score += 8
            reasons.append("量能放大")
        elif volume_ratio >= 1.5:
            score += 5
    if close_near_high is not None:
        if close_near_high <= 0.8:
            score += 6
            reasons.append("收盘接近最高")
        elif close_near_high <= 1.5:
            score += 4

    if prior_gain is not None:
        if -3 <= prior_gain <= 12:
            score += 6
            reasons.append("启动前不过热")
        elif prior_gain >= 20:
            score -= 8
            risks.append("前期涨幅偏大")

    if since_gain is not None:
        if since_gain <= 12:
            score += 6
        elif since_gain <= 20:
            score += 3
        elif since_gain >= 35:
            score -= 8
            risks.append("自选后涨幅过大")

    if turnover is not None:
        if 3 <= turnover <= 12:
            score += 4
        elif turnover >= 18:
            score -= 3
            risks.append("换手过热")

    if 3 <= chg <= 7:
        score += 6
        reasons.append("涨幅适中")
    elif chg >= 9.5:
        score -= 2
        risks.append("单日涨幅过猛")

    score = max(0, min(100, int(round(score))))

    if score >= 78:
        label = "优先"
    elif score >= 62:
        label = "重点"
    elif score >= 45:
        label = "观察"
    else:
        label = "跟踪"

    is_focus = score >= 62 and signal.get("score", 0) >= 4
    return {
        "score": score,
        "label": label,
        "is_focus": is_focus,
        "reasons": reasons[:4],
        "risks": risks[:3],
        "summary": " / ".join(reasons[:3]) if reasons else "基础跟踪",
    }


def build_dragon_profile(item, pre_item=None, open_item=None, follow_item=None, confirm_item=None, board_entry=None):
    score = (item.get("priority_score") or 0) * 0.55
    reasons = []
    risks = []

    if item.get("signal_grade") == "S":
        score += 10
        reasons.append("S级前排")
    elif item.get("signal_grade") == "A":
        score += 7
        reasons.append("A级前排")

    auction_score = (open_item or pre_item or {}).get("auction_score") or 0
    if auction_score >= 5:
        score += 6
        reasons.append("竞价很强")
    elif auction_score >= 3:
        score += 3
        reasons.append("竞价偏强")

    open_chg_0931 = (open_item or {}).get("open_chg_0931")
    if open_chg_0931 is not None:
        if open_chg_0931 >= 4:
            score += 6
            reasons.append("09:31强势")
        elif open_chg_0931 >= 2:
            score += 3

    open_chg_0935 = (follow_item or open_item or {}).get("open_chg_0935")
    open_vs_auction_0935 = (follow_item or open_item or {}).get("open_vs_auction_0935_pct")
    open_vs_0931 = (follow_item or open_item or {}).get("open_vs_0931_pct")
    if open_chg_0935 is not None:
        if open_chg_0935 >= 5:
            score += 8
            reasons.append("09:35持续走强")
        elif open_chg_0935 >= 2:
            score += 4
        if open_vs_0931 is not None and open_vs_0931 >= 0.8:
            score += 8
            reasons.append("开盘后继续抬升")
        elif open_vs_0931 is not None and open_vs_0931 >= 0.2:
            score += 4
        if open_vs_auction_0935 is not None and open_vs_auction_0935 >= 1.2:
            score += 6
            reasons.append("竞价后承接强")
        elif open_vs_auction_0935 is not None and open_vs_auction_0935 >= 0.5:
            score += 3

    open_chg_1000 = (confirm_item or {}).get("open_chg_1000")
    open_vs_0935 = (confirm_item or {}).get("open_vs_0935_pct")
    if open_chg_1000 is not None:
        if open_chg_1000 >= 5:
            score += 7
            reasons.append("10:00承接确认")
        elif open_chg_1000 >= 3:
            score += 4
        if open_vs_0935 is not None and open_vs_0935 >= 0.8:
            score += 6
            reasons.append("强势继续扩散")
        elif open_vs_0935 is not None and open_vs_0935 >= 0:
            score += 3
        elif open_vs_0935 is not None and open_vs_0935 <= -2:
            score -= 8
            risks.append("10点承接转弱")
        elif open_vs_0935 is not None and open_vs_0935 <= -1:
            score -= 4
            risks.append("10点有回落")

    turnover = item.get("turnover")
    if turnover is not None:
        if 3 <= turnover <= 12:
            score += 4
        elif turnover >= 18:
            score -= 3
            risks.append("换手过热")

    board_score = (board_entry or {}).get("score", 0)
    if board_score >= 10:
        score += 10
        reasons.append("热点板块前排")
    elif board_score >= 5:
        score += 5
        reasons.append("板块有热度")

    industry_score = item.get("industry_hot_score") or 0
    if industry_score >= 12:
        score += 10
        reasons.append("主线行业强")
    elif industry_score >= 7:
        score += 6
        reasons.append("行业偏强")
    elif industry_score >= 4:
        score += 3

    if (item.get("chg") or 0) >= 9.5:
        score -= 3
        risks.append("单日过快")

    high = item.get("high")
    price = item.get("price")
    intraday_fade_pct = None
    if high not in (None, 0) and price not in (None, 0) and high >= price:
        intraday_fade_pct = (high / price - 1) * 100
        if intraday_fade_pct >= 4:
            score -= 10
            risks.append("冲高回落偏大")
        elif intraday_fade_pct >= 2:
            score -= 5
            risks.append("有回落")

    score = max(0, min(100, int(round(score))))
    if score >= 78:
        label = "龙头优先"
    elif score >= 62:
        label = "龙头观察"
    else:
        label = "跟踪"

    is_failed = "冲高回落偏大" in risks or "换手过热" in risks or "10点承接转弱" in risks
    return {
        "score": score,
        "label": label,
        "is_candidate": score >= 62,
        "summary": " / ".join(reasons[:3]) if reasons else "常规跟踪",
        "reasons": reasons[:4],
        "risks": risks[:3],
        "board_names": (board_entry or {}).get("boards", [])[:3],
        "intraday_fade_pct": round(intraday_fade_pct, 2) if intraday_fade_pct is not None else None,
        "is_failed": is_failed,
    }


def build_bull_profile(item, board_entry=None):
    score = 0
    reasons = []
    risks = []

    priority_score = item.get("priority_score") or 0
    leader_score = item.get("leader_score") or 0
    signal_score = item.get("signal_score") or 0
    auction_score = item.get("auction_score") or 0
    industry_score = item.get("industry_hot_score") or 0
    board_score = (board_entry or {}).get("score", 0)
    chg = item.get("chg") or 0
    turnover = item.get("turnover")
    risk_score = item.get("risk_score") or 0
    force_code = item.get("main_force_action_code")

    score += priority_score * 0.38
    score += leader_score * 0.42
    score += signal_score * 2.4
    score += auction_score * 2.2
    score += industry_score * 1.3
    score += board_score * 1.8

    if item.get("signal_grade") == "S":
        score += 10
        reasons.append("S级启动")
    elif item.get("signal_grade") == "A":
        score += 6
        reasons.append("A级启动")

    if item.get("is_mainline_industry"):
        score += 10
        reasons.append("主线方向")
    if item.get("is_mainline_leader"):
        score += 14
        reasons.append("主线前排")
    if item.get("is_dragon_candidate"):
        score += 12
        reasons.append("龙头候选")
    if item.get("is_confirmed_1000"):
        score += 8
        reasons.append("10点前承接确认")
    if item.get("is_recent_startup"):
        score += 5
        reasons.append("近期新启动")

    open_chg_0931 = item.get("open_chg_0931")
    open_chg_0935 = item.get("open_chg_0935")
    open_chg_1000 = item.get("open_chg_1000")
    open_vs_0931_pct = item.get("open_vs_0931_pct")
    open_vs_0935_pct = item.get("open_vs_0935_pct")
    intraday_fade_pct = item.get("intraday_fade_pct")

    if open_chg_0931 is not None and open_chg_0931 >= 3:
        score += 6
        reasons.append("开盘确认偏强")
    if open_chg_0935 is not None and open_chg_0935 >= 4:
        score += 8
        reasons.append("09:35继续走强")
    if open_chg_1000 is not None and open_chg_1000 >= 4:
        score += 8
        reasons.append("10点前仍在前排")
    if open_vs_0931_pct is not None and open_vs_0931_pct >= 0.5:
        score += 6
        reasons.append("开盘后还有抬升")
    if open_vs_0935_pct is not None and open_vs_0935_pct >= -0.5:
        score += 4
    elif open_vs_0935_pct is not None and open_vs_0935_pct <= -1.5:
        score -= 10
        risks.append("10点前转弱")

    if 2 <= chg <= 8:
        score += 6
        reasons.append("涨幅舒服")
    elif chg >= 9.5:
        score -= 6
        risks.append("单日过快")

    if turnover is not None:
        if 3 <= turnover <= 12:
            score += 5
        elif turnover >= 18:
            score -= 8
            risks.append("换手过热")

    if intraday_fade_pct is not None and intraday_fade_pct >= 3:
        score -= 12
        risks.append("冲高回落")
    if force_code == "absorb":
        score += 6
        reasons.append("更像吸筹承接")
    elif force_code == "distribute":
        score -= 12
        risks.append("更像出货")

    if risk_score >= 75:
        score -= 18
        risks.append("高风险")
    elif risk_score >= 55:
        score -= 8
        risks.append("风险偏高")
    elif risk_score <= 30:
        score += 5

    score = max(0, min(100, int(round(score))))
    if score >= 80:
        label = "牛股优先"
    elif score >= 68:
        label = "牛股观察"
    else:
        label = "跟踪"

    return {
        "score": score,
        "label": label,
        "is_candidate": score >= 68,
        "summary": " / ".join(reasons[:3]) if reasons else "先跟踪承接",
        "reasons": reasons[:4],
        "risks": risks[:3],
    }


def build_staged_bull_flags(item):
    auction_score = item.get("auction_score") or 0
    signal_score = item.get("signal_score") or 0
    bull_score = item.get("bull_score") or 0
    leader_score = item.get("leader_score") or 0
    risk_score = item.get("risk_score") or 0
    open_chg_0931 = item.get("open_chg_0931")
    open_chg_1000 = item.get("open_chg_1000")
    open_vs_0931_pct = item.get("open_vs_0931_pct")
    open_vs_0935_pct = item.get("open_vs_0935_pct")

    bull_0915 = bool(
        bull_score >= 60
        and auction_score >= 2
        and signal_score >= 3
        and risk_score < 75
    )
    bull_0931 = bool(
        bull_score >= 68
        and (open_chg_0931 or 0) >= 2
        and ((open_vs_0931_pct is None) or open_vs_0931_pct >= -0.5)
        and leader_score >= 35
        and risk_score < 75
    )
    bull_1000 = bool(
        bull_score >= 74
        and (open_chg_1000 or 0) >= 3
        and ((open_vs_0935_pct is None) or open_vs_0935_pct >= -0.8)
        and leader_score >= 40
        and risk_score < 75
    )
    stage = ""
    if bull_1000:
        stage = "10:00确认"
    elif bull_0931:
        stage = "09:31开盘"
    elif bull_0915:
        stage = "09:15竞价"
    return {
        "bull_0915": bull_0915,
        "bull_0931": bull_0931,
        "bull_1000": bull_1000,
        "bull_stage": stage,
    }


def build_main_force_profile(item):
    metrics = item.get("signal_metrics", {}) or {}
    signal_tags = item.get("signal_tags", []) or []
    priority_risks = item.get("priority_risks", []) or []
    leader_risks = item.get("leader_risks", []) or []

    chg = item.get("chg") or 0
    since_gain = item.get("since_gain")
    turnover = item.get("turnover")
    chip = item.get("chip")
    profit = item.get("profit")
    priority_score = item.get("priority_score") or 0
    leader_score = item.get("leader_score") or 0
    industry_hot_score = item.get("industry_hot_score") or 0
    intraday_fade_pct = item.get("intraday_fade_pct")
    open_vs_0931_pct = item.get("open_vs_0931_pct")
    open_vs_0935_pct = item.get("open_vs_0935_pct")

    box_range_pct = metrics.get("box_range_pct")
    volume_ratio = metrics.get("volume_ratio")
    close_near_high = metrics.get("close_near_high")
    prior_gain = metrics.get("prior_gain")

    action_scores = {"absorb": 0, "pressure": 0, "distribute": 0}
    action_signals = {"absorb": [], "pressure": [], "distribute": []}
    risk_notes = []
    risk_score = 18

    if chip is not None and chip <= 8:
        action_scores["absorb"] += 16
        action_signals["absorb"].append("筹码仍集中")
        risk_score -= 6
    elif chip is not None and chip <= 10:
        action_scores["absorb"] += 8

    if box_range_pct is not None and box_range_pct <= 10:
        action_scores["absorb"] += 14
        action_signals["absorb"].append("平台收敛")
        risk_score -= 4
    elif box_range_pct is not None and box_range_pct >= 18:
        risk_score += 5
        risk_notes.append("箱体偏宽")

    if volume_ratio is not None and 0.9 <= volume_ratio <= 2.4:
        action_scores["absorb"] += 10
        action_signals["absorb"].append("量能温和放大")
    elif volume_ratio is not None and volume_ratio >= 2.8:
        action_scores["distribute"] += 8
        action_signals["distribute"].append("放量过猛")
        risk_score += 8
        risk_notes.append("量能过热")

    if -2 <= chg <= 4:
        action_scores["absorb"] += 9
        action_signals["absorb"].append("涨幅克制")
    elif chg <= -2:
        action_scores["pressure"] += 14
        action_signals["pressure"].append("日内承压")
        risk_score += 8
        risk_notes.append("当日回撤")
    elif chg >= 8:
        action_scores["distribute"] += 10
        action_signals["distribute"].append("拉高明显")
        risk_score += 10
        risk_notes.append("涨幅过快")

    if close_near_high is not None and close_near_high <= 1.2:
        action_scores["absorb"] += 8
        action_signals["absorb"].append("收盘靠近高点")
    elif close_near_high is not None and close_near_high >= 3:
        action_scores["pressure"] += 8
        action_scores["distribute"] += 8
        action_signals["pressure"].append("尾盘承接偏弱")
        action_signals["distribute"].append("冲高回落")
        risk_score += 10
        risk_notes.append("冲高回落")

    if profit is not None and 80 <= profit <= 94:
        action_scores["absorb"] += 7
        action_signals["absorb"].append("获利盘适中")
    elif profit is not None and profit >= 95:
        action_scores["distribute"] += 16
        action_signals["distribute"].append("获利盘过高")
        risk_score += 10
        risk_notes.append("获利盘偏高")

    if turnover is not None and 2 <= turnover <= 8:
        action_scores["absorb"] += 8
        action_signals["absorb"].append("换手适中")
    elif turnover is not None and turnover >= 12:
        action_scores["distribute"] += 10
        action_signals["distribute"].append("换手偏热")
        risk_score += 8
        risk_notes.append("换手偏热")

    if open_vs_0931_pct is not None and open_vs_0931_pct <= -0.8:
        action_scores["pressure"] += 10
        action_signals["pressure"].append("开盘后走弱")
        risk_score += 8
        risk_notes.append("开盘承接弱")
    if open_vs_0935_pct is not None and open_vs_0935_pct <= -1:
        action_scores["pressure"] += 12
        action_signals["pressure"].append("10点前回落")
        risk_score += 10
        risk_notes.append("10点前回落")

    if intraday_fade_pct is not None and intraday_fade_pct >= 4:
        action_scores["distribute"] += 18
        action_scores["pressure"] += 8
        action_signals["distribute"].append("高位回落偏大")
        risk_score += 16
        risk_notes.append("高位回落大")
    elif intraday_fade_pct is not None and intraday_fade_pct >= 2:
        action_scores["pressure"] += 8
        action_signals["pressure"].append("有明显回落")
        risk_score += 8
        risk_notes.append("盘中回落")

    if prior_gain is not None and prior_gain >= 20:
        risk_score += 8
        risk_notes.append("前期涨幅大")
    if since_gain is not None and since_gain >= 35:
        risk_score += 8
        risk_notes.append("自选后涨幅大")

    if "突破压力" in signal_tags:
        action_scores["absorb"] += 6
    if item.get("is_startup"):
        action_scores["absorb"] += 5
    if priority_score >= 62 or leader_score >= 62:
        action_scores["absorb"] += 4
    if industry_hot_score >= 10:
        action_scores["absorb"] += 4

    for risk in priority_risks + leader_risks:
        if risk and risk not in risk_notes:
            risk_notes.append(risk)
    if "换手过热" in priority_risks or "换手过热" in leader_risks:
        risk_score += 8
    if "单日涨幅过猛" in priority_risks or "单日过快" in leader_risks:
        risk_score += 10
    if item.get("is_failed_leader"):
        risk_score += 12

    top_code = max(action_scores, key=action_scores.get)
    top_score = int(round(action_scores[top_code]))
    action_meta = {
        "absorb": ("主力吸筹", "吸筹"),
        "pressure": ("主力打压", "打压"),
        "distribute": ("主力出货", "出货"),
    }
    if top_score < 24:
        action_code = "neutral"
        action_label = "中性整理"
        action_short = "中性"
        summary = "量价暂未出现明显单边行为"
        action_signal_list = []
    else:
        action_code = top_code
        action_label, action_short = action_meta[top_code]
        action_signal_list = action_signals[top_code][:3]
        summary = " / ".join(action_signal_list) if action_signal_list else "量价结构延续"

    risk_score = max(0, min(100, int(round(risk_score))))
    if risk_score >= 75:
        risk_level = "高风险"
    elif risk_score >= 55:
        risk_level = "偏高风险"
    elif risk_score >= 35:
        risk_level = "观察风险"
    else:
        risk_level = "低风险"

    risk_notes = risk_notes[:4]
    return {
        "action_code": action_code,
        "action_label": action_label,
        "action_short": action_short,
        "action_score": top_score,
        "action_summary": summary,
        "action_signals": action_signal_list,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "risk_summary": " / ".join(risk_notes[:3]) if risk_notes else "风险可控",
        "risk_notes": risk_notes,
        "is_high_risk": risk_score >= 75,
    }


def build_signal_from_klines(code, klines, signal_date, include_chip_tags=True):
    if len(klines) < 10:
        return to_signal_result(summary="暂无K线样本", detail="K线历史不足，无法识别启动信号")

    core = calc_core_signal(klines)
    latest = klines[-1]
    prev = klines[:-1]
    tags = list(core["tags"])
    details = list(core["details"])
    score = core["score"]
    startup = core["startup"]
    grade = core["grade"]
    metrics = dict(core["metrics"])

    recent_startup_idxs = []
    for idx in range(9, len(prev)):
        prev_core = calc_core_signal(klines[: idx + 1])
        if prev_core["startup"]:
            recent_startup_idxs.append(idx)

    phase_label = "观察"
    phase_rank = 0
    if startup:
        if not recent_startup_idxs or recent_startup_idxs[-1] < len(klines) - 26:
            phase_label = "首次启动"
            phase_rank = 3
        else:
            gap = len(klines) - 1 - recent_startup_idxs[-1]
            last_startup_bar = klines[recent_startup_idxs[-1]]
            if 6 <= gap <= 25 and latest["close"] > last_startup_bar["high"] * 0.995:
                phase_label = "二次启动"
                phase_rank = 4
                tags.insert(1, "二次回踩再起")
                details.append(f"距上次启动 {gap} 天，再次站上前高 {last_startup_bar['high']:.2f}")
            else:
                phase_label = "首次启动"
                phase_rank = 3
    else:
        if recent_startup_idxs:
            gap = len(klines) - 1 - recent_startup_idxs[-1]
            recent_high_5 = max(row["high"] for row in prev[-5:]) if len(prev) >= 5 else max(row["high"] for row in prev)
            volume_ratio = metrics.get("volume_ratio")
            if (
                gap <= 5
                and latest["chg"] >= 3
                and latest["close"] > recent_high_5
                and volume_ratio
                and volume_ratio >= 1.2
            ):
                phase_label = "加速段"
                phase_rank = 2
                tags.insert(0, "加速段")
                details.insert(0, f"启动后 {gap} 天继续放量抬升")
                score += 2
                if grade == "-":
                    grade = "B"

    if include_chip_tags:
        latest_daily = history.get(code, {}).get(signal_date, {})
        if latest_daily.get("chip") is not None and latest_daily["chip"] <= 10:
            tags.append("筹码集中")
        if latest_daily.get("profit") is not None and latest_daily["profit"] >= 80:
            tags.append("获利盘高")

    if not tags:
        return to_signal_result()

    if grade == "-" and score >= 4:
        grade = "B"

    metrics["last_startup_date"] = klines[recent_startup_idxs[-1]]["date"] if recent_startup_idxs else None
    metrics["last_startup_gap"] = (len(klines) - 1 - recent_startup_idxs[-1]) if recent_startup_idxs else None

    return to_signal_result(
        score=score,
        tags=tags,
        summary=" / ".join(tags[:3]),
        detail="；".join(details) if details else "满足基础池条件",
        startup=startup,
        grade=grade,
        phase_label=phase_label,
        phase_rank=phase_rank,
        metrics=metrics,
    )


def klines_up_to_date(code, signal_date):
    return [row for row in kline_cache.get(code, []) if row.get("date", "") <= signal_date]


def build_signal(code, signal_date):
    return build_signal_from_klines(code, klines_up_to_date(code, signal_date), signal_date)


def is_recent_startup(code, signal_date, days=3):
    klines = klines_up_to_date(code, signal_date)
    if len(klines) < 12:
        return False

    recent_window = klines[-days:]
    recent_dates = {row.get("date") for row in recent_window}
    if signal_date not in recent_dates:
        latest_kline_date = recent_window[-1].get("date")
        if days_between(signal_date, latest_kline_date) is None or days_between(signal_date, latest_kline_date) > days:
            return False

    startup_offsets = []
    for idx in range(9, len(klines)):
        signal = build_signal_from_klines(code, klines[: idx + 1], klines[idx]["date"], include_chip_tags=False)
        if signal["startup"]:
            startup_offsets.append(idx)

    if not startup_offsets:
        return False

    latest_idx = startup_offsets[-1]
    if latest_idx < len(klines) - days:
        return False
    if len(startup_offsets) >= 2 and startup_offsets[-2] >= len(klines) - 8:
        return False
    return True


date_views = {}
mini_kline_data = {}
detail_kline_data = {}

pool_ordered = sorted(
    watch_pool,
    key=lambda item: (item.get("first_selected_date") or selection_date or "9999-99-99", item.get("code", "")),
)

for stock in pool_ordered:
    code = stock["code"]
    mini_kline_data[code] = kline_cache.get(code, [])[-30:]
    detail_kline_data[code] = kline_cache.get(code, [])[-60:]

for view_date in all_dates:
    view_all = []
    view_historical = []
    view_new = []
    view_alerts = []
    for stock in pool_ordered:
        code = stock["code"]
        first_selected_date = stock.get("first_selected_date") or selection_date or view_date
        if first_selected_date > view_date:
            continue

        code_history = history.get(code, {})
        daily = code_history.get(view_date)
        if not daily:
            continue

        start_data = code_history.get(first_selected_date, daily)
        start_price = start_data.get("price") if start_data else None
        signal = build_signal(code, view_date)
        since_gain = pct_change(daily.get("price"), start_price)
        priority = build_priority_profile(signal, daily, since_gain)
        industry_entry = stock_industry_map.get("by_code", {}).get(code, {}) if isinstance(stock_industry_map, dict) else {}
        industry_name = industry_entry.get("industry_name") or industry_entry.get("industry_large") or ""
        industry_hot_entry = resolve_industry_hot_entry(industry_entry, industry_hotspots) if isinstance(industry_hotspots, dict) else {}
        record = {
            "code": code,
            "name": stock.get("name", watch_pool_map.get(code, {}).get("name", "")),
            "price": daily.get("price", 0) or 0,
            "chg": daily.get("chg", 0) or 0,
            "start_date": first_selected_date,
            "start_price": start_price,
            "since_gain": since_gain,
            "profit": daily.get("profit"),
            "turnover": daily.get("turnover"),
            "high": daily.get("high"),
            "low": daily.get("low"),
            "volume": daily.get("volume"),
            "chip": daily.get("chip"),
            "industry_name": industry_name,
            "industry_large": industry_entry.get("industry_large", ""),
            "industry_standard": industry_entry.get("industry_standard", ""),
            "industry_hot_score": industry_hot_entry.get("score", 0),
            "industry_hot_chg": industry_hot_entry.get("chg"),
            "industry_lead_name": industry_hot_entry.get("lead_name", ""),
            "is_mainline_industry": (industry_hot_entry.get("score", 0) or 0) >= 7,
            "signal_score": signal["score"],
            "signal_summary": signal["summary"],
            "signal_detail": signal["detail"],
            "signal_tags": signal["tags"],
            "is_startup": signal["startup"],
            "signal_grade": signal["grade"],
            "signal_phase": signal["phase_label"],
            "signal_phase_rank": signal["phase_rank"],
            "signal_metrics": signal["metrics"],
            "priority_score": priority["score"],
            "priority_label": priority["label"],
            "priority_summary": priority["summary"],
            "priority_reasons": priority["reasons"],
            "priority_risks": priority["risks"],
            "is_focus_candidate": priority["is_focus"],
            "is_recent_startup": is_recent_startup(code, view_date),
            "selection_source": stock.get("source", "base"),
            "pool_group": "today_new" if first_selected_date == view_date else "historical",
            "first_selected_date": first_selected_date,
            "last_selected_date": stock.get("last_selected_date", ""),
            "selected_today": any(item["code"] == code for item in daily_selections.get(view_date, [])),
        }
        force_profile = build_main_force_profile(record)
        record["main_force_action_code"] = force_profile["action_code"]
        record["main_force_action_label"] = force_profile["action_label"]
        record["main_force_action_short"] = force_profile["action_short"]
        record["main_force_action_score"] = force_profile["action_score"]
        record["main_force_summary"] = force_profile["action_summary"]
        record["main_force_signals"] = force_profile["action_signals"]
        record["risk_score"] = force_profile["risk_score"]
        record["risk_level"] = force_profile["risk_level"]
        record["risk_summary"] = force_profile["risk_summary"]
        record["risk_notes"] = force_profile["risk_notes"]
        record["is_high_risk"] = force_profile["is_high_risk"]
        view_all.append(record)
        if record["pool_group"] == "today_new":
            view_new.append(record)
        else:
            view_historical.append(record)
        if signal["score"] > 0:
            view_alerts.append(record)

    view_all.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    view_historical.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    view_new.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    view_alerts.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    date_views[view_date] = {
        "all": view_all,
        "historical": view_historical,
        "today_new": view_new,
        "alerts": view_alerts[:20],
    }

stocks_enriched = date_views.get(latest_date, {}).get("all", [])
alerts = date_views.get(latest_date, {}).get("alerts", [])
startup_alerts = [item for item in stocks_enriched if item["is_startup"]]
startup_sa_alerts = [item for item in startup_alerts if item["signal_grade"] in ("S", "A")]
recent_startups = [item for item in stocks_enriched if item["is_recent_startup"]]

valid_live_stocks = [
    stock for stock in stocks_enriched
    if stock.get("price") not in (None, 0) and stock.get("chg") is not None
]
avg_chg = (sum(stock["chg"] for stock in valid_live_stocks) / len(valid_live_stocks)) if valid_live_stocks else None
since_gains = [stock["since_gain"] for stock in stocks_enriched if stock["since_gain"] is not None]
avg_since_gain = (sum(since_gains) / len(since_gains)) if since_gains else None
up = sum(1 for stock in valid_live_stocks if stock["chg"] > 0)
down = sum(1 for stock in valid_live_stocks if stock["chg"] < 0)
flat = sum(1 for stock in valid_live_stocks if stock["chg"] == 0)
unpriced = len(stocks_enriched) - len(valid_live_stocks)
zt = sum(1 for stock in valid_live_stocks if stock["chg"] >= 10)
s_count = sum(1 for stock in stocks_enriched if stock["signal_grade"] == "S")
a_count = sum(1 for stock in stocks_enriched if stock["signal_grade"] == "A")
b_count = sum(1 for stock in stocks_enriched if stock["signal_grade"] == "B")
first_count = sum(1 for stock in stocks_enriched if stock["signal_phase"] == "首次启动")
second_count = sum(1 for stock in stocks_enriched if stock["signal_phase"] == "二次启动")
accelerate_count = sum(1 for stock in stocks_enriched if stock["signal_phase"] == "加速段")
focus_count = sum(1 for stock in stocks_enriched if stock.get("is_focus_candidate"))
mainline_count = sum(1 for stock in stocks_enriched if stock.get("is_mainline_industry"))
board_preview = (board_hotspots.get("top_boards", [])[:6] if isinstance(board_hotspots, dict) else [])
industry_preview = (industry_hotspots.get("top_industries", [])[:6] if isinstance(industry_hotspots, dict) else [])

trend_data = {}
for code, daily in history.items():
    trend_data[code] = {date: daily[date]["chg"] for date in all_dates if date in daily}

alerts.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
startup_alerts.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
startup_sa_alerts.sort(key=lambda item: (item["priority_score"], item["signal_phase_rank"], item["signal_grade"], item["signal_score"], item["chg"]), reverse=True)


def build_early_open_items(session_views):
    preopen = session_views.get("preopen_0925", {}).get("items", [])
    open_confirm = session_views.get("open_0931", {}).get("items", [])
    if not preopen or not open_confirm:
        return []

    pre_map = {item["code"]: item for item in preopen}
    open_map = {item["code"]: item for item in open_confirm}
    items = []
    for code, open_item in open_map.items():
        pre_item = pre_map.get(code)
        if not pre_item:
            continue
        pre_chg = pre_item.get("auction_chg")
        open_chg = open_item.get("open_chg_0931")
        if pre_chg is None:
            pre_chg = pre_item.get("chg") or 0
        if open_chg is None:
            open_chg = open_item.get("chg") or 0
        lift = open_chg - pre_chg
        signal_score = open_item.get("signal_score") or 0
        turnover = open_item.get("turnover") or 0
        selected_today = bool(open_item.get("selected_today"))
        auction_score = open_item.get("auction_score") or pre_item.get("auction_score") or 0

        # Early-open alerts should reflect actual strengthening from 09:25 to 09:31,
        # not simply stocks that were already strong in the preopen snapshot.
        if lift < 0.8 or open_chg < 1.5:
            continue

        score = 0
        if open_chg >= 4:
            score += 2
        elif open_chg >= 2:
            score += 1

        if lift >= 2:
            score += 3
        elif lift >= 0.8:
            score += 2

        if signal_score >= 7:
            score += 2
        elif signal_score >= 4:
            score += 1
        if auction_score >= 4:
            score += 2
        elif auction_score >= 2:
            score += 1

        if turnover >= 5:
            score += 1
        if selected_today:
            score += 1

        grade = "-"
        if score >= 6 and open_chg >= 3 and signal_score >= 7:
            grade = "S"
        elif score >= 5 and open_chg >= 2 and signal_score >= 4:
            grade = "A"
        elif score >= 4 and signal_score >= 3:
            grade = "B"

        if grade == "-":
            continue

        items.append(
            {
                "code": code,
                "name": open_item.get("name", ""),
                "price": open_item.get("price"),
                "chg": open_chg,
                "preopen_chg": pre_chg,
                "open_chg": open_chg,
                "chg_lift": lift,
                "turnover": turnover,
                "signal_score": signal_score,
                "auction_score": auction_score,
                "signal_grade": open_item.get("signal_grade", "-"),
                "signal_phase": open_item.get("signal_phase", "观察"),
                "startup_grade": grade,
                "selected_today": selected_today,
                "pool_group": open_item.get("pool_group", "historical"),
                "signal_summary": open_item.get("signal_summary", ""),
                "signal_detail": open_item.get("signal_detail", ""),
                "auction_amount": open_item.get("auction_amount") or pre_item.get("auction_amount"),
                "open_vs_auction_pct": open_item.get("open_vs_auction_pct"),
                "auction_tags": open_item.get("auction_tags", []),
            }
        )

    items.sort(
        key=lambda item: (item["startup_grade"], item["chg_lift"], item["chg"], item["signal_score"]),
        reverse=True,
    )
    return items


def build_open_1000_items(session_views):
    follow_0935 = session_views.get("open_0935", {}).get("items", [])
    confirm_1000 = session_views.get("open_1000", {}).get("items", [])
    if not follow_0935 or not confirm_1000:
        return []

    follow_map = {item["code"]: item for item in follow_0935}
    confirm_map = {item["code"]: item for item in confirm_1000}
    items = []
    for code, confirm_item in confirm_map.items():
        follow_item = follow_map.get(code)
        if not follow_item:
            continue

        chg_0935 = follow_item.get("open_chg_0935")
        chg_1000 = confirm_item.get("open_chg_1000")
        if chg_0935 is None:
            chg_0935 = follow_item.get("chg") or 0
        if chg_1000 is None:
            chg_1000 = confirm_item.get("chg") or 0

        hold_pct = confirm_item.get("open_vs_0935_pct")
        if hold_pct is None and confirm_item.get("price") and follow_item.get("open_price_0935"):
            hold_pct = pct_change(confirm_item.get("price"), follow_item.get("open_price_0935"))
        if hold_pct is None:
            hold_pct = 0

        signal_score = confirm_item.get("signal_score") or 0
        priority_score = confirm_item.get("priority_score") or 0
        leader_score = confirm_item.get("leader_score") or priority_score
        turnover = confirm_item.get("turnover") or 0
        auction_score = confirm_item.get("auction_score") or 0
        is_mainline = bool(confirm_item.get("is_mainline_industry"))
        is_dragon = bool(confirm_item.get("is_dragon_candidate"))

        # 10:00 should be used to confirm that the 09:35 strength is being held,
        # not to keep chasing names that immediately fade after the open.
        if chg_1000 < 2.5 or hold_pct < -1.8:
            continue

        score = 0
        if chg_1000 >= 6:
            score += 3
        elif chg_1000 >= 4:
            score += 2
        elif chg_1000 >= 2.5:
            score += 1

        if hold_pct >= 1:
            score += 4
        elif hold_pct >= 0:
            score += 3
        elif hold_pct >= -0.8:
            score += 1

        if signal_score >= 7:
            score += 2
        elif signal_score >= 4:
            score += 1
        if priority_score >= 78:
            score += 2
        elif priority_score >= 62:
            score += 1
        if is_mainline:
            score += 2
        if is_dragon:
            score += 2
        if auction_score >= 4:
            score += 1
        if 3 <= turnover <= 15:
            score += 1

        grade = "-"
        if score >= 10 and chg_1000 >= 4 and hold_pct >= 0 and is_mainline:
            grade = "S"
        elif score >= 8 and chg_1000 >= 3:
            grade = "A"
        elif score >= 6:
            grade = "B"

        if grade == "-":
            continue

        enriched = dict(confirm_item)
        enriched["confirm_1000_score"] = score
        enriched["confirm_1000_grade"] = grade
        enriched["confirm_1000_hold_pct"] = round(hold_pct, 2) if hold_pct is not None else None
        enriched["confirm_1000_lift_pct"] = round(chg_1000 - chg_0935, 2) if chg_0935 is not None and chg_1000 is not None else None
        items.append(enriched)

    items.sort(
        key=lambda item: (
            item.get("confirm_1000_grade", "-"),
            item.get("confirm_1000_score", 0),
            item.get("leader_score", 0),
            item.get("priority_score", 0),
        ),
        reverse=True,
    )
    return items


def get_board_names_for_item(item, board_code_map):
    entry = board_code_map.get(item.get("code", ""), {}) if isinstance(board_code_map, dict) else {}
    names = []
    for name in entry.get("boards", []):
        clean_name = clean_text(name)
        if clean_name and clean_name not in names:
            names.append(clean_name)
    industry_name = clean_text(item.get("industry_name"))
    if industry_name and industry_name not in names:
        names.append(industry_name)
    return names


def build_stage_focus_item(item, board_code_map, stage="0915"):
    board_entry = board_code_map.get(item.get("code", ""), {}) if isinstance(board_code_map, dict) else {}
    board_score = to_float(board_entry.get("score"), 0)
    signal_score = to_float(item.get("signal_score"), 0)
    priority_score = to_float(item.get("priority_score"), 0)
    leader_score = to_float(item.get("leader_score"), 0)
    industry_score = to_float(item.get("industry_hot_score"), 0)
    auction_score = to_float(item.get("auction_score"), 0)
    turnover = to_float(item.get("turnover"), 0)
    selected_today = bool(item.get("selected_today"))
    reasons = []

    if stage == "0915":
        stage_chg = item.get("auction_chg")
        if stage_chg is None:
            stage_chg = item.get("chg")
        stage_chg = to_float(stage_chg, 0)
        score = (
            auction_score * 18
            + max(stage_chg, 0) * 6
            + signal_score * 6
            + priority_score * 0.45
            + leader_score * 0.18
            + industry_score * 1.2
            + board_score * 2.4
            + min(turnover, 15) * 1.1
        )
        if selected_today:
            score += 8
            reasons.append("今日命中")
        if auction_score >= 4:
            reasons.append("竞价很强")
        elif auction_score >= 2:
            reasons.append("竞价偏强")
        if stage_chg >= 3:
            reasons.append("竞价涨幅靠前")
        elif stage_chg >= 1:
            reasons.append("竞价抬升")
    else:
        open_chg = item.get("open_chg_0931")
        if open_chg is None:
            open_chg = item.get("chg")
        open_chg = to_float(open_chg, 0)
        open_vs_auction = to_float(item.get("open_vs_auction_pct"), 0)
        score = (
            open_chg * 9
            + max(open_vs_auction, 0) * 7
            + auction_score * 11
            + signal_score * 5
            + priority_score * 0.42
            + leader_score * 0.3
            + industry_score * 1.2
            + board_score * 2.1
            + min(turnover, 18) * 0.9
        )
        if selected_today:
            score += 6
            reasons.append("今日命中")
        if open_chg >= 4:
            reasons.append("开盘强势")
        elif open_chg >= 2:
            reasons.append("开盘偏强")
        if open_vs_auction >= 1:
            reasons.append("开盘后继续走强")
        elif open_vs_auction >= 0.2:
            reasons.append("竞价承接尚可")
        if auction_score >= 4:
            reasons.append("竞价基础好")

    if signal_score >= 7:
        reasons.append("启动强度高")
    elif signal_score >= 4:
        reasons.append("有启动信号")
    if industry_score >= 7:
        reasons.append("主线行业")
    if board_score >= 8:
        reasons.append("热点板块前排")

    return {
        "code": item.get("code", ""),
        "name": item.get("name", ""),
        "price": item.get("price"),
        "chg": item.get("chg"),
        "auction_chg": item.get("auction_chg"),
        "open_chg_0931": item.get("open_chg_0931"),
        "open_vs_auction_pct": item.get("open_vs_auction_pct"),
        "auction_score": auction_score,
        "signal_score": signal_score,
        "priority_score": priority_score,
        "leader_score": leader_score,
        "industry_name": clean_text(item.get("industry_name")),
        "board_names": get_board_names_for_item(item, board_code_map),
        "is_mainline_industry": bool(item.get("is_mainline_industry")),
        "selected_today": selected_today,
        "focus_score": round(score, 2),
        "reason_text": " / ".join(reasons[:4]) if reasons else "继续观察",
    }


def build_stage_focus_summary(stage_key, title, session_payload, board_code_map):
    items = (session_payload or {}).get("items", []) if isinstance(session_payload, dict) else []
    if not items:
        return {
            "stage_key": stage_key,
            "title": title,
            "captured_at": (session_payload or {}).get("captured_at", ""),
            "available": False,
            "summary": "该时点还没有可用数据。",
            "board_name": "--",
            "board_score": 0,
            "board_reason": "等待快照",
            "leader": None,
            "items": [],
        }

    stage = "0915" if stage_key == "preopen_0915" else "0931"
    ranked = [build_stage_focus_item(item, board_code_map, stage=stage) for item in items]
    ranked.sort(key=lambda item: (item["focus_score"], item.get("leader_score", 0), item.get("priority_score", 0)), reverse=True)
    top_items = ranked[:5]

    theme_scores = {}
    for index, item in enumerate(top_items):
        names = item.get("board_names") or []
        if not names:
            names = ["未归类方向"]
        for name in names[:2]:
            theme = theme_scores.setdefault(name, {"score": 0.0, "count": 0, "leader": item})
            theme["score"] += item["focus_score"] * (1.18 if index == 0 else 1.0)
            theme["count"] += 1
            if item["focus_score"] > theme["leader"]["focus_score"]:
                theme["leader"] = item

    best_theme_name = "--"
    best_theme = {"score": 0.0, "count": 0, "leader": top_items[0]}
    if theme_scores:
        best_theme_name, best_theme = max(
            theme_scores.items(),
            key=lambda kv: (kv[1]["score"], kv[1]["count"], kv[1]["leader"]["focus_score"]),
        )

    leader = top_items[0]
    if best_theme_name != "--":
        board_reason = f"前排出现 {best_theme['count']} 只，龙一候选 {best_theme['leader']['name']}"
    else:
        board_reason = "前排个股还在分散，先看竞价强票。"
    summary = f"{title}主看 {best_theme_name}，龙一候选 {leader['name']}。"

    return {
        "stage_key": stage_key,
        "title": title,
        "captured_at": (session_payload or {}).get("captured_at", ""),
        "available": True,
        "summary": summary,
        "board_name": best_theme_name,
        "board_score": round(best_theme["score"], 1),
        "board_reason": board_reason,
        "leader": leader,
        "items": top_items,
    }

alerts_payload = {
    "latest_date": latest_date,
    "selection_date": selection_date,
    "count": len(alerts),
    "startup_count": len(startup_alerts),
    "startup_sa_count": len(startup_sa_alerts),
    "items": alerts[:20],
    "startup_items": startup_alerts[:20],
    "startup_sa_items": startup_sa_alerts[:20],
    "confirmed_count": 0,
    "confirmed_items": [],
    "mainline_leader_count": 0,
    "mainline_leader_items": [],
}
with open(ALERTS_PATH, "w", encoding="utf-8") as f:
    json.dump(alerts_payload, f, ensure_ascii=False, indent=2)

session_title_map = {
    "preopen_0915": "09:15竞价起始池",
    "preopen_0920": "09:20竞价观察池",
    "preopen_0925": "09:25盘前竞价池",
    "open_0931": "09:31开盘确认池",
    "open_0935": "09:35持续转强池",
    "open_1000": "10:00承接确认池",
    "pm_1430": "14:30午后观察池",
    "pm_1445": "14:45午后复核池",
    "close_1505": "15:05收盘复核池",
    "manual_intraday": "手动盘中快照",
    "manual": "手动盘中快照",
    "close": "收盘快照",
}
snapshot_views = {}
latest_early_open_items = []
latest_confirmed_items = []
for view_date in all_dates:
    base_map = {item["code"]: item for item in date_views.get(view_date, {}).get("all", [])}
    preopen_fallback_map = {
        item.get("code", ""): item
        for item in intraday_snapshots.get(view_date, {}).get("preopen_0925", {}).get("items", [])
    }
    close_review_fallback_map = {
        item.get("code", ""): item
        for item in intraday_snapshots.get(view_date, {}).get("close_1505", {}).get("items", [])
    }
    session_views = {}
    for session_key, session_payload in intraday_snapshots.get(view_date, {}).items():
        raw_items = session_payload.get("items", [])
        enriched_items = []
        for item in raw_items:
            code = item.get("code", "")
            base = base_map.get(code, {})
            fallback_item = preopen_fallback_map.get(code, {})
            enriched = dict(item)
            enriched["_snapshot_order"] = len(enriched_items)
            enriched["signal_score"] = base.get("signal_score", 0)
            enriched["signal_grade"] = base.get("signal_grade", "-")
            enriched["signal_phase"] = base.get("signal_phase", "观察")
            enriched["signal_summary"] = base.get("signal_summary", "")
            enriched["signal_detail"] = base.get("signal_detail", "")
            enriched["priority_score"] = base.get("priority_score", 0)
            enriched["priority_label"] = base.get("priority_label", "跟踪")
            enriched["is_focus_candidate"] = base.get("is_focus_candidate", False)
            enriched["is_dragon_candidate"] = base.get("is_dragon_candidate", False)
            enriched["leader_score"] = base.get("leader_score", 0)
            enriched["leader_label"] = base.get("leader_label", "跟踪")
            enriched["since_gain"] = base.get("since_gain")
            enriched["industry_name"] = base.get("industry_name", "")
            enriched["industry_hot_score"] = base.get("industry_hot_score", 0)
            enriched["is_mainline_industry"] = base.get("is_mainline_industry", False)
            enriched["selected_today"] = item.get("selected_today", base.get("selected_today", False))
            enriched["auction_price"] = item.get("auction_price", fallback_item.get("auction_price"))
            enriched["auction_chg"] = item.get("auction_chg", fallback_item.get("auction_chg"))
            enriched["auction_amount"] = item.get("auction_amount", fallback_item.get("auction_amount"))
            enriched["auction_volume"] = item.get("auction_volume", fallback_item.get("auction_volume"))
            enriched["open_price_0931"] = item.get("open_price_0931", fallback_item.get("open_price_0931"))
            enriched["open_chg_0931"] = item.get("open_chg_0931", fallback_item.get("open_chg_0931"))
            enriched["open_gap_pct"] = item.get("open_gap_pct", fallback_item.get("open_gap_pct"))
            enriched["open_vs_auction_pct"] = item.get("open_vs_auction_pct", fallback_item.get("open_vs_auction_pct"))
            enriched["open_price_0935"] = item.get("open_price_0935", fallback_item.get("open_price_0935"))
            enriched["open_chg_0935"] = item.get("open_chg_0935", fallback_item.get("open_chg_0935"))
            enriched["open_vs_auction_0935_pct"] = item.get("open_vs_auction_0935_pct", fallback_item.get("open_vs_auction_0935_pct"))
            enriched["open_vs_0931_pct"] = item.get("open_vs_0931_pct", fallback_item.get("open_vs_0931_pct"))
            enriched["open_price_1000"] = item.get("open_price_1000")
            enriched["open_chg_1000"] = item.get("open_chg_1000")
            enriched["open_vs_0935_pct"] = item.get("open_vs_0935_pct")
            enriched["auction_score"] = item.get("auction_score", fallback_item.get("auction_score", 0))
            enriched["auction_tags"] = item.get("auction_tags", fallback_item.get("auction_tags", []))
            close_item = close_review_fallback_map.get(code, {})
            close_chg = close_item.get("chg")
            enriched["close_price"] = close_item.get("price")
            enriched["close_chg"] = close_chg
            enriched["close_up"] = bool(close_item) and close_chg is not None and close_chg > 0
            enriched["close_limit_up"] = bool(close_item) and close_chg is not None and close_chg >= 9.8
            enriched_items.append(enriched)
        summary = dict(session_payload.get("summary", {}))
        if session_key != "close_1505":
            actionable_items = [item for item in enriched_items if item.get("selected_today") or (item.get("signal_score") or 0) > 0 or item.get("pool_group") == "today_new"]
            review_items = actionable_items or enriched_items
            close_hit_count = len([item for item in review_items if item.get("close_chg") is not None])
            close_up_count = len([item for item in review_items if item.get("close_up")])
            close_limit_up_count = len([item for item in review_items if item.get("close_limit_up")])
            summary["close_hit_count"] = close_hit_count
            summary["close_up_count"] = close_up_count
            summary["close_limit_up_count"] = close_limit_up_count
            summary["close_success_rate"] = round((close_up_count / close_hit_count) * 100, 1) if close_hit_count else None
        session_views[session_key] = {
            "session_key": session_key,
            "title": session_title_map.get(session_key, session_key),
            "captured_at": session_payload.get("captured_at", ""),
            "summary": summary,
            "items": enriched_items,
        }
    early_open_items = build_early_open_items(session_views)
    confirmed_items = build_open_1000_items(session_views)
    if view_date == latest_date:
        latest_early_open_items = early_open_items[:20]
        latest_confirmed_items = confirmed_items[:20]
    if early_open_items:
        session_views["early_open"] = {
            "session_key": "early_open",
            "title": "09:31早盘转强",
            "captured_at": session_views.get("open_0931", {}).get("captured_at", ""),
            "summary": {
                "total": len(early_open_items),
                "s_count": sum(1 for item in early_open_items if item["startup_grade"] == "S"),
                "a_count": sum(1 for item in early_open_items if item["startup_grade"] == "A"),
                "b_count": sum(1 for item in early_open_items if item["startup_grade"] == "B"),
            },
            "items": early_open_items[:20],
        }
    if confirmed_items:
        session_views["open_1000_confirm"] = {
            "session_key": "open_1000_confirm",
            "title": "10:00承接确认",
            "captured_at": session_views.get("open_1000", {}).get("captured_at", ""),
            "summary": {
                "total": len(confirmed_items),
                "s_count": sum(1 for item in confirmed_items if item["confirm_1000_grade"] == "S"),
                "a_count": sum(1 for item in confirmed_items if item["confirm_1000_grade"] == "A"),
                "b_count": sum(1 for item in confirmed_items if item["confirm_1000_grade"] == "B"),
                "strong_count": sum(1 for item in confirmed_items if (item.get("confirm_1000_score") or 0) >= 8),
            },
            "items": confirmed_items[:20],
        }
    snapshot_views[view_date] = session_views

alerts_payload["early_open_count"] = len(latest_early_open_items)
alerts_payload["early_open_items"] = latest_early_open_items
alerts_payload["confirmed_count"] = len(latest_confirmed_items)
alerts_payload["confirmed_items"] = latest_confirmed_items

latest_view = date_views.get(latest_date, {})
latest_all = latest_view.get("all", [])
absorb_count = sum(1 for item in latest_all if item.get("main_force_action_code") == "absorb")
pressure_count = sum(1 for item in latest_all if item.get("main_force_action_code") == "pressure")
distribution_count = sum(1 for item in latest_all if item.get("main_force_action_code") == "distribute")
high_risk_count = sum(1 for item in latest_all if item.get("is_high_risk"))
stage_focus_views = {}
if latest_all:
    pre_map = {item.get("code"): item for item in snapshot_views.get(latest_date, {}).get("preopen_0925", {}).get("items", [])}
    open_map = {item.get("code"): item for item in snapshot_views.get(latest_date, {}).get("open_0931", {}).get("items", [])}
    follow_map = {item.get("code"): item for item in snapshot_views.get(latest_date, {}).get("open_0935", {}).get("items", [])}
    confirm_map = {item.get("code"): item for item in snapshot_views.get(latest_date, {}).get("open_1000", {}).get("items", [])}
    manual_map = {item.get("code"): item for item in snapshot_views.get(latest_date, {}).get("manual_intraday", {}).get("items", [])}
    board_code_map = board_hotspots.get("by_code", {}) if isinstance(board_hotspots, dict) else {}
    latest_map = {}
    for item in latest_all:
        open_base = open_map.get(item["code"], {})
        follow_base = follow_map.get(item["code"], {})
        confirm_base = confirm_map.get(item["code"], {})
        manual_base = manual_map.get(item["code"], {})
        item["open_chg_0931"] = open_base.get("open_chg_0931")
        item["open_chg_0935"] = follow_base.get("open_chg_0935", open_base.get("open_chg_0935"))
        item["open_vs_auction_0935_pct"] = follow_base.get("open_vs_auction_0935_pct", open_base.get("open_vs_auction_0935_pct"))
        item["open_vs_0931_pct"] = follow_base.get("open_vs_0931_pct", open_base.get("open_vs_0931_pct"))
        item["open_chg_1000"] = confirm_base.get("open_chg_1000")
        item["open_vs_0935_pct"] = confirm_base.get("open_vs_0935_pct")
        item["manual_chg"] = manual_base.get("chg")
        dragon = build_dragon_profile(
            item,
            pre_item=pre_map.get(item["code"]),
            open_item=open_base,
            follow_item=follow_base,
            confirm_item=confirm_base,
            board_entry=board_code_map.get(item["code"], {}),
        )
        item["leader_score"] = dragon["score"]
        item["leader_label"] = dragon["label"]
        item["leader_summary"] = dragon["summary"]
        item["leader_reasons"] = dragon["reasons"]
        item["leader_risks"] = dragon["risks"]
        item["leader_boards"] = dragon["board_names"]
        item["intraday_fade_pct"] = dragon["intraday_fade_pct"]
        item["is_failed_leader"] = dragon["is_failed"]
        item["is_dragon_candidate"] = dragon["is_candidate"]
        item["is_mainline_leader"] = bool(item.get("is_mainline_industry")) and item["leader_score"] >= 60 and item.get("signal_score", 0) >= 3
        item["is_confirmed_1000"] = bool(
            confirm_base
            and (
                (confirm_base.get("open_chg_1000") or 0) >= 3
                and (confirm_base.get("open_vs_0935_pct") is None or (confirm_base.get("open_vs_0935_pct") or 0) >= -0.8)
            )
        )
        force_profile = build_main_force_profile(item)
        item["main_force_action_code"] = force_profile["action_code"]
        item["main_force_action_label"] = force_profile["action_label"]
        item["main_force_action_short"] = force_profile["action_short"]
        item["main_force_action_score"] = force_profile["action_score"]
        item["main_force_summary"] = force_profile["action_summary"]
        item["main_force_signals"] = force_profile["action_signals"]
        item["risk_score"] = force_profile["risk_score"]
        item["risk_level"] = force_profile["risk_level"]
        item["risk_summary"] = force_profile["risk_summary"]
        item["risk_notes"] = force_profile["risk_notes"]
        item["is_high_risk"] = force_profile["is_high_risk"]
        bull_profile = build_bull_profile(item, board_entry=board_code_map.get(item["code"], {}))
        item["bull_score"] = bull_profile["score"]
        item["bull_label"] = bull_profile["label"]
        item["bull_summary"] = bull_profile["summary"]
        item["bull_reasons"] = bull_profile["reasons"]
        item["bull_risks"] = bull_profile["risks"]
        item["is_bull_candidate"] = bull_profile["is_candidate"]
        item.update(build_staged_bull_flags(item))
        latest_map[item["code"]] = item

    for key in ("historical", "today_new", "alerts"):
        for item in latest_view.get(key, []):
            enriched = latest_map.get(item["code"])
            if not enriched:
                continue
            for field in ("leader_score", "leader_label", "leader_summary", "leader_reasons", "leader_risks", "leader_boards", "is_dragon_candidate", "is_mainline_leader", "is_confirmed_1000", "open_chg_0931", "open_chg_0935", "open_chg_1000", "open_vs_auction_0935_pct", "open_vs_0931_pct", "open_vs_0935_pct", "manual_chg", "intraday_fade_pct", "is_failed_leader", "main_force_action_code", "main_force_action_label", "main_force_action_short", "main_force_action_score", "main_force_summary", "main_force_signals", "risk_score", "risk_level", "risk_summary", "risk_notes", "is_high_risk", "bull_score", "bull_label", "bull_summary", "bull_reasons", "bull_risks", "is_bull_candidate", "bull_0915", "bull_0931", "bull_1000", "bull_stage"):
                item[field] = enriched.get(field)

    latest_all.sort(key=lambda item: (item.get("bull_score", 0), item.get("leader_score", 0), item.get("priority_score", 0), item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    latest_view.get("historical", []).sort(key=lambda item: (item.get("bull_score", 0), item.get("leader_score", 0), item.get("priority_score", 0), item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    latest_view.get("today_new", []).sort(key=lambda item: (item.get("bull_score", 0), item.get("leader_score", 0), item.get("priority_score", 0), item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)
    latest_view.get("alerts", []).sort(key=lambda item: (item.get("bull_score", 0), item.get("leader_score", 0), item.get("priority_score", 0), item["signal_phase_rank"], item["signal_score"], item["chg"]), reverse=True)

    latest_session_views = snapshot_views.get(latest_date, {})
    stage_focus_views[latest_date] = {
        "preopen_0915": build_stage_focus_summary(
            "preopen_0915",
            "09:15竞价",
            latest_session_views.get("preopen_0915", {}),
            board_code_map,
        ),
        "open_0931": build_stage_focus_summary(
            "open_0931",
            "09:31开盘",
            latest_session_views.get("open_0931", {}),
            board_code_map,
        ),
    }

dragon_count = sum(1 for item in latest_all if item.get("is_dragon_candidate"))
bull_count = sum(1 for item in latest_all if item.get("is_bull_candidate"))
bull_0915_count = sum(1 for item in latest_all if item.get("bull_0915"))
bull_0931_count = sum(1 for item in latest_all if item.get("bull_0931"))
bull_1000_count = sum(1 for item in latest_all if item.get("bull_1000"))
failed_count = sum(1 for item in latest_all if item.get("is_failed_leader"))
mainline_leader_count = sum(1 for item in latest_all if item.get("is_mainline_leader"))
alerts_payload["dragon_count"] = dragon_count
alerts_payload["dragon_items"] = [item for item in latest_all if item.get("is_dragon_candidate")][:20]
alerts_payload["bull_count"] = bull_count
alerts_payload["bull_items"] = [item for item in latest_all if item.get("is_bull_candidate")][:20]
alerts_payload["bull_0915_count"] = bull_0915_count
alerts_payload["bull_0931_count"] = bull_0931_count
alerts_payload["bull_1000_count"] = bull_1000_count
alerts_payload["failed_count"] = failed_count
alerts_payload["failed_items"] = [item for item in latest_all if item.get("is_failed_leader")][:20]
alerts_payload["mainline_leader_count"] = mainline_leader_count
alerts_payload["mainline_leader_items"] = [item for item in latest_all if item.get("is_mainline_leader")][:20]
alerts_payload["absorb_count"] = absorb_count
alerts_payload["pressure_count"] = pressure_count
alerts_payload["distribution_count"] = distribution_count
alerts_payload["high_risk_count"] = high_risk_count
with open(ALERTS_PATH, "w", encoding="utf-8") as f:
    json.dump(alerts_payload, f, ensure_ascii=False, indent=2)

panel_core_payload = {
    "dateViews": date_views,
    "trends": trend_data,
    "miniKlines": {
        code: [row.get("close") for row in rows if row.get("close") is not None]
        for code, rows in mini_kline_data.items()
    },
    "allDates": all_dates,
    "alerts": alerts[:20],
    "stageFocusViews": stage_focus_views,
}
panel_snapshots_payload = snapshot_views
panel_detail_klines_payload = detail_kline_data

with open(PANEL_CORE_DATA_PATH, "w", encoding="utf-8") as f:
    json.dump(panel_core_payload, f, ensure_ascii=False)
with open(PANEL_SNAPSHOTS_DATA_PATH, "w", encoding="utf-8") as f:
    json.dump(panel_snapshots_payload, f, ensure_ascii=False)
with open(PANEL_DETAIL_KLINES_PATH, "w", encoding="utf-8") as f:
    json.dump(panel_detail_klines_payload, f, ensure_ascii=False)

dates_json = json.dumps(all_dates, ensure_ascii=False)
generated_at = datetime.now()
web_version = format_release_version(generated_at)
web_build_at = generated_at.strftime("%Y-%m-%d %H:%M:%S")
data_trade_date = latest_date or "--"

html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>筹码集中监控看板</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='12' fill='%23172033'/%3E%3Cpath d='M16 44h8V28h-8zm12 0h8V20h-8zm12 0h8V12h-8z' fill='%23f5222d'/%3E%3C/svg%3E">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;background:#f3f5f7;color:#222;padding:20px}}
.header{{background:linear-gradient(135deg,#172033,#0f3b4c);color:#fff;padding:24px 32px;border-radius:12px;margin-bottom:18px}}
.header h1{{font-size:24px;font-weight:600}}
.header .sub{{color:#c3d0da;font-size:14px;margin-top:8px}}
.header .meta-row{{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}}
.header .meta-chip{{display:inline-flex;align-items:center;min-height:30px;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12);font-size:12px;color:#e2e8f0}}
.header .navlinks{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}}
.header .navlinks a{{display:inline-flex;align-items:center;justify-content:center;padding:8px 12px;border-radius:8px;background:rgba(255,255,255,.12);color:#fff;text-decoration:none;font-size:13px}}
.menu-tabs{{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}}
.menu-tab{{border:0;border-radius:8px;padding:9px 14px;background:rgba(255,255,255,.12);color:#fff;font-size:13px;cursor:pointer}}
.menu-tab.active{{background:#fff;color:#172033;font-weight:600}}
.header .stats{{display:flex;gap:18px;margin-top:16px;flex-wrap:wrap}}
.stat-item{{min-width:92px}}
.stat-item .num{{font-size:28px;font-weight:700}}
.stat-item .label{{font-size:12px;color:#c3d0da}}
.stat-item .num.up{{color:#ff6b6b}}
.stat-item .num.down{{color:#2fbf71}}
.grade-strip{{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:12px;margin-bottom:18px}}
.grade-box{{background:#fff;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.grade-box.clickable{{cursor:pointer;transition:.18s}}
.grade-box.clickable:hover{{transform:translateY(-1px);box-shadow:0 4px 14px rgba(15,23,42,.10)}}
.grade-box.active{{box-shadow:0 0 0 2px rgba(22,119,255,.18),0 6px 16px rgba(22,119,255,.12)}}
.grade-box .k{{font-size:12px;color:#666}}
.grade-box .v{{font-size:24px;font-weight:700;margin-top:4px}}
.grade-box.s{{border-top:4px solid #cf1322}}
.grade-box.a{{border-top:4px solid #fa8c16}}
.grade-box.b{{border-top:4px solid #1677ff}}
.grade-box.r{{border-top:4px solid #13c2c2}}
.pool-strip{{display:grid;grid-template-columns:repeat(2,minmax(180px,1fr));gap:12px;margin-bottom:18px}}
.pool-box{{background:#fff;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.08);cursor:pointer;transition:.18s}}
.pool-box:hover{{transform:translateY(-1px);box-shadow:0 4px 14px rgba(15,23,42,.10)}}
.pool-box.active{{box-shadow:0 0 0 2px rgba(22,119,255,.18),0 6px 16px rgba(22,119,255,.12)}}
.pool-box .k{{font-size:12px;color:#666}}
.pool-box .v{{font-size:24px;font-weight:700;margin-top:4px}}
.pool-box .d{{font-size:12px;color:#8c8c8c;margin-top:4px}}
.signal-board{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin-bottom:18px}}
.signal-card{{background:#fff;border-radius:10px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.08);border-left:4px solid #ff7a45;cursor:pointer;touch-action:manipulation}}
.signal-card:hover{{border-color:#91caff;box-shadow:0 8px 22px rgba(22,119,255,.12)}}
.signal-card.startup{{border-left-color:#f5222d;background:#fff7f7}}
.section-panel{{display:none}}
.section-panel.active{{display:block}}
.section-band{{background:#fff;border-radius:12px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.08);margin-bottom:18px}}
.section-band h2{{font-size:17px;margin:0 0 6px}}
.section-band .sub{{font-size:13px;color:#667085}}
.overview-grid{{display:grid;grid-template-columns:1.2fr .8fr;gap:18px;margin-bottom:18px}}
.overview-detail-panel{{background:#fff;border-radius:12px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.08);position:sticky;top:12px}}
.overview-detail-panel h2{{font-size:18px;margin:0 0 8px}}
.stage-focus-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:14px}}
.stage-focus-card{{padding:14px 16px;border-radius:12px;background:#f8fafc;border:1px solid #e5e7eb}}
.stage-focus-card .stage-tag{{display:inline-flex;align-items:center;min-height:24px;padding:0 10px;border-radius:999px;background:#e8f3ff;color:#0958d9;font-size:12px;font-weight:700}}
.stage-focus-card .stage-time{{font-size:12px;color:#667085;margin-left:8px}}
.stage-focus-card .stage-title{{margin-top:10px;font-size:17px;font-weight:700;color:#101828}}
.stage-focus-card .stage-meta{{margin-top:6px;font-size:12px;color:#667085;line-height:1.6}}
.stage-focus-card .stage-board{{margin-top:12px;padding:12px;border-radius:10px;background:#fff;border:1px solid #e5e7eb}}
.stage-focus-card .stage-board .k{{font-size:12px;color:#667085}}
.stage-focus-card .stage-board .v{{margin-top:4px;font-size:16px;font-weight:700;color:#101828}}
.stage-focus-card .stage-board .d{{margin-top:4px;font-size:12px;color:#667085;line-height:1.6}}
.stage-focus-card .stage-leader{{margin-top:12px;padding:12px;border-radius:10px;background:#fff7e6;border:1px solid #ffe7ba}}
.stage-focus-card .stage-leader .top{{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}}
.stage-focus-card .stage-leader .name{{font-size:15px;font-weight:700;color:#101828}}
.stage-focus-card .stage-leader .sub{{margin-top:4px;font-size:12px;color:#667085;line-height:1.6}}
.stage-focus-card .stage-list{{display:flex;flex-direction:column;gap:8px;margin-top:12px}}
.stage-focus-card .stage-list-item{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:10px;background:#fff;border:1px solid #e5e7eb}}
.stage-focus-card .stage-list-item .name{{font-size:13px;font-weight:700;color:#101828}}
.stage-focus-card .stage-list-item .sub{{margin-top:2px;font-size:12px;color:#667085}}
.stage-focus-card.empty{{background:#fff;border-style:dashed}}
.overview-detail-meta{{font-size:13px;color:#667085;margin-bottom:12px}}
.overview-detail-count{{font-size:28px;font-weight:700;color:#1677ff;margin-bottom:14px}}
.overview-detail-list{{display:flex;flex-direction:column;gap:10px}}
.overview-detail-row{{padding:10px 12px;border-radius:8px;background:#f7f9fc}}
.overview-detail-row .name{{font-size:14px;font-weight:600}}
.overview-detail-row .sub{{font-size:12px;color:#667085;margin-top:3px}}
.overview-preview-group{{padding:12px;border:1px solid #eaecf0;border-radius:12px;background:#fbfdff}}
.overview-preview-group.active{{border-color:#91caff;box-shadow:0 0 0 1px rgba(22,119,255,.14) inset;background:#f5f9ff}}
.overview-preview-head{{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:10px}}
.overview-preview-head .title{{font-size:14px;font-weight:700;color:#101828}}
.overview-preview-head .meta{{font-size:12px;color:#667085;line-height:1.5;margin-top:4px}}
.overview-preview-count{{flex:0 0 auto;min-width:42px;padding:5px 10px;border-radius:999px;background:#eef4ff;color:#175cd3;font-size:12px;font-weight:700;text-align:center}}
.overview-preview-items{{display:flex;flex-direction:column;gap:8px}}
.overview-preview-item{{padding:10px 12px;border-radius:10px;background:#f7f9fc;border:1px solid #eef2f6}}
.overview-preview-item .top{{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}}
.overview-preview-item .name{{font-size:13px;font-weight:600;color:#101828}}
.overview-preview-item .score{{flex:0 0 auto}}
.overview-preview-item .sub{{font-size:12px;color:#667085;line-height:1.5;margin-top:4px}}
.overview-preview-item.empty{{color:#98a2b3;text-align:center}}
.overview-preview-footer{{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:10px;padding-top:10px;border-top:1px dashed #d0d5dd}}
.overview-preview-footer .hint{{font-size:12px;color:#667085}}
.overview-preview-link{{display:inline-flex;align-items:center;justify-content:center;min-height:32px;padding:6px 12px;border-radius:999px;background:#e6f4ff;color:#0958d9;text-decoration:none;font-size:12px;font-weight:600}}
.mobile-overview-modal,.stock-kline-modal{{display:none;position:fixed;inset:0;z-index:90;background:rgba(15,23,42,.48);padding:24px}}
.stock-kline-modal{{z-index:130}}
.mobile-overview-modal.open,.stock-kline-modal.open{{display:flex;align-items:center;justify-content:center}}
.mobile-overview-sheet,.stock-kline-sheet{{width:min(720px,100%);max-height:min(86vh,760px);background:#fff;border-radius:14px;padding:16px 16px 20px;box-shadow:0 24px 60px rgba(15,23,42,.24);overflow:auto}}
.overview-stack{{display:flex;flex-direction:column;gap:18px}}
.stock-kline-head{{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}}
.stock-kline-title{{font-size:18px;font-weight:700;color:#101828}}
.stock-kline-meta{{font-size:12px;color:#667085;line-height:1.6;margin-top:4px}}
.stock-kline-close{{display:inline-flex;align-items:center;justify-content:center;min-width:36px;height:36px;border:0;border-radius:999px;background:#eef2f6;color:#344054;font-size:18px;cursor:pointer}}
.stock-kline-chart{{background:#fff;border:1px solid #edf2f7;border-radius:10px;padding:12px;margin-top:12px}}
.ops-grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
.log-box{{background:#0f172a;color:#dbe4f0;border-radius:10px;padding:14px;min-height:280px;max-height:420px;overflow:auto;font:12px/1.6 Consolas,Menlo,monospace;white-space:pre-wrap}}
.quick-actions{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}}
.signal-card .top{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px}}
.signal-card .name{{font-size:16px;font-weight:600}}
.signal-card .meta{{font-size:13px;color:#666}}
.signal-card .desc{{font-size:13px;color:#444;line-height:1.5}}
.snapshot-wrap{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-bottom:18px}}
.snapshot-card{{background:#fff;border-radius:10px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.08);border-top:4px solid #1677ff}}
.snapshot-card .title{{font-size:16px;font-weight:600}}
.snapshot-card .meta{{font-size:12px;color:#666;margin-top:4px}}
.snapshot-card .summary{{display:flex;gap:14px;flex-wrap:wrap;margin:12px 0}}
.snapshot-card .summary .item{{font-size:12px;color:#666}}
.snapshot-card .summary .item strong{{display:block;font-size:18px;color:#222}}
.snapshot-list{{display:flex;flex-direction:column;gap:8px}}
.snapshot-row{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 10px;background:#f7f9fc;border-radius:8px}}
.snapshot-row .left{{min-width:0}}
.snapshot-row .name{{font-size:14px;font-weight:600}}
.snapshot-row .sub{{font-size:12px;color:#667085;margin-top:2px}}
.snapshot-row .right{{text-align:right;white-space:nowrap}}
.board-list{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}}
.board-item{{padding:10px 12px;border-radius:10px;background:#f8fafc;border:1px solid #e5e7eb}}
.board-item .n{{font-size:14px;font-weight:600}}
.board-item .m{{font-size:12px;color:#667085;margin-top:4px}}
.toolbar{{background:#fff;border-radius:12px;padding:16px 20px;margin-bottom:16px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.toolbar input{{border:1px solid #d9d9d9;border-radius:6px;padding:8px 14px;font-size:14px;width:260px;outline:0;transition:.2s}}
.toolbar input:focus{{border-color:#1677ff;box-shadow:0 0 0 2px rgba(22,119,255,.15)}}
.toolbar select{{border:1px solid #d9d9d9;border-radius:6px;padding:8px 12px;font-size:14px;outline:0;background:#fff;cursor:pointer}}
.toolbar .query-btn{{border-color:#0f766e;background:#0f766e}}
.toolbar .query-btn:hover{{background:#115e59;border-color:#115e59}}
.mobile-table-toolbar{{display:none}}
.mobile-filter-drawer{{display:none}}
.mobile-stock-list{{display:none}}
.action-btn{{border:1px solid #1677ff;background:#1677ff;color:#fff;border-radius:6px;padding:8px 14px;font-size:14px;cursor:pointer;transition:.2s}}
.action-btn:hover{{background:#0958d9;border-color:#0958d9}}
.action-btn:disabled{{background:#91caff;border-color:#91caff;cursor:not-allowed}}
.status-text{{font-size:13px;color:#666;min-width:220px}}
.toolbar .count{{font-size:14px;color:#666;margin-left:auto}}
.table-wrap{{background:#fff;border-radius:12px;overflow:auto;max-width:100%;-webkit-overflow-scrolling:touch;overscroll-behavior-x:contain;touch-action:pan-x pan-y;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
table{{width:100%;min-width:1460px;border-collapse:collapse;font-size:14px}}
thead{{background:#fafafa}}
th{{padding:12px 16px;text-align:left;font-weight:600;color:#555;border-bottom:2px solid #eee;white-space:nowrap;position:sticky;top:0;background:#fafafa;z-index:1}}
th.sortable{{cursor:pointer;user-select:none}}
th.sortable:hover{{color:#1677ff}}
td{{padding:10px 16px;border-bottom:1px solid #f0f0f0;vertical-align:middle}}
tr:hover{{background:#f6fbff;transition:.15s}}
th.col-index,td.col-index,th.col-code,td.col-code,th.col-name,td.col-name{{position:sticky;background:#fff;z-index:3}}
th.col-index,td.col-index{{left:0;min-width:48px}}
th.col-code,td.col-code{{left:48px;min-width:92px}}
th.col-name,td.col-name{{left:140px;min-width:128px;box-shadow:1px 0 0 #eef2f6}}
th.col-index,th.col-code,th.col-name{{background:#fafafa;z-index:5}}
.badge{{display:inline-block;padding:2px 10px;border-radius:10px;font-size:12px;font-weight:500;min-width:56px;text-align:center}}
.badge.up{{background:#fff1f0;color:#cf1322}}
.badge.down{{background:#f6ffed;color:#389e0d}}
.badge.flat{{background:#f5f5f5;color:#999}}
.signal-badge{{display:inline-block;padding:2px 8px;border-radius:10px;background:#fff7e6;color:#d46b08;font-size:12px;margin-right:6px;margin-bottom:4px}}
.signal-badge.startup{{background:#fff1f0;color:#cf1322}}
.signal-badge.grade-a{{background:#fff7e6;color:#d46b08}}
.signal-badge.grade-b{{background:#e6f4ff;color:#1677ff}}
.signal-badge.phase{{background:#f0f5ff;color:#1d39c4}}
.signal-badge.priority.focus{{background:#f6ffed;color:#389e0d}}
.signal-badge.priority.key{{background:#e6f4ff;color:#1677ff}}
.signal-badge.priority.watch{{background:#f9f0ff;color:#722ed1}}
.signal-badge.dragon{{background:#fff1f0;color:#cf1322}}
.signal-badge.dragon-watch{{background:#fff7e6;color:#d46b08}}
.signal-badge.action-absorb{{background:#f6ffed;color:#237804}}
.signal-badge.action-pressure{{background:#e6f4ff;color:#0958d9}}
.signal-badge.action-distribute{{background:#fff1f0;color:#cf1322}}
.signal-badge.action-neutral{{background:#f5f5f5;color:#595959}}
.signal-badge.risk-low{{background:#f6ffed;color:#237804}}
.signal-badge.risk-watch{{background:#fff7e6;color:#ad6800}}
.signal-badge.risk-high{{background:#fff1f0;color:#cf1322}}
.stock-code{{color:#1677ff;font-weight:500;font-family:'SFMono-Regular',Menlo,monospace}}
.signal-text{{font-size:13px;line-height:1.5}}
.signal-text .detail{{color:#666;margin-top:4px}}
.trend-mini{{display:flex;gap:2px;align-items:flex-end;height:24px}}
.kline-cell svg{{display:block}}
.clickable-row{{cursor:pointer;touch-action:manipulation}}
.clickable-row.active{{background:#eef6ff}}
.detail-row{{display:none;background:#fbfdff}}
.detail-row.open{{display:table-row}}
.detail-panel{{padding:18px 16px}}
.detail-grid{{display:grid;grid-template-columns:minmax(420px,2fr) minmax(240px,1fr);gap:18px;align-items:start}}
.detail-chart{{background:#fff;border:1px solid #edf2f7;border-radius:8px;padding:12px}}
.detail-metrics{{background:#fff;border:1px solid #edf2f7;border-radius:8px;padding:12px}}
.metric-list{{display:grid;grid-template-columns:repeat(2,minmax(110px,1fr));gap:10px}}
.metric-item{{padding:8px 10px;background:#f7f9fc;border-radius:6px}}
.metric-item .k{{font-size:12px;color:#667085}}
.metric-item .v{{font-size:15px;font-weight:600;margin-top:4px}}
.hint-text{{font-size:12px;color:#8c8c8c}}
.mobile-stock-detail-modal{{display:none;position:fixed;inset:0;z-index:98;background:rgba(15,23,42,.52);padding:0}}
.mobile-stock-detail-modal.open{{display:flex;align-items:flex-end}}
.mobile-stock-detail-sheet{{width:100%;max-height:88vh;background:#fff;border-radius:18px 18px 0 0;box-shadow:0 -22px 48px rgba(15,23,42,.24);overflow:auto;-webkit-overflow-scrolling:touch}}
.mobile-stock-detail-sheet.wide{{max-height:94vh;border-radius:12px 12px 0 0}}
.mobile-stock-detail-handle{{width:44px;height:5px;border-radius:999px;background:#d0d5dd;margin:10px auto 8px}}
.mobile-stock-detail-head{{position:sticky;top:0;z-index:2;background:#fff;padding:8px 14px 12px;border-bottom:1px solid #eef2f6}}
.mobile-stock-detail-top{{display:flex;align-items:flex-start;justify-content:space-between;gap:10px}}
.mobile-stock-detail-name{{font-size:18px;font-weight:800;color:#101828;line-height:1.25}}
.mobile-stock-detail-meta{{font-size:12px;color:#667085;line-height:1.5;margin-top:3px}}
.mobile-stock-detail-price{{text-align:right;flex:0 0 auto}}
.mobile-stock-detail-price .p{{font-size:20px;font-weight:800;color:#101828}}
.mobile-stock-detail-actions{{display:flex;gap:8px;margin-top:12px;overflow-x:auto;padding-bottom:2px}}
.mobile-stock-detail-actions button{{display:inline-flex;align-items:center;justify-content:center;min-height:36px;padding:8px 12px;border:0;border-radius:999px;background:#eef4ff;color:#0958d9;font-size:12px;font-weight:700;white-space:nowrap}}
.mobile-stock-detail-actions .close{{background:#f2f4f7;color:#344054}}
.mobile-stock-detail-actions .wide.active{{background:#172033;color:#fff}}
.mobile-stock-detail-body{{padding:14px;display:flex;flex-direction:column;gap:12px}}
.mobile-detail-section{{border:1px solid #e5e7eb;border-radius:12px;background:#fff;padding:12px}}
.mobile-detail-section h3{{margin:0 0 10px;font-size:15px;color:#101828}}
.mobile-detail-metrics{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}}
.mobile-detail-metric{{padding:10px 11px;border-radius:10px;background:#f8fafc;min-width:0}}
.mobile-detail-metric .k{{font-size:11px;color:#667085;line-height:1.35}}
.mobile-detail-metric .v{{font-size:15px;font-weight:800;color:#101828;margin-top:4px;word-break:break-word}}
.mobile-detail-badges{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}}
.mobile-detail-text{{font-size:13px;color:#475467;line-height:1.65}}
.mobile-detail-text strong{{color:#101828}}
.mobile-detail-kline{{border:1px solid #edf2f7;border-radius:10px;padding:10px;background:#fff;overflow:hidden}}
.mobile-detail-risk{{color:#a61d24}}
@media(min-width:640px){{.mobile-stock-detail-sheet.wide .mobile-detail-metrics{{grid-template-columns:repeat(3,minmax(0,1fr))}}.mobile-stock-detail-sheet.wide .mobile-stock-detail-body{{display:grid;grid-template-columns:1.15fr .85fr;align-items:start}}.mobile-stock-detail-sheet.wide .mobile-detail-section.kline{{grid-column:1 / -1}}}}
.footer{{text-align:center;margin-top:20px;color:#999;font-size:13px;padding:12px}}
.empty-state{{background:#fff;border-radius:10px;padding:18px;color:#666;box-shadow:0 1px 3px rgba(0,0,0,.08);margin-bottom:18px}}
.mobile-bottom-nav{{display:none}}
@media(max-width:768px){{body{{padding:12px 12px 96px}} .header{{padding:18px}} .header .meta-row{{gap:8px}} .header .meta-chip{{font-size:11px;padding:6px 10px}} .header .navlinks{{display:none}} .menu-tabs{{display:none}} .header .stats{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}} .stat-item{{min-width:0;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,.08);margin:0}} .stat-item .num{{font-size:22px}} .grade-strip{{grid-template-columns:repeat(2,minmax(120px,1fr))}} .pool-strip{{grid-template-columns:1fr 1fr}} .overview-grid{{grid-template-columns:1fr}} .overview-detail-panel{{display:none}} .ops-grid{{grid-template-columns:1fr}} .detail-grid{{grid-template-columns:1fr}} .metric-list{{grid-template-columns:1fr 1fr}} td,th{{padding:8px 10px;font-size:13px}} .toolbar{{display:none}} .mobile-table-toolbar{{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px;padding:12px 14px;border-radius:12px;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.08)}} .mobile-table-toolbar .left{{display:flex;flex-direction:column;gap:4px;min-width:0}} .mobile-table-toolbar .title{{font-size:15px;font-weight:700;color:#101828}} .mobile-table-toolbar .meta{{font-size:12px;color:#667085;line-height:1.5}} .mobile-table-toolbar .actions{{display:flex;gap:8px;flex:0 0 auto}} .mobile-table-toolbar .mini-btn{{display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:8px 12px;border-radius:999px;border:0;background:#eef4ff;color:#0958d9;font-size:13px;font-weight:600}} .mobile-table-toolbar .mini-btn.primary{{background:#1677ff;color:#fff}} .mobile-filter-drawer{{position:fixed;inset:0;z-index:95;background:rgba(15,23,42,.48)}} .mobile-filter-drawer.open{{display:flex;align-items:flex-end}} .mobile-filter-sheet{{width:100%;max-height:min(88vh,820px);background:#fff;border-radius:18px 18px 0 0;padding:14px 14px 18px;box-shadow:0 -20px 40px rgba(15,23,42,.18);overflow:auto}} .mobile-filter-handle{{width:44px;height:5px;border-radius:999px;background:#d0d5dd;margin:0 auto 12px}} .mobile-filter-head{{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}} .mobile-filter-head h3{{margin:0;font-size:18px}} .mobile-filter-head .sub{{font-size:12px;color:#667085;line-height:1.6;margin-top:4px}} .mobile-filter-close{{display:inline-flex;align-items:center;justify-content:center;min-width:36px;height:36px;border:0;border-radius:999px;background:#eef2f6;color:#344054;font-size:18px;cursor:pointer}} .mobile-filter-grid{{display:grid;grid-template-columns:1fr;gap:12px}} .mobile-filter-grid .field{{display:flex;flex-direction:column;gap:6px}} .mobile-filter-grid label{{font-size:12px;color:#667085}} .mobile-filter-grid input,.mobile-filter-grid select{{border:1px solid #d0d5dd;border-radius:10px;padding:10px 12px;font-size:14px;background:#fff}} .mobile-filter-actions{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}} .mobile-filter-actions button{{display:inline-flex;align-items:center;justify-content:center;min-height:40px;padding:8px 14px;border-radius:999px;border:0;font-size:13px;font-weight:600}} .mobile-filter-actions .primary{{background:#1677ff;color:#fff}} .mobile-filter-actions .ghost{{background:#eef4ff;color:#0958d9}} .mobile-filter-actions .warn{{background:#f4f4f5;color:#344054}} .table-wrap{{max-height:none !important;overflow-x:auto;overflow-y:visible}} table{{min-width:1380px}} th.col-index,td.col-index,th.col-code,td.col-code{{position:static;left:auto;min-width:auto;box-shadow:none;z-index:auto}} th.col-name,td.col-name{{left:0;min-width:104px;max-width:118px;z-index:4}} th.col-name{{z-index:6}} body.mobile-core-columns .col-start-date,body.mobile-core-columns .col-start-price,body.mobile-core-columns .col-trend,body.mobile-core-columns .col-bull,body.mobile-core-columns .col-strength{{display:none}} .mobile-overview-modal.open,.stock-kline-modal.open{{align-items:flex-end;padding:0}} .mobile-overview-sheet,.stock-kline-sheet{{width:100%;max-height:min(82vh,760px);border-radius:18px 18px 0 0;padding:14px 14px 20px;box-shadow:0 -20px 40px rgba(15,23,42,.18)}} .mobile-overview-handle{{width:44px;height:5px;border-radius:999px;background:#d0d5dd;margin:0 auto 12px}} .mobile-overview-head{{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}} .mobile-overview-head h3{{margin:0;font-size:18px}} .mobile-overview-close{{display:inline-flex;align-items:center;justify-content:center;min-width:36px;height:36px;border:0;border-radius:999px;background:#eef2f6;color:#344054;font-size:18px;cursor:pointer}} .mobile-overview-summary{{font-size:12px;color:#667085;line-height:1.6;margin-bottom:12px}} .mobile-overview-list{{display:flex;flex-direction:column;gap:8px}} .mobile-overview-item{{padding:12px;border-radius:12px;background:#f8fafc;border:1px solid #e5e7eb}} .mobile-overview-item .top{{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}} .mobile-overview-item .name{{font-size:14px;font-weight:700;color:#101828}} .mobile-overview-item .sub{{font-size:12px;color:#667085;line-height:1.5;margin-top:4px}} .mobile-overview-actions{{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}} .mobile-overview-actions a,.mobile-overview-actions button{{display:inline-flex;align-items:center;justify-content:center;min-height:38px;padding:8px 14px;border-radius:999px;border:0;background:#1677ff;color:#fff;text-decoration:none;font-size:13px;font-weight:600}} .mobile-overview-actions .ghost{{background:#eef4ff;color:#0958d9}} .mobile-bottom-nav{{position:fixed;left:12px;right:12px;bottom:12px;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;padding:8px;background:rgba(16,24,40,.94);backdrop-filter:blur(14px);border-radius:16px;box-shadow:0 16px 32px rgba(15,23,42,.22);z-index:40}} .mobile-bottom-nav button,.mobile-bottom-nav a{{display:flex;align-items:center;justify-content:center;min-height:44px;padding:8px 4px;border-radius:12px;border:0;background:transparent;color:#cbd5e1;font-size:11px;font-weight:600;text-decoration:none;text-align:center}} .mobile-bottom-nav button.active{{background:#fff;color:#172033}} .mobile-bottom-nav a.news-link{{background:rgba(255,255,255,.08)}}}}
@media(max-width:768px){{.signal-board,.snapshot-wrap{{display:flex;flex-direction:column;gap:12px}}.signal-card,.snapshot-card{{border-radius:12px;padding:14px 14px 12px}}.signal-card .top,.snapshot-row{{align-items:flex-start}}.signal-card .meta,.signal-card .desc,.snapshot-row .sub{{font-size:12px;line-height:1.55}}.snapshot-card .summary{{gap:8px}}.snapshot-card .summary .item{{flex:1 1 44%;padding:10px 12px;border-radius:10px;background:#f8fafc}}.snapshot-row{{flex-direction:column;padding:12px}}.snapshot-row .right{{width:100%;display:flex;justify-content:space-between;align-items:center;text-align:left;padding-top:8px;border-top:1px dashed #d0d5dd}}.mobile-stock-list{{display:none;flex-direction:column;gap:10px;margin-bottom:12px}}.mobile-stock-card{{padding:12px;border-radius:12px;background:#fff;border:1px solid #e5e7eb;box-shadow:0 1px 3px rgba(0,0,0,.06)}}.mobile-stock-card .top{{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}}.mobile-stock-card .name{{font-size:14px;font-weight:700;color:#101828}}.mobile-stock-card .sub{{font-size:12px;color:#667085;line-height:1.55;margin-top:4px}}.mobile-stock-card .metrics{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:10px}}.mobile-stock-card .metric{{padding:8px 10px;border-radius:10px;background:#f8fafc}}.mobile-stock-card .metric .k{{font-size:11px;color:#667085}}.mobile-stock-card .metric .v{{font-size:13px;font-weight:700;color:#101828;margin-top:3px}}.mobile-stock-card .badges{{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}}.mobile-stock-card .summary{{font-size:12px;color:#475467;line-height:1.55;margin-top:10px}}.mobile-stock-card .actions{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}}.mobile-stock-card .actions button{{display:inline-flex;align-items:center;justify-content:center;min-height:34px;padding:7px 11px;border:0;border-radius:999px;background:#eef4ff;color:#0958d9;font-size:12px;font-weight:700}}.mobile-stock-card .actions button.primary{{background:#1677ff;color:#fff}}body.mobile-list-mode .table-wrap{{display:none}}body.mobile-list-mode .mobile-stock-list{{display:flex}}}}
@media(max-width:768px){{.mobile-stock-detail-modal.wide{{align-items:stretch;background:#fff}}.mobile-stock-detail-modal.wide .mobile-stock-detail-sheet{{height:100vh;max-height:100vh;border-radius:0;box-shadow:none}}.mobile-stock-detail-modal.wide .mobile-stock-detail-body{{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,.85fr);gap:10px;padding:10px}}.mobile-stock-detail-modal.wide .mobile-detail-section{{padding:10px}}.mobile-stock-detail-modal.wide .mobile-detail-section.kline{{grid-column:1 / -1}}.mobile-stock-detail-modal.wide .mobile-detail-metrics{{grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}}.mobile-stock-detail-modal.wide .mobile-detail-metric{{padding:8px}}.mobile-stock-detail-modal.wide .mobile-detail-kline{{min-height:240px}}.mobile-stock-detail-modal.wide .mobile-stock-detail-name{{font-size:16px}}.mobile-stock-detail-modal.wide .mobile-stock-detail-head{{padding:6px 10px 8px}}.mobile-stock-detail-modal.wide .mobile-stock-detail-actions{{margin-top:8px}}.mobile-stock-detail-modal.wide .mobile-stock-detail-actions button{{min-height:32px;padding:6px 10px}}}}
</style>
<style id="role-gate-style">html:not(.mx-admin) [data-admin-only]{{display:none!important}}</style>
</head>
<body>

<div class="header">
  <h1>监控看板</h1>
  <div class="sub">固定 {len(stocks_enriched)} 只股票 · 自选基准日 {selection_date or "--"} · 基于日K识别横盘突破启动</div>
  <div class="meta-row">
    <span class="meta-chip">数据构建 {web_build_at}</span>
    <span class="meta-chip">数据交易日 {data_trade_date}</span>
  </div>
  <div class="navlinks">
    <a href="/index.html">总导航</a>
    <a href="/news.html">最新资讯</a>
  </div>
  <div class="menu-tabs">
    <button class="menu-tab active" type="button" data-section-tab="overview" onclick="setActiveSection('overview')">总览</button>
    <button class="menu-tab" type="button" data-section-tab="signals" onclick="setActiveSection('signals')">强信号</button>
    <button class="menu-tab" type="button" data-section-tab="snapshots" onclick="setActiveSection('snapshots')">快照</button>
    <button class="menu-tab" type="button" data-section-tab="table" onclick="setActiveSection('table')">股票池</button>
    <button class="menu-tab" type="button" data-section-tab="ops" onclick="setActiveSection('ops')">运维</button>
  </div>
  <div class="stats">
    <div class="stat-item"><div class="num">{f'{avg_chg:+.2f}%' if avg_chg is not None else '--'}</div><div class="label">最新平均涨跌幅</div></div>
    <div class="stat-item"><div class="num">{f'{avg_since_gain:+.2f}%' if avg_since_gain is not None else '--'}</div><div class="label">自选以来平均涨幅</div></div>
    <div class="stat-item"><div class="num up">{up}</div><div class="label">今日上涨</div></div>
    <div class="stat-item"><div class="num down">{down}</div><div class="label">今日下跌</div></div>
    <div class="stat-item"><div class="num">{flat}</div><div class="label">今日平盘</div></div>
    <div class="stat-item"><div class="num up">{zt}</div><div class="label">涨停 ≥ 10%</div></div>
    <div class="stat-item"><div class="num" style="color:#f5222d">{len(startup_alerts)}</div><div class="label">启动信号</div></div>
    <div class="stat-item"><div class="num" style="color:#fa8c16">{len(startup_sa_alerts)}</div><div class="label">S/A提醒</div></div>
  </div>
</div>

<section id="section-overview" class="section-panel active">
  <div class="overview-grid">
    <div class="overview-stack">
      <div class="grade-strip">
        <div id="card-grade_sa" class="grade-box clickable" onclick="selectOverviewSignal('grade_sa')"><div class="k">S/A启动</div><div id="count-grade_sa" class="v">{len(startup_sa_alerts)}</div></div>
        <div id="card-grade_s" class="grade-box s clickable" onclick="selectOverviewSignal('grade_s')"><div class="k">S级启动</div><div id="count-grade_s" class="v">{s_count}</div></div>
        <div id="card-grade_a" class="grade-box a clickable" onclick="selectOverviewSignal('grade_a')"><div class="k">A级启动</div><div id="count-grade_a" class="v">{a_count}</div></div>
        <div id="card-grade_b" class="grade-box b clickable" onclick="selectOverviewSignal('grade_b')"><div class="k">B级异动</div><div id="count-grade_b" class="v">{b_count}</div></div>
        <div id="card-recent_startup" class="grade-box r clickable" onclick="selectOverviewSignal('recent_startup')"><div class="k">近3天首次启动</div><div id="count-recent_startup" class="v">{len(recent_startups)}</div></div>
        <div id="card-first_startup" class="grade-box clickable" onclick="selectOverviewSignal('first_startup')"><div class="k">首次启动</div><div id="count-first_startup" class="v">{first_count}</div></div>
        <div id="card-second_startup" class="grade-box clickable" onclick="selectOverviewSignal('second_startup')"><div class="k">二次启动</div><div id="count-second_startup" class="v">{second_count}</div></div>
        <div id="card-acceleration" class="grade-box clickable" onclick="selectOverviewSignal('acceleration')"><div class="k">加速段</div><div id="count-acceleration" class="v">{accelerate_count}</div></div>
        <div id="card-focus" class="grade-box clickable" onclick="selectOverviewSignal('focus')"><div class="k">优先候选</div><div id="count-focus" class="v">{focus_count}</div></div>
        <div id="card-mainline_leader" class="grade-box clickable" onclick="selectOverviewSignal('mainline_leader')"><div class="k">主线前排</div><div id="count-mainline_leader" class="v">{mainline_leader_count}</div></div>
        <div id="card-dragon" class="grade-box clickable" onclick="selectOverviewSignal('dragon')"><div class="k">龙头候选</div><div id="count-dragon" class="v">{dragon_count}</div></div>
        <div id="card-bull" class="grade-box clickable" onclick="selectOverviewSignal('bull')"><div class="k">牛股候选</div><div id="count-bull" class="v">{bull_count}</div></div>
        <div id="card-bull_0915" class="grade-box clickable" onclick="selectOverviewSignal('bull_0915')"><div class="k">09:15牛股</div><div id="count-bull_0915" class="v">{bull_0915_count}</div></div>
        <div id="card-bull_0931" class="grade-box clickable" onclick="selectOverviewSignal('bull_0931')"><div class="k">09:31牛股</div><div id="count-bull_0931" class="v">{bull_0931_count}</div></div>
        <div id="card-bull_1000" class="grade-box clickable" onclick="selectOverviewSignal('bull_1000')"><div class="k">10:00牛股</div><div id="count-bull_1000" class="v">{bull_1000_count}</div></div>
        <div id="card-confirmed_1000" class="grade-box clickable" onclick="selectOverviewSignal('confirmed_1000')"><div class="k">10点确认</div><div id="count-confirmed_1000" class="v">{len(latest_confirmed_items)}</div></div>
        <div id="card-failed" class="grade-box clickable" onclick="selectOverviewSignal('failed')"><div class="k">回落风险</div><div id="count-failed" class="v">{failed_count}</div></div>
        <div id="card-absorb" class="grade-box clickable" onclick="selectOverviewSignal('absorb')"><div class="k">主力吸筹</div><div id="count-absorb" class="v">{absorb_count}</div></div>
        <div id="card-pressure" class="grade-box clickable" onclick="selectOverviewSignal('pressure')"><div class="k">主力打压</div><div id="count-pressure" class="v">{pressure_count}</div></div>
        <div id="card-distribute" class="grade-box clickable" onclick="selectOverviewSignal('distribute')"><div class="k">主力出货</div><div id="count-distribute" class="v">{distribution_count}</div></div>
        <div id="card-risk_high" class="grade-box clickable" onclick="selectOverviewSignal('risk_high')"><div class="k">高风险</div><div id="count-risk_high" class="v">{high_risk_count}</div></div>
      </div>
      <div class="pool-strip">
        <div id="pool-card-historical" class="pool-box active" onclick="selectOverviewPool('historical')">
          <div class="k">历史选出</div>
          <div id="pool-count-historical" class="v">{len([item for item in stocks_enriched if item['pool_group']=='historical'])}</div>
          <div class="d">以前已入池，今天继续跟踪</div>
        </div>
        <div id="pool-card-today_new" class="pool-box" onclick="selectOverviewPool('today_new')">
          <div class="k">今日新增</div>
          <div id="pool-count-today_new" class="v">{len([item for item in stocks_enriched if item['pool_group']=='today_new'])}</div>
          <div class="d">当天首次入池的新票</div>
        </div>
      </div>
      <div class="section-band">
        <h2>热点板块</h2>
        <div class="sub">用板块异动前排做代理，优先把当天有承接、有辨识度的方向拎出来。</div>
        <div id="stageFocusBoard" class="stage-focus-grid" style="margin:0 0 14px"></div>
        <div class="board-list" style="margin-top:12px">
          {''.join(f'<div class="board-item"><div class="n">{item.get("name","--")}</div><div class="m">涨跌 {item.get("chg",0):+.2f}% · 异动 {item.get("count",0)} · 前排 {item.get("lead_code","--")}</div></div>' for item in board_preview) or '<div class="board-item"><div class="n">暂无热点数据</div></div>'}
        </div>
      </div>
      <div class="section-band">
        <h2>主线行业</h2>
        <div class="sub">把个股所在行业和当日行业强度结合，尽量把走在主方向里的票往前顶。</div>
        <div class="board-list" style="margin-top:12px">
          {''.join(f'<div class="board-item"><div class="n">{item.get("name","--")}</div><div class="m">热度 {item.get("score",0)} · 涨跌 {item.get("chg",0):+.2f}% · 领涨 {item.get("lead_name","--")} {item.get("lead_chg",0):+.2f}%</div></div>' for item in industry_preview) or '<div class="board-item"><div class="n">暂无行业数据</div></div>'}
        </div>
      </div>
    </div>
    <div class="overview-detail-panel">
      <h2 id="overviewDetailTitle">总览聚焦</h2>
      <div id="overviewDetailMeta" class="overview-detail-meta">点左侧统计块，这里就显示对应股票内容。</div>
      <div id="overviewDetailCount" class="overview-detail-count">--</div>
      <div id="overviewDetailList" class="overview-detail-list"></div>
      <div class="quick-actions" style="margin-top:14px">
        <button class="action-btn" type="button" onclick="setActiveSection('snapshots')">看早盘快照</button>
        <button class="action-btn" type="button" onclick="setActiveSection('signals')">看强信号</button>
        <button class="action-btn" type="button" onclick="setActiveSection('table')">看股票池</button>
      </div>
    </div>
  </div>
  <div id="mobileOverviewModal" class="mobile-overview-modal" aria-hidden="true">
    <div class="mobile-overview-sheet">
      <div class="mobile-overview-handle"></div>
      <div class="mobile-overview-head">
        <div>
          <h3 id="mobileOverviewTitle">统计详情</h3>
          <div id="mobileOverviewMeta" class="mobile-overview-summary">点统计块后，这里展示对应股票。</div>
        </div>
        <button class="mobile-overview-close" type="button" aria-label="关闭" onclick="closeMobileOverviewModal()">×</button>
      </div>
      <div id="mobileOverviewCount" class="overview-detail-count" style="margin-bottom:12px">--</div>
      <div id="mobileOverviewList" class="mobile-overview-list"></div>
      <div class="mobile-overview-actions">
        <a id="mobileOverviewTableLink" href="/panel.html#table">查看全部</a>
        <button class="ghost" type="button" onclick="closeMobileOverviewModal()">收起</button>
      </div>
    </div>
  </div>
  <div id="stockKlineModal" class="stock-kline-modal" aria-hidden="true" onclick="if(event.target === this) closeStockKlineModal()">
    <div class="stock-kline-sheet">
      <div class="stock-kline-head">
        <div>
          <div id="stockKlineTitle" class="stock-kline-title">K线预览</div>
          <div id="stockKlineMeta" class="stock-kline-meta"></div>
        </div>
        <button class="stock-kline-close" type="button" aria-label="关闭" onclick="closeStockKlineModal()">×</button>
      </div>
      <div id="stockKlineBadges"></div>
      <div id="stockKlineChart" class="stock-kline-chart"><span style="color:#667085">正在加载 K 线...</span></div>
      <div id="stockKlineSummary" class="stock-kline-meta" style="margin-top:10px"></div>
    </div>
  </div>
  <div id="mobileStockDetailModal" class="mobile-stock-detail-modal" aria-hidden="true" onclick="if(event.target === this) closeMobileStockDetail()">
    <div id="mobileStockDetailSheet" class="mobile-stock-detail-sheet">
      <div class="mobile-stock-detail-handle"></div>
      <div class="mobile-stock-detail-head">
        <div class="mobile-stock-detail-top">
          <div>
            <div id="mobileStockDetailTitle" class="mobile-stock-detail-name">股票详情</div>
            <div id="mobileStockDetailMeta" class="mobile-stock-detail-meta"></div>
          </div>
          <div class="mobile-stock-detail-price">
            <div id="mobileStockDetailPrice" class="p">--</div>
            <div id="mobileStockDetailChg" class="mobile-stock-detail-meta">--</div>
          </div>
        </div>
        <div class="mobile-stock-detail-actions">
          <button type="button" onclick="openStockKlineModal(window.mobileStockDetailCode)">K线预览</button>
          <button id="mobileStockDetailWideBtn" class="wide" type="button" onclick="toggleMobileStockDetailWide()">横屏查看</button>
          <button class="close" type="button" onclick="closeMobileStockDetail()">关闭</button>
        </div>
      </div>
      <div id="mobileStockDetailBody" class="mobile-stock-detail-body"></div>
    </div>
  </div>
</section>

<section id="section-signals" class="section-panel">
  <div class="section-band">
    <h2>强信号</h2>
    <div class="sub">这里集中看横盘突破、放量上涨、首次启动、二次启动和加速段。</div>
  </div>
  <div id="signalBoard"></div>
</section>

<section id="section-snapshots" class="section-panel">
  <div class="section-band">
    <h2>盘前 / 开盘快照</h2>
        <div class="sub">按日期回看 09:15 / 09:20 / 09:25 竞价、09:31 开盘确认、09:35 持续转强、10:00 承接确认、14:30 / 14:45 午后观察，以及 15:05 收盘复核。</div>
  </div>
  <div id="snapshotBoard"></div>
</section>

<section id="section-table" class="section-panel">
<div class="mobile-table-toolbar">
  <div class="left">
    <div class="title">股票池</div>
    <div id="mobileTableMeta" class="meta">手机端默认只显示核心列，筛选条件收进抽屉里。</div>
  </div>
  <div class="actions">
    <button class="mini-btn" type="button" onclick="toggleMobileColumnsMode()"><span id="mobileColumnsModeText">核心列</span></button>
    <button class="mini-btn primary" type="button" onclick="openMobileFilterDrawer()">筛选</button>
  </div>
</div>
<div class="toolbar">
  <input type="text" id="search" placeholder="Search code or name..." onkeydown="if(event.key==='Enter') applyTableFilters()">
  <select id="viewDate">
    <option value="all">全部日期</option>
    {''.join(f'<option value="{date}" {"selected" if date == latest_date else ""}>{date}</option>' for date in reversed(all_dates))}
  </select>
  <select id="sortBy">
    <option value="all">全部</option>
    <option value="bull_score">按牛股候选</option>
    <option value="leader_score">按龙头强度</option>
    <option value="risk_score">按风险评分</option>
    <option value="priority_score">按综合强度</option>
    <option value="signal_score">按启动强度</option>
    <option value="since_gain">按自选以来涨幅</option>
    <option value="chg">按最新涨跌幅</option>
    <option value="price">按最新价</option>
    <option value="name">按名称</option>
    <option value="code">按代码</option>
  </select>
  <select id="sortDir">
    <option value="desc">降序</option>
    <option value="asc">升序</option>
  </select>
  <select id="filterSignal">
    <option value="all">全部</option>
    <option value="bull">只看牛股候选</option>
    <option value="bull_0915">只看09:15牛股</option>
    <option value="bull_0931">只看09:31牛股</option>
    <option value="bull_1000">只看10:00牛股</option>
    <option value="risk_high">只看高风险</option>
    <option value="absorb">只看主力吸筹</option>
    <option value="pressure">只看主力打压</option>
    <option value="distribute">只看主力出货</option>
    <option value="dragon">只看龙头候选</option>
    <option value="mainline_leader">只看主线前排</option>
    <option value="confirmed_1000">只看10点确认</option>
    <option value="failed">只看回落风险</option>
    <option value="focus">只看优先候选</option>
    <option value="startup">只看启动信号</option>
    <option value="recent_startup">只看近3天首次启动</option>
    <option value="first_startup">只看首次启动</option>
    <option value="second_startup">只看二次启动</option>
    <option value="acceleration">只看加速段</option>
    <option value="signal">只看有信号</option>
    <option value="breakout">只看突破压力</option>
    <option value="volume">只看放量上涨</option>
    <option value="zt">只看涨停</option>
  </select>
  <select id="filterGrade">
    <option value="all">全部等级</option>
    <option value="grade_sa">S/A启动</option>
    <option value="grade_s">S级启动</option>
    <option value="grade_a">A级启动</option>
    <option value="grade_b">B级异动</option>
  </select>
  <select id="filterPool">
    <option value="all">全部池子</option>
    <option value="historical">只看历史选出</option>
    <option value="today_new">只看今日新增</option>
  </select>
  <select id="filterBullStage">
    <option value="all">牛股筛选：全部</option>
    <option value="bull">牛股候选</option>
    <option value="bull_0915">09:15牛股</option>
    <option value="bull_0931">09:31牛股</option>
    <option value="bull_1000">10:00牛股</option>
  </select>
  <button class="action-btn query-btn" type="button" onclick="applyTableFilters()">Apply</button>
  <button id="manualPreAuctionBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('preopen_0915')">手动 09:15</button>
  <button id="manualPreAuction2Btn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('preopen_0920')">手动 09:20</button>
  <button id="manualPreopenBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('preopen_0925')">手动 09:25</button>
  <button id="manualOpenBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('open_0931')">手动 09:31</button>
  <button id="manualFollowBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('open_0935')">手动 09:35</button>
  <button id="manualConfirmBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('open_1000')">手动 10:00</button>
  <button id="manualPmBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('pm_1430')">手动 14:30</button>
  <button id="manualPmReviewBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('pm_1445')">手动 14:45</button>
  <button id="manualCloseReviewBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('close_1505')">手动 15:05</button>
  <button id="manualUpdateBtn" class="action-btn update-action-btn" data-admin-only onclick="triggerManualUpdate('manual_intraday')">手动盘中更新</button>
  <span id="updateStatusText" class="status-text" data-admin-only>状态：等待查询</span>
  <span class="count">显示 <strong id="showCount">0</strong> 只</span>
</div>

<div class="sub" style="margin:0 0 10px 2px">股票池列较多，手机和平板可左右滑动查看全部列。</div>
<div id="mobileStockList" class="mobile-stock-list"></div>
<div id="mobileFilterDrawer" class="mobile-filter-drawer" aria-hidden="true">
  <div class="mobile-filter-sheet">
    <div class="mobile-filter-handle"></div>
    <div class="mobile-filter-head">
      <div>
        <h3>股票池筛选</h3>
        <div class="sub">日期、信号、等级和排序都放到这里，手机上只保留最顺手的入口。</div>
      </div>
      <button class="mobile-filter-close" type="button" aria-label="关闭" onclick="closeMobileFilterDrawer()">×</button>
    </div>
    <div class="mobile-filter-grid">
      <div class="field"><label for="mobileSearch">搜索代码或名称</label><input type="text" id="mobileSearch" placeholder="Search code or name..."></div>
      <div class="field"><label for="mobileViewDate">日期</label><select id="mobileViewDate"><option value="all">全部日期</option>{''.join(f'<option value="{date}" {"selected" if date == latest_date else ""}>{date}</option>' for date in reversed(all_dates))}</select></div>
      <div class="field"><label for="mobileSortBy">排序字段</label><select id="mobileSortBy"><option value="bull_score">按牛股候选</option><option value="leader_score">按龙头强度</option><option value="risk_score">按风险评分</option><option value="priority_score">按综合强度</option><option value="signal_score">按启动强度</option><option value="since_gain">按自选以来涨幅</option><option value="chg">按最新涨跌幅</option><option value="price">按最新价</option><option value="name">按名称</option><option value="code">按代码</option></select></div>
      <div class="field"><label for="mobileSortDir">排序方向</label><select id="mobileSortDir"><option value="desc">倒序</option><option value="asc">正序</option></select></div>
      <div class="field"><label for="mobileFilterSignal">&#20449;&#21495;&#31579;&#36873;</label><select id="mobileFilterSignal"><option value="all">&#20840;&#37096;</option><option value="risk_high">&#39640;&#39118;&#38505;</option><option value="absorb">&#20027;&#21147;&#21560;&#31609;</option><option value="pressure">&#19978;&#26041;&#21387;&#21147;</option><option value="distribute">&#20027;&#21147;&#27966;&#21457;</option><option value="dragon">&#40857;&#22836;&#20505;&#36873;</option><option value="mainline_leader">&#20027;&#32447;&#21069;&#25490;</option><option value="confirmed_1000">10&#28857;&#30830;&#35748;</option><option value="failed">&#20914;&#39640;&#22833;&#36133;</option><option value="focus">&#20248;&#20808;&#20505;&#36873;</option><option value="startup">&#21551;&#21160;&#20449;&#21495;</option><option value="recent_startup">&#36817;3&#26085;&#39318;&#27425;&#21551;&#21160;</option><option value="first_startup">&#39318;&#27425;&#21551;&#21160;</option><option value="second_startup">&#20108;&#27425;&#21551;&#21160;</option><option value="acceleration">&#21152;&#36895;&#27573;</option><option value="signal">&#24378;&#20449;&#21495;</option><option value="breakout">&#31361;&#30772;&#24179;&#21488;</option><option value="volume">&#25918;&#37327;&#31361;&#30772;</option><option value="zt">&#28072;&#20572;</option></select></div>
      <div class="field"><label for="mobileFilterGrade">&#21551;&#21160;&#32423;&#21035;</label><select id="mobileFilterGrade"><option value="all">&#20840;&#37096;&#32423;&#21035;</option><option value="grade_sa">S/A&#32423;</option><option value="grade_s">S&#32423;</option><option value="grade_a">A&#32423;</option><option value="grade_b">B&#32423;</option></select></div>
      <div class="field"><label for="mobileFilterPool">&#27744;&#23376;&#26469;&#28304;</label><select id="mobileFilterPool"><option value="all">&#20840;&#37096;&#27744;&#23376;</option><option value="historical">&#21382;&#21490;&#36873;&#20986;</option><option value="today_new">&#20170;&#26085;&#26032;&#22686;</option></select></div>
      <div class="field"><label for="mobileFilterBullStage">&#29275;&#32929;&#38454;&#27573;</label><select id="mobileFilterBullStage"><option value="all">&#20840;&#37096;</option><option value="bull">&#29275;&#32929;&#20505;&#36873;</option><option value="bull_0915">09:15&#29275;&#32929;</option><option value="bull_0931">09:31&#29275;&#32929;</option><option value="bull_1000">10:00&#29275;&#32929;</option></select></div>
    <div class="mobile-filter-actions">
      <button class="primary" type="button" onclick="applyMobileFilters()">查询</button>
      <button class="ghost" type="button" onclick="resetMobileFilters()">重置</button>
      <button class="warn" type="button" onclick="closeMobileFilterDrawer()">收起</button>
    </div>
  </div>
</div>
<div class="table-wrap" style="max-height:75vh;overflow:auto">
<table id="stockTable">
  <thead>
    <tr>
      <th class="col-index">#</th>
      <th class="col-code sortable" onclick="setSort('code')">代码 <span id="sort-code"></span></th>
      <th class="col-name sortable" onclick="setSort('name')">名称 <span id="sort-name"></span></th>
      <th class="col-start-date sortable" onclick="setSort('start_date')">自选日期 <span id="sort-start_date"></span></th>
      <th class="col-start-price sortable" onclick="setSort('start_price')">自选日价格 <span id="sort-start_price"></span></th>
      <th class="col-price sortable" onclick="setSort('price')">最新价 <span id="sort-price"></span></th>
      <th class="col-chg sortable" onclick="setSort('chg')">今日涨跌幅 <span id="sort-chg"></span></th>
      <th class="col-since sortable" onclick="setSort('since_gain')">自选以来涨幅 <span id="sort-since_gain"></span></th>
      <th class="col-kline">近30日K线</th>
      <th class="col-trend">涨跌幅趋势</th>
      <th class="col-bull sortable" onclick="setSort('bull_score')">牛股 <span id="sort-bull_score"></span></th>
      <th class="col-strength sortable" onclick="setSort('leader_score')">强度 <span id="sort-leader_score"></span></th>
      <th class="col-signal">信号提示</th>
    </tr>
  </thead>
  <tbody id="tbody"></tbody>
</table>
</div>
</section>

<section id="section-ops" class="section-panel" data-admin-only>
  <div class="ops-grid">
    <div class="section-band">
      <h2>手动更新</h2>
      <div class="sub">这里适合盘前自检、盘中补抓和服务器状态检查。</div>
      <div class="quick-actions">
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('preopen_0915')">立即更新 09:15</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('preopen_0920')">立即更新 09:20</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('preopen_0925')">立即更新 09:25</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('open_0931')">立即更新 09:31</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('open_0935')">立即更新 09:35</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('open_1000')">立即更新 10:00</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('pm_1430')">立即更新 14:30</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('pm_1445')">立即更新 14:45</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('close_1505')">立即更新 15:05</button>
        <button class="action-btn update-action-btn" type="button" onclick="triggerManualUpdate('manual_intraday')">立即更新盘中</button>
      </div>
      <div id="opsUpdateStatusText" class="status-text" style="margin-top:14px">状态：等待查询</div>
    </div>
    <div class="section-band">
      <h2>任务日志</h2>
      <div class="sub">显示最近一次手动更新或自动更新的输出摘要，方便快速定位问题。</div>
      <div id="updateLog" class="log-box">等待任务日志...</div>
    </div>
  </div>
</section>

<nav class="mobile-bottom-nav" aria-label="移动端主导航">
  <a href="/index.html">首页</a>
  <button class="active" type="button" data-section-bottom="overview" onclick="setActiveSection('overview')">总览</button>
  <button type="button" data-section-bottom="signals" onclick="setActiveSection('signals')">强信号</button>
  <button type="button" data-section-bottom="snapshots" onclick="setActiveSection('snapshots')">快照</button>
  <button type="button" data-section-bottom="table" onclick="setActiveSection('table')">股票池</button>
  <a class="news-link" href="/news.html">资讯</a>
</nav>

<div class="footer">
  固定名单：{selection_date or "--"} 建立 · 页面日期：{latest_date or "--"} · 启动逻辑：近8到20日横盘收敛，突破日放量、阳线实体清晰、收盘站稳平台高点
</div>

<script>
async function applyRoleGate() {{
  try {{
    const resp = await fetch('/api/auth/me', {{ cache: 'no-store', credentials: 'include' }});
    const data = await resp.json();
    if (data && data.user && data.user.is_admin) {{
      document.documentElement.classList.add('mx-admin');
    }}
  }} catch (err) {{}}
}}
applyRoleGate();

const allDates = {dates_json};
let dateViews = {{}};
let trends = {{}};
let miniKlines = {{}};
let alerts = [];
let snapshotViews = {{}};
let stageFocusViews = {{}};
const panelDataState = {{ coreLoaded: false, allDatesLoaded: false, trendsLoaded: false, snapshotsLoadedDates: new Set(), detailKlines: {{}}, detailKlinePending: new Set(), coreRequests: new Map(), snapshotRequests: new Map() }};
const sortKeys = ['code', 'name', 'start_date', 'start_price', 'price', 'chg', 'since_gain', 'bull_score', 'leader_score', 'priority_score', 'risk_score', 'signal_score', 'signal_phase_rank'];
const tableState = {{ search: '', viewDate: '', sortBy: 'all', sortDir: 'desc', filterSignal: 'all', filterGrade: 'all', filterPool: 'all', filterBullStage: 'all', mobileColumns: 'list' }};
const panelAutoRefreshState = {{ initialized: false, lastFinished: '', reloading: false }};
let overviewDetailMode = 'signal';
let overviewDetailKey = 'grade_sa';
let overviewExplicitSelection = false;
const ALL_DATES_VALUE = 'all';
const SIGNAL_PHASE_FIRST = '首次启动';
const SIGNAL_PHASE_SECOND = '二次启动';
const SIGNAL_PHASE_ACCEL = '加速段';
const SIGNAL_TAG_STARTUP = '启动信号';
const SIGNAL_TAG_BREAKOUT = '突破压力';
const SIGNAL_TAG_VOLUME = '放量上涨';
const PRIORITY_FOCUS = '优先';
const PRIORITY_KEY = '重点';
const PRIORITY_WATCH = '跟踪';
const LEADER_DRAGON = '龙头观察';
const DEFAULT_OVERVIEW_PREVIEW_LIMIT = 2;
const ACTIVE_OVERVIEW_PREVIEW_LIMIT = 8;
const defaultOverviewPreviewConfigs = [
  {{ mode: 'signal', key: 'grade_sa', previewMeta: '先看最值得优先盯的启动。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'grade_s', previewMeta: '强度最高的一档启动。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'grade_a', previewMeta: '次强启动，重点看承接。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'recent_startup', previewMeta: '最近几天刚转强的新面孔。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'bull', previewMeta: '主线、承接和强度同时在线的候选。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'bull_0931', previewMeta: '开盘后最先确认的一批牛股。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'bull_1000', previewMeta: '10点前仍然站得住的确认牛股。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'dragon', previewMeta: '辨识度和带动性更强的候选。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'signal', key: 'risk_high', previewMeta: '先把容易被套的高风险票挑出来。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }},
  {{ mode: 'pool', key: 'today_new', previewMeta: '今天新进入监控池的票。', limit: DEFAULT_OVERVIEW_PREVIEW_LIMIT }}
];

async function fetchJson(url) {{
  const resp = await fetch(url, {{ cache: 'no-store' }});
  if (!resp.ok) throw new Error(`request failed: ${{resp.status}}`);
  return resp.json();
}}

async function loadPanelCoreData(date = '', includeTrends = false) {{
  const targetDate = date || (allDates[allDates.length - 1] || '');
  const isAllDates = targetDate === ALL_DATES_VALUE;
  const hasView = isAllDates ? panelDataState.allDatesLoaded : !!dateViews[targetDate];
  const needsTrends = includeTrends && !panelDataState.trendsLoaded;
  if (panelDataState.coreLoaded && hasView && !needsTrends) return;
  const requestKey = `${{isAllDates ? ALL_DATES_VALUE : targetDate}}::${{includeTrends ? 'trends' : 'core'}}`;
  if (panelDataState.coreRequests.has(requestKey)) {{
    return panelDataState.coreRequests.get(requestKey);
  }}
  const params = new URLSearchParams({{ date: isAllDates ? 'all' : targetDate }});
  if (includeTrends) params.set('include_trends', '1');
  const request = (async () => {{
    const payload = await fetchJson(`/api/panel-core-data?${{params.toString()}}`);
    if (payload.trends) {{
      trends = payload.trends || trends || {{}};
      panelDataState.trendsLoaded = true;
    }}
    if (payload.miniKlines) {{
      miniKlines = payload.miniKlines || miniKlines || {{}};
    }}
    alerts = payload.alerts || alerts || [];
    stageFocusViews = payload.stageFocusViews || stageFocusViews || {{}};
    if (Array.isArray(payload.allDates) && payload.allDates.length) {{
      while (allDates.length) allDates.pop();
      payload.allDates.forEach(item => allDates.push(item));
    }}
    if (isAllDates) {{
      dateViews = payload.dateViews || {{}};
      panelDataState.allDatesLoaded = true;
    }} else if (payload.date && payload.view) {{
      dateViews[payload.date] = payload.view;
    }}
    panelDataState.coreLoaded = true;
  }})().finally(() => {{
    panelDataState.coreRequests.delete(requestKey);
  }});
  panelDataState.coreRequests.set(requestKey, request);
  return request;
}}

async function loadSnapshotsForDate(date) {{
  const key = date || (allDates[allDates.length - 1] || '');
  if (!key || panelDataState.snapshotsLoadedDates.has(key)) return;
  if (panelDataState.snapshotRequests.has(key)) {{
    return panelDataState.snapshotRequests.get(key);
  }}
  const request = (async () => {{
    const payload = await fetchJson(`/api/panel-snapshots?date=${{encodeURIComponent(key)}}`);
    snapshotViews[key] = payload.snapshots || {{}};
    panelDataState.snapshotsLoadedDates.add(key);
  }})().finally(() => {{
    panelDataState.snapshotRequests.delete(key);
  }});
  panelDataState.snapshotRequests.set(key, request);
  return request;
}}

async function ensureDetailKlineLoaded(code) {{
  if (!code || panelDataState.detailKlines[code] || panelDataState.detailKlinePending.has(code)) return;
  panelDataState.detailKlinePending.add(code);
  const chartEl = document.getElementById(`detail-chart-${{code}}`);
  if (chartEl) chartEl.innerHTML = '<span style="color:#667085">正在加载 K 线...</span>';
  try {{
    const payload = await fetchJson(`/api/panel-detail-kline?code=${{encodeURIComponent(code)}}`);
    panelDataState.detailKlines[code] = payload.bars || [];
  }} catch (err) {{
    panelDataState.detailKlines[code] = [];
  }} finally {{
    panelDataState.detailKlinePending.delete(code);
    renderDetailChartInto(code);
  }}
}}

function getSelectedDate() {{
  return tableState.viewDate || (allDates[allDates.length - 1] || '');
}}

function isAllDatesSelected() {{
  return getSelectedDate() === ALL_DATES_VALUE;
}}

function buildAggregateView() {{
  const merged = new Map();
  allDates.forEach(date => {{
    const view = dateViews[date] || {{}};
    (view.all || []).forEach(item => {{
      merged.set(item.code, {{ ...item, _view_date: date }});
    }});
  }});
  const rankByDate = new Map(allDates.map((date, index) => [date, index]));
  const all = Array.from(merged.values());
  all.sort((a, b) => {{
    const rankA = rankByDate.get(a._view_date || '') ?? -1;
    const rankB = rankByDate.get(b._view_date || '') ?? -1;
    return rankB - rankA
      || (b.priority_score || 0) - (a.priority_score || 0)
      || (b.signal_phase_rank || 0) - (a.signal_phase_rank || 0)
      || (b.signal_score || 0) - (a.signal_score || 0)
      || (b.chg || 0) - (a.chg || 0);
  }});
  return {{
    all,
    historical: all.filter(item => item.pool_group === 'historical'),
    today_new: all.filter(item => item.pool_group === 'today_new'),
    alerts: all.filter(item => item.signal_score > 0).slice(0, 20),
  }};
}}

function getCurrentView() {{
  if (isAllDatesSelected()) return buildAggregateView();
  return dateViews[getSelectedDate()] || {{ all: [], historical: [], today_new: [], alerts: [] }};
}}

function getCurrentSnapshots() {{
  if (isAllDatesSelected()) return snapshotViews[allDates[allDates.length - 1]] || {{}};
  return snapshotViews[getSelectedDate()] || {{}};
}}

function getCurrentStageFocus() {{
  if (isAllDatesSelected()) return stageFocusViews[allDates[allDates.length - 1]] || {{}};
  return stageFocusViews[getSelectedDate()] || stageFocusViews[allDates[allDates.length - 1]] || {{}};
}}

function getCurrentStocks() {{
  return getCurrentView().all || [];
}}

async function ensureCurrentDateViewLoaded() {{
  const selected = getSelectedDate();
  if (selected === ALL_DATES_VALUE) {{
    await loadPanelCoreData(ALL_DATES_VALUE, false);
    return;
  }}
  if (!dateViews[selected]) {{
    await loadPanelCoreData(selected);
  }}
}}

async function ensureTableDataReady() {{
  const selected = getSelectedDate();
  if (selected === ALL_DATES_VALUE) {{
    await loadPanelCoreData(ALL_DATES_VALUE, false);
    return;
  }}
  await loadPanelCoreData(selected, false);
}}

function getActiveSection() {{
  const activePanel = document.querySelector('.section-panel.active');
  if (!activePanel) return 'overview';
  return activePanel.id.replace('section-', '');
}}

function getOverviewSelection(stocks, mode = overviewDetailMode, key = overviewDetailKey) {{
  if (mode === 'pool') {{
    if (key === 'historical') {{
      return {{ title: '历史选出', meta: '以前已入池，今天继续跟踪。', items: stocks.filter(s => s.pool_group === 'historical') }};
    }}
    if (key === 'today_new') {{
      return {{ title: '今日新增', meta: '当天首次进入监控池的新票。', items: stocks.filter(s => s.pool_group === 'today_new') }};
    }}
  }}

  const signalMap = {{
    grade_sa: {{ title: 'S/A启动', meta: '当前级别最高、最值得优先盯的启动票。', items: stocks.filter(s => ['S', 'A'].includes(s.signal_grade)) }},
    grade_s: {{ title: 'S级启动', meta: '强度最高，优先看承接与延续。', items: stocks.filter(s => s.signal_grade === 'S') }},
    grade_a: {{ title: 'A级启动', meta: '次强启动，重点看次日是否继续放量。', items: stocks.filter(s => s.signal_grade === 'A') }},
    grade_b: {{ title: 'B级异动', meta: '有异动但还需要进一步确认。', items: stocks.filter(s => s.signal_grade === 'B') }},
    recent_startup: {{ title: '近3天首次启动', meta: '最近几天刚走出来的新票。', items: stocks.filter(s => s.is_recent_startup) }},
    first_startup: {{ title: '首次启动', meta: '第一次被系统识别为启动信号。', items: stocks.filter(s => s.signal_phase === SIGNAL_PHASE_FIRST) }},
    second_startup: {{ title: '二次启动', meta: '经历回踩后再次启动，要求承接更强。', items: stocks.filter(s => s.signal_phase === SIGNAL_PHASE_SECOND) }},
    acceleration: {{ title: '加速段', meta: '启动后继续加强，进入加速推进。', items: stocks.filter(s => s.signal_phase === SIGNAL_PHASE_ACCEL) }},
    focus: {{ title: '优先候选', meta: '综合强度、承接和位置后优先盯。', items: stocks.filter(s => s.is_focus_candidate) }},
    mainline_leader: {{ title: '主线前排', meta: '站在当天主线方向前排的票。', items: stocks.filter(s => s.is_mainline_leader) }},
    bull: {{ title: '牛股候选', meta: '主线、强度、承接和风险平衡后最像前排强票。', items: stocks.filter(s => s.is_bull_candidate) }},
    bull_0915: {{ title: '09:15牛股', meta: '竞价阶段先跳出来的预选强票。', items: stocks.filter(s => s.bull_0915) }},
    bull_0931: {{ title: '09:31牛股', meta: '开盘后继续走强的前排票。', items: stocks.filter(s => s.bull_0931) }},
    bull_1000: {{ title: '10:00牛股', meta: '承接确认后仍站在前排的票。', items: stocks.filter(s => s.bull_1000) }},
    dragon: {{ title: '龙头候选', meta: '辨识度更高、带动性更强。', items: stocks.filter(s => s.is_dragon_candidate) }},
    confirmed_1000: {{ title: '10点确认', meta: '09:35 之后仍保持强势的确认票。', items: stocks.filter(s => s.is_confirmed_1000) }},
    failed: {{ title: '回落风险', meta: '冲高回落或承接转弱，需要谨慎。', items: stocks.filter(s => s.is_failed_leader) }},
    absorb: {{ title: '主力吸筹', meta: '更像低位承接、吸筹收集的形态。', items: stocks.filter(s => s.main_force_action_code === 'absorb') }},
    pressure: {{ title: '主力打压', meta: '更像压盘洗筹，走势容易反复。', items: stocks.filter(s => s.main_force_action_code === 'pressure') }},
    distribute: {{ title: '主力出货', meta: '更像拉高派发，容易被套。', items: stocks.filter(s => s.main_force_action_code === 'distribute') }},
    risk_high: {{ title: '高风险', meta: '位置高、回落大或获利盘重，先回避。', items: stocks.filter(s => s.is_high_risk) }},
  }};
  return signalMap[key] || signalMap.grade_sa;
}}

function getOverviewPreviewGroups(stocks) {{
  const configs = defaultOverviewPreviewConfigs.slice();
  if (!configs.some(item => item.mode === overviewDetailMode && item.key === overviewDetailKey)) {{
    configs.unshift({{ mode: overviewDetailMode, key: overviewDetailKey, previewMeta: '当前点击的统计块会优先顶到最前，并展开更多股票。', limit: ACTIVE_OVERVIEW_PREVIEW_LIMIT }});
  }}

  return configs
    .map(config => {{
      const selection = getOverviewSelection(stocks, config.mode, config.key);
      const rankedItems = (selection.items || [])
        .slice()
        .sort((a, b) => (b.leader_score || b.priority_score || 0) - (a.leader_score || a.priority_score || 0));
      const active = config.mode === overviewDetailMode && config.key === overviewDetailKey;
      const limit = active ? ACTIVE_OVERVIEW_PREVIEW_LIMIT : (config.limit || DEFAULT_OVERVIEW_PREVIEW_LIMIT);
      return {{
        ...config,
        title: selection.title,
        meta: active
          ? `${{selection.meta}} 当前展示前 ${{Math.min(rankedItems.length, limit)}} 只。`
          : (config.previewMeta || selection.meta),
        total: rankedItems.length,
        items: rankedItems.slice(0, limit),
        active,
      }};
    }})
    .filter(group => group.total > 0 || group.active)
    .sort((a, b) => Number(b.active) - Number(a.active));
}}

function buildOverviewTableLink(mode, key) {{
  const params = new URLSearchParams();
  const date = getSelectedDate();
  if (date) params.set('date', date);
  if (mode === 'pool') {{
    params.set('pool', key);
  }} else {{
    if (key === 'grade_s') params.set('grade', 's');
    else if (key === 'grade_a') params.set('grade', 'a');
    else if (key === 'grade_b') params.set('grade', 'b');
    else if (key === 'grade_sa') params.set('grade', 'sa');
    else params.set('signal', key);
  }}
  const query = params.toString();
  return `/panel.html${{query ? `?${{query}}` : ''}}#table`;
}}

function isMobileViewport() {{
  return window.matchMedia('(max-width: 768px)').matches;
}}

function syncMobileFilterControls() {{
  const pairs = [
    ['search', 'mobileSearch'],
    ['viewDate', 'mobileViewDate'],
    ['sortBy', 'mobileSortBy'],
    ['sortDir', 'mobileSortDir'],
    ['filterSignal', 'mobileFilterSignal'],
    ['filterGrade', 'mobileFilterGrade'],
    ['filterPool', 'mobileFilterPool'],
    ['filterBullStage', 'mobileFilterBullStage'],
  ];
  pairs.forEach(([desktopId, mobileId]) => {{
    const desktop = document.getElementById(desktopId);
    const mobile = document.getElementById(mobileId);
    if (desktop && mobile) mobile.value = desktop.value;
  }});
}}

function openMobileFilterDrawer() {{
  if (!isMobileViewport()) return;
  const drawer = document.getElementById('mobileFilterDrawer');
  if (!drawer) return;
  syncMobileFilterControls();
  drawer.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
}}

function closeMobileFilterDrawer() {{
  const drawer = document.getElementById('mobileFilterDrawer');
  if (!drawer) return;
  drawer.classList.remove('open');
  drawer.setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';
}}

function applyMobileFilters() {{
  const pairs = [
    ['mobileSearch', 'search'],
    ['mobileViewDate', 'viewDate'],
    ['mobileSortBy', 'sortBy'],
    ['mobileSortDir', 'sortDir'],
    ['mobileFilterSignal', 'filterSignal'],
    ['mobileFilterGrade', 'filterGrade'],
    ['mobileFilterPool', 'filterPool'],
    ['mobileFilterBullStage', 'filterBullStage'],
  ];
  pairs.forEach(([mobileId, desktopId]) => {{
    const mobile = document.getElementById(mobileId);
    const desktop = document.getElementById(desktopId);
    if (mobile && desktop) desktop.value = mobile.value;
  }});
  closeMobileFilterDrawer();
  applyTableFilters();
}}

function resetMobileFilters() {{
  const defaults = {{
    mobileSearch: '',
    mobileViewDate: ALL_DATES_VALUE,
    mobileSortBy: 'all',
    mobileSortDir: 'desc',
    mobileFilterSignal: 'all',
    mobileFilterGrade: 'all',
    mobileFilterPool: 'all',
    mobileFilterBullStage: 'all',
  }};
  Object.entries(defaults).forEach(([id, value]) => {{
    const el = document.getElementById(id);
    if (el) el.value = value;
  }});
}}

function applyMobileColumnsMode() {{
  const core = tableState.mobileColumns !== 'all';
  document.body.classList.toggle('mobile-core-columns', core && isMobileViewport());
  document.body.classList.toggle('mobile-list-mode', core && isMobileViewport());
  const text = document.getElementById('mobileColumnsModeText');
  if (text) text.textContent = core ? '核心列' : '全部列';
  const meta = document.getElementById('mobileTableMeta');
  if (meta) meta.textContent = core
    ? '手机端默认只显示核心列，筛选条件收进抽屉里。'
    : '当前已展开全部列，左右滑动可以看完整表格。';
}}

function toggleMobileColumnsMode() {{
  tableState.mobileColumns = tableState.mobileColumns === 'all' ? 'core' : 'all';
  applyMobileColumnsMode();
  renderTable();
}}

function updateTableCount(filteredCount, totalCount) {{
  const showCountEl = document.getElementById('showCount');
  if (showCountEl) showCountEl.textContent = filteredCount;
  const meta = document.getElementById('mobileTableMeta');
  if (meta) {{
    const columnText = tableState.mobileColumns === 'all' ? '全部列' : '核心列';
    meta.textContent = `当前条件下 ${{filteredCount}} 只 / 共 ${{totalCount}} 只 · ${{columnText}}`;
  }}
}}

function releaseBodyScrollIfNoModalOpen() {{
  const anyOpen = document.querySelector('.mobile-overview-modal.open, .stock-kline-modal.open, .mobile-stock-detail-modal.open');
  if (!anyOpen) document.body.style.overflow = '';
}}

function hoistModalToBody(id) {{
  const modal = document.getElementById(id);
  if (modal && modal.parentElement !== document.body) {{
    document.body.appendChild(modal);
  }}
  return modal;
}}

function closeMobileOverviewModal() {{
  const modal = hoistModalToBody('mobileOverviewModal');
  if (!modal) return;
  modal.classList.remove('open');
  modal.setAttribute('aria-hidden', 'true');
  releaseBodyScrollIfNoModalOpen();
}}

function openMobileOverviewModal(group) {{
  const modal = hoistModalToBody('mobileOverviewModal');
  const titleEl = document.getElementById('mobileOverviewTitle');
  const metaEl = document.getElementById('mobileOverviewMeta');
  const countEl = document.getElementById('mobileOverviewCount');
  const listEl = document.getElementById('mobileOverviewList');
  const linkEl = document.getElementById('mobileOverviewTableLink');
  if (!modal || !titleEl || !metaEl || !countEl || !listEl || !linkEl) return;

  const visibleItems = (group.items || []).slice(0, 20);
  titleEl.textContent = group.title || '统计详情';
  metaEl.textContent = `${{group.meta || ''}} 当前展示前 ${{visibleItems.length}} / ${{group.total || 0}} 只。`.trim();
  countEl.textContent = `${{group.total}} 只`;
  linkEl.href = buildOverviewTableLink(group.mode, group.key);
  linkEl.textContent = `展开页面 ${{group.total}} 只`;
  listEl.innerHTML = visibleItems.length ? visibleItems.map(item => `
    <div class="mobile-overview-item">
      <div class="top">
        <div class="name">${{item.name}} <span class="stock-code">${{item.code}}</span></div>
        <div class="score">${{formatPct(item.chg || 0)}}</div>
      </div>
      <div class="sub">${{item.signal_summary || item.leader_summary || item.priority_summary || '暂无摘要'}}</div>
      <div class="sub">${{actionBadge(item.main_force_action_code, item.main_force_action_short || item.main_force_action_label)}}${{riskBadge(item.risk_score, item.risk_level)}}</div>
      <div class="sub">强度 ${{item.leader_score || item.priority_score || 0}} · 自选以来 ${{item.since_gain === null || item.since_gain === undefined ? '--' : `${{item.since_gain >= 0 ? '+' : ''}}${{item.since_gain.toFixed(2)}}%`}}</div>
    </div>
  `).join('') : '<div class="mobile-overview-item">当前没有可展示股票。</div>';
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
}}

function findStockByCode(code) {{
  if (!code) return null;
  const codeText = String(code);
  const current = getCurrentStocks().find(item => String(item.code) === codeText);
  if (current) return current;
  for (const dateKey of Object.keys(stockViews || {{}})) {{
    const view = stockViews[dateKey] || {{}};
    const found = [...(view.historical || []), ...(view.today_new || [])].find(item => String(item.code) === codeText);
    if (found) return found;
  }}
  return null;
}}

function closeStockKlineModal() {{
  const modal = hoistModalToBody('stockKlineModal');
  if (!modal) return;
  modal.classList.remove('open');
  modal.setAttribute('aria-hidden', 'true');
  releaseBodyScrollIfNoModalOpen();
}}

async function openStockKlineModal(code) {{
  const stock = findStockByCode(code);
  if (!stock) return;
  closeMobileStockDetail();
  const modal = hoistModalToBody('stockKlineModal');
  const titleEl = document.getElementById('stockKlineTitle');
  const metaEl = document.getElementById('stockKlineMeta');
  const badgesEl = document.getElementById('stockKlineBadges');
  const chartEl = document.getElementById('stockKlineChart');
  const summaryEl = document.getElementById('stockKlineSummary');
  if (!modal || !titleEl || !metaEl || !badgesEl || !chartEl || !summaryEl) return;

  titleEl.textContent = `${{stock.name || '--'}} ${{stock.code || ''}}`;
  metaEl.textContent = `现价 ${{stock.price ? stock.price.toFixed(2) : '--'}} · 涨跌 ${{stock.chg === null || stock.chg === undefined ? '--' : `${{stock.chg >= 0 ? '+' : ''}}${{stock.chg.toFixed(2)}}%`}} · 自选以来 ${{stock.since_gain === null || stock.since_gain === undefined ? '--' : `${{stock.since_gain >= 0 ? '+' : ''}}${{stock.since_gain.toFixed(2)}}%`}}`;
  badgesEl.innerHTML = leaderBadge(stock.leader_label) + priorityBadge(stock.priority_label) + gradeBadge(stock.signal_grade) + phaseBadge(stock.signal_phase) + actionBadge(stock.main_force_action_code, stock.main_force_action_short || stock.main_force_action_label) + riskBadge(stock.risk_score, stock.risk_level);
  summaryEl.textContent = stock.signal_summary || stock.bull_summary || stock.main_force_summary || stock.leader_summary || stock.priority_summary || '暂无摘要';
  chartEl.innerHTML = '<span style="color:#667085">正在加载 K 线...</span>';
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
  await ensureDetailKlineLoaded(stock.code);
  const bars = panelDataState.detailKlines[stock.code] || [];
  chartEl.innerHTML = bars.length ? renderDetailKlineBars(bars) : '<span style="color:#bbb">暂无K线</span>';
}}

function formatPct(value) {{
  if (value === null || value === undefined || Number.isNaN(value)) return '--';
  const cls = value > 0 ? 'up' : (value < 0 ? 'down' : 'flat');
  const text = `${{value >= 0 ? '+' : ''}}${{value.toFixed(2)}}%`;
  return `<span class="badge ${{cls}}">${{text}}</span>`;
}}

function formatAmountShort(value) {{
  if (value === null || value === undefined || Number.isNaN(value)) return '--';
  if (value >= 100000000) return `${{(value / 100000000).toFixed(2)}}亿`;
  if (value >= 10000) return `${{(value / 10000).toFixed(2)}}万`;
  return `${{value.toFixed(0)}}`;
}}

function getAuctionHeatLabel(item) {{
  const score = item.auction_score || 0;
  const amount = item.auction_amount || 0;
  const lift = item.open_vs_auction_pct || 0;
  if (score >= 5 || amount >= 50000000 || lift >= 1.5) return '强';
  if (score >= 3 || amount >= 20000000 || lift >= 0.5) return '中';
  if (score > 0 || amount > 0) return '轻';
  return '--';
}}

function getTrendBars(code) {{
  const values = (miniKlines[code] || []).map(value => Number(value)).filter(value => !Number.isNaN(value));
  if (values.length < 2) return '<span style="color:#bbb">暂无趋势</span>';
  const recent = values.slice(-8);
  const changes = recent.map((value, index) => {{
    if (index === 0) return null;
    const prev = recent[index - 1];
    if (!prev) return null;
    return ((value - prev) / prev) * 100;
  }}).filter(value => value !== null);
  return changes.map(chg => {{
    const h = Math.min(Math.max(Math.abs(chg) * 2, 4), 24);
    const color = chg > 0 ? '#cf1322' : (chg < 0 ? '#389e0d' : '#d9d9d9');
    const opacity = Math.min(0.35 + Math.abs(chg) / 20, 1);
    return `<span style="display:inline-block;width:10px;height:${{h.toFixed(0)}}px;background:${{color}};opacity:${{opacity.toFixed(2)}};border-radius:2px" title="${{chg >= 0 ? '+' : ''}}${{chg.toFixed(2)}}%"></span>`;
  }}).join('');
}}

function renderMiniKline(code) {{
  const values = (miniKlines[code] || []).map(value => Number(value)).filter(value => !Number.isNaN(value));
  if (!values.length) {{
    return `<span style="color:#98a2b3;font-size:12px">暂无K线</span>`;
  }}
  const width = 72;
  const height = 24;
  const pad = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = values.map((value, index) => {{
    const x = pad + (index * (width - pad * 2)) / Math.max(values.length - 1, 1);
    const y = height - pad - ((value - min) / span) * (height - pad * 2);
    return `${{x.toFixed(1)}},${{y.toFixed(1)}}`;
  }}).join(' ');
  const color = values[values.length - 1] >= values[0] ? '#cf1322' : '#389e0d';
  return `<svg width="${{width}}" height="${{height}}" viewBox="0 0 ${{width}} ${{height}}" xmlns="http://www.w3.org/2000/svg" aria-label="K线预览"><polyline points="${{points}}" fill="none" stroke="${{color}}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}}

function gradeBadge(grade) {{
  if (!grade || grade === '-') return '';
  const cls = grade === 'S' ? 'startup' : (grade === 'A' ? 'grade-a' : 'grade-b');
  return `<span class="signal-badge ${{cls}}">${{grade}}级</span>`;
}}

function priorityBadge(label) {{
  if (!label) return '';
  const cls = label === PRIORITY_FOCUS ? 'focus' : (label === PRIORITY_KEY ? 'key' : (label === PRIORITY_WATCH ? 'watch' : 'flat'));
  return `<span class="signal-badge priority ${{cls}}">${{label}}</span>`;
}}

function leaderBadge(label) {{
  if (!label || label === '--') return '';
  const cls = label === LEADER_DRAGON ? 'dragon' : 'dragon-watch';
  return `<span class="signal-badge ${{cls}}">${{label}}</span>`;
}}

function actionBadge(code, label) {{
  if (!label) return '';
  const clsMap = {{
    absorb: 'action-absorb',
    pressure: 'action-pressure',
    distribute: 'action-distribute',
    neutral: 'action-neutral',
  }};
  return `<span class="signal-badge ${{clsMap[code] || 'action-neutral'}}">${{label}}</span>`;
}}

function riskBadge(score, level) {{
  if (score === null || score === undefined) return '';
  const cls = score >= 75 ? 'risk-high' : (score >= 35 ? 'risk-watch' : 'risk-low');
  const dot = score >= 75 ? '红' : (score >= 35 ? '黄' : '绿');
  return `<span class="signal-badge ${{cls}}">${{dot}}·${{level || '风险'}} ${{score}}</span>`;
}}

function phaseBadge(phase) {{
  if (!phase || phase === '--') return '';
  return `<span class="signal-badge phase">${{phase}}</span>`;
}}

function updateSortIndicators() {{
  const activeKey = tableState.sortBy;
  const activeDir = tableState.sortDir;
  sortKeys.forEach(key => {{
    const el = document.getElementById(`sort-${{key}}`);
    if (!el) return;
    el.textContent = key === activeKey ? (activeDir === 'desc' ? '▼' : '▲') : '';
  }});
}}

function updateQuickFilterCards() {{
  const filter = tableState.filterSignal;
  const gradeFilter = tableState.filterGrade;
  ['grade_sa','grade_s','grade_a','grade_b','recent_startup','first_startup','second_startup','acceleration','focus','mainline_leader','dragon','bull','bull_0915','bull_0931','bull_1000','confirmed_1000','failed','absorb','pressure','distribute','risk_high'].forEach(key => {{
    const el = document.getElementById(`card-${{key}}`);
    if (!el) return;
    const active = key.startsWith('grade_') ? gradeFilter === key : filter === key;
    el.classList.toggle('active', active);
  }});
}}

function updatePoolCards() {{
  const poolFilter = tableState.filterPool;
  ['historical', 'today_new'].forEach(key => {{
    const el = document.getElementById(`pool-card-${{key}}`);
    if (!el) return;
    el.classList.toggle('active', poolFilter === key);
  }});
}}

function renderOverviewDetailPanel() {{
  const titleEl = document.getElementById('overviewDetailTitle');
  const metaEl = document.getElementById('overviewDetailMeta');
  const countEl = document.getElementById('overviewDetailCount');
  const listEl = document.getElementById('overviewDetailList');
  if (!titleEl || !metaEl || !countEl || !listEl) return;

  const stocks = getCurrentStocks();
  const groups = getOverviewPreviewGroups(stocks);
  const selectedGroup = getOverviewSelection(stocks, overviewDetailMode, overviewDetailKey);
  const hasExplicitSelection = overviewExplicitSelection;

  if (hasExplicitSelection) {{
    titleEl.textContent = selectedGroup.title || '重点预览';
    metaEl.textContent = selectedGroup.meta || '已按当前点击的统计块聚焦展示。';
    countEl.textContent = `${{(selectedGroup.items || []).length}} 只`;
  }} else {{
    titleEl.textContent = '重点预览';
    metaEl.textContent = '按当前总览统计分组展示前排股票，方便先看重点。';
    countEl.textContent = `${{groups.length}} 组`;
  }}

  if (hasExplicitSelection && !(selectedGroup.items || []).length) {{
    listEl.innerHTML = '<div class="empty-state" style="margin:0">当前分组下没有可展示的股票。</div>';
    return;
  }}

  if (!hasExplicitSelection && !groups.length) {{
    listEl.innerHTML = '<div class="empty-state" style="margin:0">当前还没有可预览的重点分组。</div>';
    return;
  }}

  const displayGroups = hasExplicitSelection
    ? [{{
        mode: overviewDetailMode,
        key: overviewDetailKey,
        title: selectedGroup.title,
        meta: `${{selectedGroup.meta || ''}} 当前展示前 ${{Math.min((selectedGroup.items || []).length, ACTIVE_OVERVIEW_PREVIEW_LIMIT)}} 只。`.trim(),
        total: (selectedGroup.items || []).length,
        items: (selectedGroup.items || []).slice(0, ACTIVE_OVERVIEW_PREVIEW_LIMIT),
        active: true,
      }}]
    : groups;

  listEl.innerHTML = displayGroups.map(group => `
    <div class="overview-preview-group ${{group.active ? 'active' : ''}}">
      <div class="overview-preview-head">
        <div>
          <div class="title">${{group.title}}</div>
          <div class="meta">${{group.meta}}</div>
        </div>
        <div class="overview-preview-count">${{group.total}}</div>
      </div>
      <div class="overview-preview-items">
        ${{group.items.length ? group.items.map(item => `
          <div class="overview-preview-item">
            <div class="top">
              <div class="name">${{item.name}} <span class="stock-code">${{item.code}}</span></div>
              <div class="score">${{formatPct(item.chg || 0)}}</div>
            </div>
            <div class="sub">${{item.signal_summary || item.leader_summary || item.priority_summary || '暂无摘要'}}</div>
            <div class="sub">${{actionBadge(item.main_force_action_code, item.main_force_action_short || item.main_force_action_label)}}${{riskBadge(item.risk_score, item.risk_level)}}</div>
            <div class="sub">强度 ${{item.leader_score || item.priority_score || 0}} · 自选以来 ${{item.since_gain === null || item.since_gain === undefined ? '--' : `${{item.since_gain >= 0 ? '+' : ''}}${{item.since_gain.toFixed(2)}}%`}}${{item.industry_name ? ` · 行业 ${{item.industry_name}}${{item.is_mainline_industry ? ' · 主线' : ''}}` : ''}}</div>
          </div>
        `).join('') : '<div class="overview-preview-item empty">当前没有可预览股票</div>'}}
      </div>
      <div class="overview-preview-actions">
        <button type="button" class="action-btn query-btn" onclick="${{group.mode === 'pool' ? `selectOverviewPool('${{group.key}}')` : `selectOverviewSignal('${{group.key}}')`}}">查看这一组</button>
        <a class="action-btn" href="${{buildOverviewTableLink(group.mode, group.key)}}">打开表格</a>
      </div>
    </div>
  `).join('');
}}

function focusOverviewDetailPanel() {{
  const panel = document.getElementById('overviewDetailList');
  if (!panel) return;
  panel.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
}}

async function selectOverviewSignal(value) {{
  overviewDetailMode = 'signal';
  overviewDetailKey = value;
  overviewExplicitSelection = true;
  await applyQuickFilter(value, false);
  const group = getOverviewSelection(getCurrentStocks(), 'signal', value);
  openMobileOverviewModal({{
    mode: 'signal',
    key: value,
    title: group.title,
    meta: group.meta,
    total: (group.items || []).length,
    items: group.items || [],
  }});
}}

async function selectOverviewPool(value) {{
  overviewDetailMode = 'pool';
  overviewDetailKey = value;
  overviewExplicitSelection = true;
  const filter = document.getElementById('filterPool');
  if (filter) filter.value = value;
  const signalFilter = document.getElementById('filterSignal');
  const gradeFilter = document.getElementById('filterGrade');
  if (signalFilter) signalFilter.value = 'all';
  if (gradeFilter) gradeFilter.value = 'all';
  await applyTableFilters();
  const group = getOverviewSelection(getCurrentStocks(), 'pool', value);
  openMobileOverviewModal({{
    mode: 'pool',
    key: value,
    title: group.title,
    meta: group.meta,
    total: (group.items || []).length,
    items: group.items || [],
  }});
}}

function updateSummaryCounts(stocksForDate) {{
  const setText = (id, value) => {{
    const el = document.getElementById(id);
    if (el) el.textContent = String(value);
  }};
  setText('count-grade_s', stocksForDate.filter(s => s.signal_grade === 'S').length);
  setText('count-grade_a', stocksForDate.filter(s => s.signal_grade === 'A').length);
  setText('count-grade_b', stocksForDate.filter(s => s.signal_grade === 'B').length);
  setText('count-grade_sa', stocksForDate.filter(s => ['S', 'A'].includes(s.signal_grade)).length);
  setText('count-recent_startup', stocksForDate.filter(s => s.is_recent_startup).length);
  setText('count-first_startup', stocksForDate.filter(s => s.signal_phase === SIGNAL_PHASE_FIRST).length);
  setText('count-second_startup', stocksForDate.filter(s => s.signal_phase === SIGNAL_PHASE_SECOND).length);
  setText('count-acceleration', stocksForDate.filter(s => s.signal_phase === SIGNAL_PHASE_ACCEL).length);
  setText('count-focus', stocksForDate.filter(s => s.is_focus_candidate).length);
  setText('count-mainline_leader', stocksForDate.filter(s => s.is_mainline_leader).length);
  setText('count-dragon', stocksForDate.filter(s => s.is_dragon_candidate).length);
  setText('count-bull', stocksForDate.filter(s => s.is_bull_candidate).length);
  setText('count-bull_0915', stocksForDate.filter(s => s.bull_0915).length);
  setText('count-bull_0931', stocksForDate.filter(s => s.bull_0931).length);
  setText('count-bull_1000', stocksForDate.filter(s => s.bull_1000).length);
  setText('count-confirmed_1000', stocksForDate.filter(s => s.is_confirmed_1000).length);
  setText('count-failed', stocksForDate.filter(s => s.is_failed_leader).length);
  setText('count-absorb', stocksForDate.filter(s => s.main_force_action_code === 'absorb').length);
  setText('count-pressure', stocksForDate.filter(s => s.main_force_action_code === 'pressure').length);
  setText('count-distribute', stocksForDate.filter(s => s.main_force_action_code === 'distribute').length);
  setText('count-risk_high', stocksForDate.filter(s => s.is_high_risk).length);
  setText('pool-count-historical', stocksForDate.filter(s => s.pool_group === 'historical').length);
  setText('pool-count-today_new', stocksForDate.filter(s => s.pool_group === 'today_new').length);
}}

function setActiveSection(section) {{
  closeStockKlineModal();
  closeMobileStockDetail();
  closeMobileOverviewModal();
  document.body.style.overflow = '';
  document.querySelectorAll('.section-panel').forEach(panel => {{
    panel.classList.toggle('active', panel.id === `section-${{section}}`);
  }});
  document.querySelectorAll('[data-section-tab]').forEach(tab => {{
    tab.classList.toggle('active', tab.dataset.sectionTab === section);
  }});
  document.querySelectorAll('[data-section-bottom]').forEach(tab => {{
    tab.classList.toggle('active', tab.dataset.sectionBottom === section);
  }});
  if (window.location.hash !== `#${{section}}`) {{
    history.replaceState(null, '', `#${{section}}`);
  }}
  if (section === 'table') {{
    ensureTableDataReady().then(() => {{
      renderTable();
      renderMobileStockListFromRenderedTable();
    }});
  }}
}}

function initSectionFromHash() {{
  const section = (window.location.hash || '').replace('#', '');
  const available = ['overview', 'signals', 'snapshots', 'table', 'ops'];
  setActiveSection(available.includes(section) ? section : 'overview');
}}

function applyUrlPreset() {{
  const params = new URLSearchParams(window.location.search);
  const grade = params.get('grade');
  const signal = params.get('signal');
  const pool = params.get('pool');
  const date = params.get('date');
  if (grade) {{
    const gradeFilter = document.getElementById('filterGrade');
    if (gradeFilter) {{
      if (grade === 's') gradeFilter.value = 'grade_s';
      if (grade === 'a') gradeFilter.value = 'grade_a';
      if (grade === 'b') gradeFilter.value = 'grade_b';
      if (grade === 'sa') gradeFilter.value = 'grade_sa';
    }}
  }}
  if (signal) {{
    const filter = document.getElementById('filterSignal');
    if (filter) filter.value = signal;
  }}
  if (pool) {{
    const poolFilter = document.getElementById('filterPool');
    if (poolFilter) poolFilter.value = pool;
  }}
  if (date) {{
    const dateEls = ['viewDate', 'mobileViewDate'];
    dateEls.forEach(id => {{
      const dateEl = document.getElementById(id);
      if (dateEl && Array.from(dateEl.options).some(opt => opt.value === date)) {{
        dateEl.value = date;
      }}
    }});
  }}
}}

async function openUrlStockDetailIfNeeded() {{
  const params = new URLSearchParams(window.location.search);
  const code = params.get('code');
  if (!code || getActiveSection() !== 'table') return;
  await ensureTableDataReady();
  renderTable();
  renderMobileStockListFromRenderedTable();
  const row = document.getElementById(`row-${{code}}`);
  if (row) {{
    row.scrollIntoView({{ block: 'center', behavior: 'smooth' }});
  }}
  window.setTimeout(() => toggleDetail(code), 80);
}}

function captureTableState() {{
  return {{
    search: document.getElementById('search')?.value.trim().toLowerCase() || '',
    viewDate: document.getElementById('viewDate')?.value || ALL_DATES_VALUE,
    sortBy: document.getElementById('sortBy')?.value || 'all',
    sortDir: document.getElementById('sortDir')?.value || 'desc',
    filterSignal: document.getElementById('filterSignal')?.value || 'all',
    filterGrade: document.getElementById('filterGrade')?.value || 'all',
    filterPool: document.getElementById('filterPool')?.value || 'all',
    filterBullStage: document.getElementById('filterBullStage')?.value || 'all',
    mobileColumns: tableState.mobileColumns || 'core',
  }};
}}

async function applyTableFilters() {{
  Object.assign(tableState, captureTableState());
  await ensureTableDataReady();
  renderAll();
}}

function renderUpdateLog(status) {{
  const log = document.getElementById('updateLog');
  if (!log) return;
  const lines = status.last_output || [];
  log.textContent = lines.length ? lines.join('\\n') : '最近还没有任务输出。';
}}

function renderUpdateStatus(status) {{
  const buttons = document.querySelectorAll('.update-action-btn');
  const text = document.getElementById('updateStatusText');
  const opsText = document.getElementById('opsUpdateStatusText');
  buttons.forEach(btn => btn.disabled = !!status.running);
  renderUpdateLog(status);
  if (status.running) {{
    const runningText = `状态：正在更新，开始于 ${{status.last_started || '--'}}`;
    if (text) text.textContent = runningText;
    if (opsText) opsText.textContent = runningText;
    return;
  }}
  const finished = status.last_finished || '--';
  const message = status.last_message || '未执行更新';
  const doneText = `状态：${{message}}（${{finished}}）`;
  if (text) text.textContent = doneText;
  if (opsText) opsText.textContent = doneText;
}}

async function fetchUpdateStatus() {{
  try {{
    const resp = await fetch('/api/update-status', {{ cache: 'no-store' }});
    if (!resp.ok) return;
    const status = await resp.json();
    renderUpdateStatus(status);
    maybeReloadAfterBackendUpdate(status);
  }} catch (err) {{
    const text = document.getElementById('updateStatusText');
    if (text) text.textContent = '状态：无法获取更新状态';
    const opsText = document.getElementById('opsUpdateStatusText');
    if (opsText) opsText.textContent = '状态：无法获取更新状态';
  }}
}}

function maybeReloadAfterBackendUpdate(status) {{
  const finished = status && status.last_finished ? String(status.last_finished) : '';
  if (!panelAutoRefreshState.initialized) {{
    panelAutoRefreshState.initialized = true;
    panelAutoRefreshState.lastFinished = finished;
    return;
  }}
  if (
    finished &&
    status.last_success === true &&
    finished !== panelAutoRefreshState.lastFinished &&
    !panelAutoRefreshState.reloading
  ) {{
    panelAutoRefreshState.reloading = true;
    window.setTimeout(() => window.location.reload(), 800);
  }}
}}

async function triggerManualUpdate(session = 'manual_intraday') {{
  document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = true);
  try {{
    const resp = await fetch('/api/manual-update', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ action: 'refresh_intraday', session }})
    }});
    const payload = await resp.json();
    renderUpdateStatus(payload.status || {{ running: false, last_message: payload.message }});
    if (resp.ok) {{
      window.setTimeout(() => window.location.reload(), 12000);
    }} else {{
      document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = false);
    }}
  }} catch (err) {{
    const text = document.getElementById('updateStatusText');
    if (text) text.textContent = '状态：手动更新失败';
    document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = false);
  }}
}}

async function applyQuickFilter(filterValue, jumpToTable = true) {{
  if (filterValue.startsWith('grade_')) {{
    const gradeFilter = document.getElementById('filterGrade');
    const signalFilter = document.getElementById('filterSignal');
    if (signalFilter) signalFilter.value = 'all';
    if (gradeFilter) gradeFilter.value = gradeFilter.value === filterValue ? 'all' : filterValue;
  }} else {{
    const filter = document.getElementById('filterSignal');
    const gradeFilter = document.getElementById('filterGrade');
    if (gradeFilter) gradeFilter.value = 'all';
    if (filter) filter.value = filter.value === filterValue ? 'all' : filterValue;
  }}
  if (jumpToTable) setActiveSection('table');
  await applyTableFilters();
}}

function setSort(key) {{
  const sortBy = document.getElementById('sortBy');
  const sortDir = document.getElementById('sortDir');
  if (!sortBy || !sortDir) return;
  if (sortBy.value === key) {{
    sortDir.value = sortDir.value === 'desc' ? 'asc' : 'desc';
  }} else {{
    sortBy.value = key;
    sortDir.value = ['code', 'name', 'start_date'].includes(key) ? 'asc' : 'desc';
  }}
  applyTableFilters();
}}

function formatValue(value, suffix='') {{
  if (value === null || value === undefined || Number.isNaN(value)) return '--';
  return `${{value}}${{suffix}}`;
}}

function renderDetailKlineBars(bars) {{
  if (!bars.length) return '<span style="color:#bbb">暂无K线</span>';
  const width = 520;
  const height = 220;
  const volumeHeight = 42;
  const pad = 14;
  const candleWidth = Math.max(3, Math.floor((width - pad * 2) / bars.length) - 1);
  const highs = bars.map(b => b.high);
  const lows = bars.map(b => b.low);
  const volumes = bars.map(b => b.volume || 0);
  const maxHigh = Math.max(...highs);
  const minLow = Math.min(...lows);
  const maxVolume = Math.max(...volumes, 1);
  const plotHeight = height - volumeHeight - pad * 2;
  const scaleY = value => {{
    if (maxHigh === minLow) return pad + plotHeight / 2;
    return pad + plotHeight - ((value - minLow) / (maxHigh - minLow)) * plotHeight;
  }};
  let svg = `<svg width="100%" height="${{height}}" viewBox="0 0 ${{width}} ${{height}}" xmlns="http://www.w3.org/2000/svg">`;
  svg += `<rect x="0" y="0" width="${{width}}" height="${{height}}" fill="#ffffff"/>`;
  bars.forEach((bar, index) => {{
    const x = pad + index * (candleWidth + 1);
    const wickX = x + candleWidth / 2;
    const highY = scaleY(bar.high);
    const lowY = scaleY(bar.low);
    const openY = scaleY(bar.open);
    const closeY = scaleY(bar.close);
    const top = Math.min(openY, closeY);
    const bottom = Math.max(openY, closeY);
    const bodyHeight = Math.max(1.5, bottom - top);
    const color = bar.close >= bar.open ? '#cf1322' : '#389e0d';
    const volH = (bar.volume || 0) / maxVolume * (volumeHeight - 8);
    svg += `<line x1="${{wickX}}" y1="${{highY}}" x2="${{wickX}}" y2="${{lowY}}" stroke="${{color}}" stroke-width="1"/>`;
    svg += `<rect x="${{x}}" y="${{top}}" width="${{candleWidth}}" height="${{bodyHeight}}" fill="${{color}}" opacity="0.9"/>`;
    svg += `<rect x="${{x}}" y="${{height - volH - 4}}" width="${{candleWidth}}" height="${{volH}}" fill="${{color}}" opacity="0.35"/>`;
  }});
  svg += `</svg>`;
  return svg;
}}

function renderDetailChartInto(code) {{
  const chartEl = document.getElementById(`detail-chart-${{code}}`);
  if (!chartEl) return;
  const bars = panelDataState.detailKlines[code] || [];
  chartEl.innerHTML = bars.length
    ? renderDetailKlineBars(bars)
    : '<span style="color:#bbb">暂无K线</span>';
}}

function findStockByCode(code) {{
  if (!code) return null;
  const codeText = String(code);
  const current = getCurrentStocks().find(item => String(item.code) === codeText);
  if (current) return current;
  for (const dateKey of Object.keys(stockViews || {{}})) {{
    const view = stockViews[dateKey] || {{}};
    const found = [...(view.historical || []), ...(view.today_new || [])].find(item => String(item.code) === codeText);
    if (found) return found;
  }}
  return null;
}}

function formatMetricPct(value) {{
  return value === null || value === undefined || Number.isNaN(value)
    ? '--'
    : `${{value >= 0 ? '+' : ''}}${{Number(value).toFixed(2)}}%`;
}}

function mobileMetric(label, value) {{
  return `<div class="mobile-detail-metric"><div class="k">${{label}}</div><div class="v">${{value || '--'}}</div></div>`;
}}

function renderMobileStockDetail(stock) {{
  const body = document.getElementById('mobileStockDetailBody');
  if (!body || !stock) return;
  const m = stock.signal_metrics || {{}};
  const bars = panelDataState.detailKlines[stock.code] || [];
  const badges = leaderBadge(stock.leader_label)
    + priorityBadge(stock.priority_label)
    + gradeBadge(stock.signal_grade)
    + phaseBadge(stock.signal_phase)
    + actionBadge(stock.main_force_action_code, stock.main_force_action_label)
    + riskBadge(stock.risk_score, stock.risk_level);
  const boardText = (stock.leader_boards || []).slice(0, 3).join(' / ') || stock.industry_name || '--';
  body.innerHTML = `
    <section class="mobile-detail-section">
      <h3>核心指标</h3>
      <div class="mobile-detail-metrics">
        ${{mobileMetric('最新价', stock.price ? stock.price.toFixed(2) : '--')}}
        ${{mobileMetric('今日涨跌', formatMetricPct(stock.chg))}}
        ${{mobileMetric('自选以来', formatMetricPct(stock.since_gain))}}
        ${{mobileMetric('换手率', formatValue(stock.turnover, '%'))}}
        ${{mobileMetric('筹码集中', formatValue(stock.chip, '%'))}}
        ${{mobileMetric('获利盘', formatValue(stock.profit, '%'))}}
        ${{mobileMetric('牛股分', formatValue(stock.bull_score))}}
        ${{mobileMetric('强度分', formatValue(stock.leader_score || stock.priority_score))}}
      </div>
    </section>
    <section class="mobile-detail-section">
      <h3>信号判断</h3>
      <div class="mobile-detail-badges">${{badges || '<span class="signal-badge">暂无标签</span>'}}</div>
      <div class="mobile-detail-text"><strong>${{stock.signal_summary || '--'}}</strong></div>
      <div class="mobile-detail-text">${{stock.signal_detail || ''}}</div>
      <div class="mobile-detail-text">${{stock.bull_summary || stock.main_force_summary || stock.leader_summary || stock.priority_summary || ''}}</div>
    </section>
    <section class="mobile-detail-section kline">
      <h3>近60日K线</h3>
      <div id="mobile-detail-kline-${{stock.code}}" class="mobile-detail-kline">
        ${{bars.length ? renderDetailKlineBars(bars) : '<span style="color:#98a2b3">正在加载 K 线...</span>'}}
      </div>
    </section>
    <section class="mobile-detail-section">
      <h3>位置与板块</h3>
      <div class="mobile-detail-metrics">
        ${{mobileMetric('压力位', formatValue(m.pressure))}}
        ${{mobileMetric('支撑位', formatValue(m.support))}}
        ${{mobileMetric('箱体振幅', formatValue(m.box_range_pct, '%'))}}
        ${{mobileMetric('量比', formatValue(m.volume_ratio, 'x'))}}
        ${{mobileMetric('所属行业', stock.industry_name || '--')}}
        ${{mobileMetric('关联板块', boardText)}}
      </div>
    </section>
    <section class="mobile-detail-section">
      <h3>风险提示</h3>
      <div class="mobile-detail-metrics">
        ${{mobileMetric('风险分', formatValue(stock.risk_score))}}
        ${{mobileMetric('风险级别', stock.risk_level || '--')}}
        ${{mobileMetric('09:31', formatValue(stock.open_chg_0931, '%'))}}
        ${{mobileMetric('09:35', formatValue(stock.open_chg_0935, '%'))}}
        ${{mobileMetric('10:00', formatValue(stock.open_chg_1000, '%'))}}
        ${{mobileMetric('冲高回落', formatValue(stock.intraday_fade_pct, '%'))}}
      </div>
      <div class="mobile-detail-text mobile-detail-risk" style="margin-top:10px">${{stock.risk_summary || (stock.leader_risks || []).join(' / ') || '暂无明显风险摘要'}}</div>
    </section>
  `;
}}

async function openMobileStockDetail(code) {{
  const stock = findStockByCode(code);
  if (!stock) return;
  closeStockKlineModal();
  closeMobileOverviewModal();
  window.mobileStockDetailCode = code;
  const modal = hoistModalToBody('mobileStockDetailModal');
  const sheet = document.getElementById('mobileStockDetailSheet');
  const wideBtn = document.getElementById('mobileStockDetailWideBtn');
  if (!modal || !sheet) return;
  modal.classList.remove('wide');
  sheet.classList.remove('wide');
  if (wideBtn) {{
    wideBtn.classList.remove('active');
    wideBtn.textContent = '横屏查看';
  }}
  document.getElementById('mobileStockDetailTitle').textContent = `${{stock.name}} ${{stock.code}}`;
  document.getElementById('mobileStockDetailMeta').textContent = `${{stock.industry_name || '--'}} · ${{stock.signal_phase || '--'}} · ${{stock.signal_grade || '--'}}`;
  document.getElementById('mobileStockDetailPrice').textContent = stock.price ? stock.price.toFixed(2) : '--';
  document.getElementById('mobileStockDetailChg').textContent = formatMetricPct(stock.chg);
  renderMobileStockDetail(stock);
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
  await ensureDetailKlineLoaded(code);
  renderMobileStockDetail(stock);
}}

function closeMobileStockDetail() {{
  const modal = hoistModalToBody('mobileStockDetailModal');
  const sheet = document.getElementById('mobileStockDetailSheet');
  if (!modal) return;
  modal.classList.remove('open');
  modal.classList.remove('wide');
  if (sheet) sheet.classList.remove('wide');
  modal.setAttribute('aria-hidden', 'true');
  releaseBodyScrollIfNoModalOpen();
}}

function toggleMobileStockDetailWide() {{
  const modal = hoistModalToBody('mobileStockDetailModal');
  const sheet = document.getElementById('mobileStockDetailSheet');
  const btn = document.getElementById('mobileStockDetailWideBtn');
  if (!sheet) return;
  const wide = sheet.classList.toggle('wide');
  if (modal) modal.classList.toggle('wide', wide);
  if (btn) {{
    btn.classList.toggle('active', wide);
    btn.textContent = wide ? '退出横屏' : '横屏查看';
  }}
}}

function buildDetailRow(s) {{
  const m = s.signal_metrics || {{}};
  return `
    <tr id="detail-${{s.code}}" class="detail-row">
      <td colspan="13">
        <div class="detail-panel">
          <div class="detail-grid">
            <div class="detail-chart">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
                <div><strong>${{s.name}}</strong> <span class="stock-code">${{s.code}}</span> · ${{s.signal_phase}}</div>
                <div class="hint-text">近60日K线复盘</div>
              </div>
              <div id="detail-chart-${{s.code}}"><span style="color:#98a2b3">正在加载 K 线...</span></div>
            </div>
            <div class="detail-metrics">
              <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
                ${{leaderBadge(s.leader_label)}}${{priorityBadge(s.priority_label)}}${{gradeBadge(s.signal_grade)}}${{phaseBadge(s.signal_phase)}}${{actionBadge(s.main_force_action_code, s.main_force_action_label)}}${{riskBadge(s.risk_score, s.risk_level)}}
              </div>
              <div class="metric-list">
                <div class="metric-item"><div class="k">压力位</div><div class="v">${{formatValue(m.pressure)}}</div></div>
                <div class="metric-item"><div class="k">支撑位</div><div class="v">${{formatValue(m.support)}}</div></div>
                <div class="metric-item"><div class="k">箱体振幅</div><div class="v">${{formatValue(m.box_range_pct, '%')}}</div></div>
                <div class="metric-item"><div class="k">量比</div><div class="v">${{formatValue(m.volume_ratio, 'x')}}</div></div>
                <div class="metric-item"><div class="k">强度分</div><div class="v">${{formatValue(s.leader_score)}}</div></div>
                <div class="metric-item"><div class="k">牛股分</div><div class="v">${{formatValue(s.bull_score)}}</div></div>
                <div class="metric-item"><div class="k">龙头标签</div><div class="v">${{s.leader_label || '--'}}</div></div>
                <div class="metric-item"><div class="k">优先级分</div><div class="v">${{formatValue(s.priority_score)}}</div></div>
                <div class="metric-item"><div class="k">主力动作</div><div class="v">${{s.main_force_action_label || '--'}}</div></div>
                <div class="metric-item"><div class="k">风险分</div><div class="v">${{formatValue(s.risk_score)}}</div></div>
                <div class="metric-item"><div class="k">风险级别</div><div class="v">${{s.risk_level || '--'}}</div></div>
                <div class="metric-item"><div class="k">5日换手</div><div class="v">${{formatValue(m.turnover_avg_5, '%')}}</div></div>
                <div class="metric-item"><div class="k">当前换手</div><div class="v">${{formatValue(s.turnover, '%')}}</div></div>
                <div class="metric-item"><div class="k">筹码集中</div><div class="v">${{formatValue(s.chip, '%')}}</div></div>
                <div class="metric-item"><div class="k">获利盘</div><div class="v">${{formatValue(s.profit, '%')}}</div></div>
                <div class="metric-item"><div class="k">09:31</div><div class="v">${{formatValue(s.open_chg_0931, '%')}}</div></div>
                <div class="metric-item"><div class="k">09:35</div><div class="v">${{formatValue(s.open_chg_0935, '%')}}</div></div>
                <div class="metric-item"><div class="k">10:00</div><div class="v">${{formatValue(s.open_chg_1000, '%')}}</div></div>
                <div class="metric-item"><div class="k">较09:35</div><div class="v">${{formatValue(s.open_vs_0935_pct, '%')}}</div></div>
                <div class="metric-item"><div class="k">冲高回落</div><div class="v">${{formatValue(s.intraday_fade_pct, '%')}}</div></div>
                <div class="metric-item"><div class="k">关联板块</div><div class="v">${{(s.leader_boards || []).slice(0, 2).join(' / ') || '--'}}</div></div>
                <div class="metric-item"><div class="k">所属行业</div><div class="v">${{s.industry_name || '--'}}</div></div>
                <div class="metric-item"><div class="k">行业热度</div><div class="v">${{formatValue(s.industry_hot_score)}}</div></div>
                <div class="metric-item"><div class="k">上次启动</div><div class="v">${{m.last_startup_date || '--'}}</div></div>
                <div class="metric-item"><div class="k">启动间隔</div><div class="v">${{formatValue(m.last_startup_gap, '天')}}</div></div>
              </div>
              <div class="signal-text" style="margin-top:12px">
                <div><strong>${{s.signal_summary}}</strong></div>
                <div class="detail">${{s.signal_detail}}</div>
                <div class="detail">${{s.bull_summary || s.main_force_summary || s.leader_summary || ''}}</div>
                <div class="detail" style="color:#a61d24">${{s.risk_summary || (s.leader_risks || []).join(' / ')}}</div>
              </div>
            </div>
          </div>
        </div>
      </td>
    </tr>
  `;
}}

function toggleDetail(code) {{
  if (isMobileViewport()) {{
    openMobileStockDetail(code);
    return;
  }}
  document.querySelectorAll('.detail-row').forEach(row => {{
    if (row.id !== `detail-${{code}}`) row.classList.remove('open');
  }});
  document.querySelectorAll('.clickable-row').forEach(row => {{
    if (row.dataset.code !== code) row.classList.remove('active');
  }});
  const detail = document.getElementById(`detail-${{code}}`);
  const row = document.getElementById(`row-${{code}}`);
  if (!detail || !row) return;
  const open = detail.classList.toggle('open');
  row.classList.toggle('active', open);
  if (open) ensureDetailKlineLoaded(code);
}}

function renderTable() {{
  const stocks = getCurrentStocks();
  const search = tableState.search;
  const sortKey = tableState.sortBy;
  const sortDir = tableState.sortDir;
  const filter = tableState.filterSignal;
  const gradeFilter = tableState.filterGrade;
  const poolFilter = tableState.filterPool;
  const bullStageFilter = tableState.filterBullStage;

  let filtered = stocks.filter(s => {{
    if (filter === 'risk_high' && !s.is_high_risk) return false;
    if (filter === 'absorb' && s.main_force_action_code !== 'absorb') return false;
    if (filter === 'pressure' && s.main_force_action_code !== 'pressure') return false;
    if (filter === 'distribute' && s.main_force_action_code !== 'distribute') return false;
    if (filter === 'mainline_leader' && !s.is_mainline_leader) return false;
    if (filter === 'confirmed_1000' && !s.is_confirmed_1000) return false;
    if (filter === 'dragon' && !s.is_dragon_candidate) return false;
    if (filter === 'failed' && !s.is_failed_leader) return false;
    if (filter === 'focus' && !s.is_focus_candidate) return false;
    if (filter === 'startup' && !s.is_startup) return false;
    if (filter === 'recent_startup' && !s.is_recent_startup) return false;
    if (filter === 'first_startup' && s.signal_phase !== SIGNAL_PHASE_FIRST) return false;
    if (filter === 'second_startup' && s.signal_phase !== SIGNAL_PHASE_SECOND) return false;
    if (filter === 'acceleration' && s.signal_phase !== SIGNAL_PHASE_ACCEL) return false;
    if (filter === 'signal' && s.signal_score <= 0) return false;
    if (filter === 'breakout' && !s.signal_tags.includes(SIGNAL_TAG_BREAKOUT)) return false;
    if (filter === 'volume' && !s.signal_tags.includes(SIGNAL_TAG_VOLUME)) return false;
    if (filter === 'zt' && s.chg < 10) return false;
    if (gradeFilter === 'grade_sa' && !['S', 'A'].includes(s.signal_grade)) return false;
    if (gradeFilter === 'grade_s' && s.signal_grade !== 'S') return false;
    if (gradeFilter === 'grade_a' && s.signal_grade !== 'A') return false;
    if (gradeFilter === 'grade_b' && s.signal_grade !== 'B') return false;
    if (poolFilter === 'historical' && s.pool_group !== 'historical') return false;
    if (poolFilter === 'today_new' && s.pool_group !== 'today_new') return false;
    if (bullStageFilter === 'bull' && !s.is_bull_candidate) return false;
    if (bullStageFilter === 'bull_0915' && !s.bull_0915) return false;
    if (bullStageFilter === 'bull_0931' && !s.bull_0931) return false;
    if (bullStageFilter === 'bull_1000' && !s.bull_1000) return false;
    if (search) return s.code.toLowerCase().includes(search) || s.name.toLowerCase().includes(search);
    return true;
  }});

  if (sortKey !== 'all') filtered.sort((a, b) => {{
    let va = a[sortKey];
    let vb = b[sortKey];
    if (va === null || va === undefined) va = -999999;
    if (vb === null || vb === undefined) vb = -999999;
    if (typeof va === 'string') va = va.toLowerCase();
    if (typeof vb === 'string') vb = vb.toLowerCase();
    return sortDir === 'desc' ? (va < vb ? 1 : va > vb ? -1 : 0) : (va < vb ? -1 : va > vb ? 1 : 0);
  }});

  const showCountEl = document.getElementById('showCount');
  updateTableCount(filtered.length, stocks.length);
  updateSortIndicators();
  updateQuickFilterCards();
  updatePoolCards();
  updateSummaryCounts(getCurrentStocks());
  const tbody = document.getElementById('tbody');
  if (!tbody) return;
  tbody.innerHTML = filtered.map((s, i) => `
    <tr id="row-${{s.code}}" class="clickable-row" data-code="${{s.code}}" onclick="toggleDetail('${{s.code}}')">
      <td class="col-index" style="color:#999;font-size:12px">${{i + 1}}</td>
      <td class="col-code"><span class="stock-code">${{s.code}}</span></td>
      <td class="col-name">${{s.name}}</td>
      <td class="col-start-date">${{isAllDatesSelected() ? (s._view_date || s.last_selected_date || s.start_date || '--') : (s.start_date || '--')}}</td>
      <td class="col-start-price">${{s.start_price ? s.start_price.toFixed(2) : '--'}}</td>
      <td class="col-price">${{s.price ? s.price.toFixed(2) : '--'}}</td>
      <td class="col-chg">${{formatPct(s.chg)}}</td>
      <td class="col-since">${{formatPct(s.since_gain)}}</td>
      <td class="col-kline kline-cell">${{renderMiniKline(s.code)}}</td>
      <td class="col-trend"><div class="trend-mini">${{getTrendBars(s.code)}}</div></td>
      <td class="col-bull"><span class="badge flat" style="min-width:72px">${{s.bull_score || 0}}</span></td>
      <td class="col-strength"><span class="badge flat" style="min-width:72px">${{s.leader_score || s.priority_score || 0}}</span></td>
      <td class="col-signal">
        <div class="signal-text">
          ${{leaderBadge(s.leader_label) + priorityBadge(s.priority_label) + gradeBadge(s.signal_grade) + phaseBadge(s.signal_phase) + actionBadge(s.main_force_action_code, s.main_force_action_short || s.main_force_action_label) + riskBadge(s.risk_score, s.risk_level) + (s.bull_label && s.bull_label !== '跟踪' ? `<span class="signal-badge flat">${{s.bull_label}} ${{s.bull_score || 0}}</span>` : '') + (s.signal_tags.map(tag => `<span class="signal-badge ${{tag === SIGNAL_TAG_STARTUP ? 'startup' : ''}}">${{tag}}</span>`).join('') || '<span style="color:#999">--</span>')}}
          <div class="detail">${{s.signal_detail}}</div>
          <div class="detail" style="color:#8c8c8c">${{s.bull_summary || s.main_force_summary || s.leader_summary || s.priority_summary || ''}}</div>
          <div class="detail" style="color:#8c8c8c">${{s.risk_summary || ''}}</div>
          <div class="detail" style="color:#8c8c8c">${{s.industry_name ? `所属行业：${{s.industry_name}}${{s.is_mainline_industry ? ' · 主线方向' : ''}}` : ''}}</div>
        </div>
      </td>
    </tr>
    ${{buildDetailRow(s)}}
  `).join('');
}}

function renderMobileStockListFromRenderedTable() {{
  const list = document.getElementById('mobileStockList');
  if (!list) return;
  const stocksByCode = new Map(getCurrentStocks().map(item => [item.code, item]));
  const rows = Array.from(document.querySelectorAll('#tbody .clickable-row'));
  if (!rows.length) {{
    list.innerHTML = '<div class="empty-state" style="margin:0">当前条件下没有可展示的股票。</div>';
    return;
  }}
  list.innerHTML = rows.slice(0, 80).map(row => {{
    const stock = stocksByCode.get(row.dataset.code);
    if (!stock) return '';
    return `
      <div class="mobile-stock-card" onclick="openMobileStockDetail('${{stock.code}}')">
        <div class="top">
          <div>
            <div class="name">${{stock.name}} <span class="stock-code">${{stock.code}}</span></div>
            <div class="sub">${{stock.industry_name || '--'}}${{stock.is_mainline_industry ? ' · 主线方向' : ''}}</div>
          </div>
          <div>${{formatPct(stock.chg)}}</div>
        </div>
        <div class="sub" style="margin-top:8px;display:flex;justify-content:space-between;align-items:center;gap:12px">
          <span>近30日K线</span>
          <span class="kline-cell">${{renderMiniKline(stock.code)}}</span>
        </div>
        <div class="metrics">
          <div class="metric"><div class="k">最新价</div><div class="v">${{stock.price ? stock.price.toFixed(2) : '--'}}</div></div>
          <div class="metric"><div class="k">自选以来</div><div class="v">${{stock.since_gain === null || stock.since_gain === undefined ? '--' : `${{stock.since_gain >= 0 ? '+' : ''}}${{stock.since_gain.toFixed(2)}}%`}}</div></div>
          <div class="metric"><div class="k">强度</div><div class="v">${{stock.leader_score || stock.priority_score || 0}}</div></div>
          <div class="metric"><div class="k">牛股</div><div class="v">${{stock.bull_score || 0}}</div></div>
        </div>
        <div class="badges">
          ${{leaderBadge(stock.leader_label)}}
          ${{priorityBadge(stock.priority_label)}}
          ${{gradeBadge(stock.signal_grade)}}
          ${{phaseBadge(stock.signal_phase)}}
          ${{actionBadge(stock.main_force_action_code, stock.main_force_action_short || stock.main_force_action_label)}}
          ${{riskBadge(stock.risk_score, stock.risk_level)}}
        </div>
        <div class="summary">${{stock.signal_summary || '--'}}</div>
        <div class="summary">${{stock.bull_summary || stock.main_force_summary || stock.leader_summary || stock.priority_summary || ''}}</div>
        <div class="actions">
          <button class="primary" type="button" onclick="event.stopPropagation(); openStockKlineModal('${{stock.code}}')">K线详情</button>
          <button type="button" onclick="event.stopPropagation(); openMobileStockDetail('${{stock.code}}')">综合详情</button>
        </div>
      </div>
    `;
  }}).join('');
}}

function renderSignalBoard() {{
  const container = document.getElementById('signalBoard');
  const view = getCurrentView();
  const historicalAlerts = (view.historical || []).filter(item => item.signal_score > 0).slice(0, 6);
  const newAlerts = (view.today_new || []).filter(item => item.signal_score > 0).slice(0, 6);
  if (!historicalAlerts.length && !newAlerts.length) {{
    container.innerHTML = '<div class="empty-state">当前日期还没有可展示的强信号，等抓取完成后这里会自动刷新。</div>';
    return;
  }}
  const renderCards = (title, items) => `
    <div class="empty-state" style="padding:14px 16px">
      <div style="font-weight:600;margin-bottom:12px">${{title}}（${{items.length}}）</div>
      <div class="signal-board">${{items.map(item => `
        <div class="signal-card ${{item.is_startup ? 'startup' : ''}}" onclick="openStockKlineModal('${{item.code}}')">
          <div class="top">
            <div>
              <div class="name">${{item.name}} <span class="stock-code">${{item.code}}</span></div>
              <div class="meta">现价 ${{item.price.toFixed(2)}} · 启动以来 ${{item.since_gain === null ? '--' : (item.since_gain >= 0 ? '+' : '') + item.since_gain.toFixed(2) + '%'}} </div>
            </div>
            <div style="font-size:12px;color:${{item.is_startup ? '#cf1322' : '#d46b08'}}">${{item.signal_phase}} · 等级 ${{item.signal_grade}} · 综合 ${{item.priority_score || 0}}</div>
          </div>
          <div class="desc"><strong>${{item.signal_summary}}</strong></div>
          <div class="desc" style="margin-top:6px;color:#666">${{item.signal_detail}}</div>
          <div class="desc" style="margin-top:6px;color:#8c8c8c">${{item.leader_summary || item.priority_summary || ''}}</div>
        </div>
      `).join('')}}</div>
    </div>
  `;
  container.innerHTML = `${{newAlerts.length ? renderCards('今日新增强信号', newAlerts) : ''}}${{historicalAlerts.length ? renderCards('历史强信号', historicalAlerts) : ''}}`;
}}

function renderStageFocusBoard() {{
  const container = document.getElementById('stageFocusBoard');
  if (!container) return;
  const stageFocus = getCurrentStageFocus();
  const cards = ['preopen_0915', 'open_0931'].map(key => stageFocus[key]).filter(Boolean);
  if (!cards.length) {{
    container.innerHTML = '<div class="stage-focus-card empty"><div class="stage-title">等待 09:15 / 09:31 快照</div><div class="stage-meta">两段式识别会在盘前和开盘节点自动刷新到这里。</div></div>';
    return;
  }}

  container.innerHTML = cards.map(card => {{
    if (!card.available || !card.leader) {{
      return `
        <div class="stage-focus-card empty">
          <div><span class="stage-tag">${{card.title || '--'}}</span><span class="stage-time">${{card.captured_at || '--'}}</span></div>
          <div class="stage-title">还没有可用结果</div>
          <div class="stage-meta">${{card.summary || '等待自动刷新。'}}</div>
        </div>
      `;
    }}
    return `
      <div class="stage-focus-card">
        <div><span class="stage-tag">${{card.title}}</span><span class="stage-time">${{card.captured_at || '--'}}</span></div>
        <div class="stage-title">${{card.summary}}</div>
        <div class="stage-meta">系统会先聚方向，再给当前龙一候选，方便你在手机里第一眼判断节奏。</div>
        <div class="stage-board">
          <div class="k">当前最强方向</div>
          <div class="v">${{card.board_name || '--'}} <span style="font-size:12px;color:#667085">热度 ${{card.board_score || 0}}</span></div>
          <div class="d">${{card.board_reason || '继续观察'}}</div>
        </div>
        <div class="stage-leader">
          <div class="top">
            <div>
              <div class="name">${{card.leader.name}} <span class="stock-code">${{card.leader.code}}</span></div>
              <div class="sub">${{card.leader.reason_text || '继续观察'}}</div>
            </div>
            <div>${{formatPct(card.leader.chg || 0)}}</div>
          </div>
          <div class="sub">龙头强度 ${{Math.round(card.leader.focus_score || 0)}} · 启动 ${{card.leader.signal_score || 0}} · 综合 ${{Math.round(card.leader.priority_score || 0)}}</div>
        </div>
        <div class="stage-list">
          ${{(card.items || []).slice(0, 3).map(item => `
            <div class="stage-list-item">
              <div>
                <div class="name">${{item.name}} <span class="stock-code">${{item.code}}</span></div>
                <div class="sub">${{item.board_names && item.board_names.length ? item.board_names.slice(0, 2).join(' / ') : (item.industry_name || '未归类方向')}}</div>
              </div>
              <div style="text-align:right">
                <div>${{formatPct(item.chg || 0)}}</div>
                <div class="sub">强度 ${{Math.round(item.focus_score || 0)}}</div>
              </div>
            </div>
          `).join('')}}
        </div>
      </div>
    `;
  }}).join('');
}}

function renderSnapshotBoard() {{
  const container = document.getElementById('snapshotBoard');
  if (!container) return;
  const dateKey = isAllDatesSelected() ? (allDates[allDates.length - 1] || '') : getSelectedDate();
  const loaded = panelDataState.snapshotsLoadedDates.has(dateKey);
  if (!loaded && dateKey) {{
    container.innerHTML = '<div class="empty-state">&#27491;&#22312;&#21152;&#36733;&#24555;&#29031;...</div>';
    loadSnapshotsForDate(dateKey).then(() => renderSnapshotBoard()).catch(() => {{
      container.innerHTML = '<div class="empty-state">&#24555;&#29031;&#21152;&#36733;&#22833;&#36133;&#65292;&#35831;&#31245;&#21518;&#37325;&#35797;&#12290;</div>';
    }});
    return;
  }}
  const sessions = Object.values(getCurrentSnapshots());
  if (!sessions.length) {{
    container.innerHTML = '<div class="empty-state">&#24403;&#21069;&#26085;&#26399;&#26242;&#26080;&#24555;&#29031;&#25968;&#25454;&#65292;&#33258;&#21160;&#20219;&#21153;&#20250;&#22312; 09:15&#12289;09:20&#12289;09:25&#12289;09:31 &#31561;&#33410;&#28857;&#20889;&#20837;&#12290;</div>';
    return;
  }}
  const sortOrder = ['preopen_0915', 'preopen_0920', 'preopen_0925', 'open_0931', 'open_0935', 'early_open', 'open_1000', 'open_1000_confirm', 'pm_1430', 'pm_1445', 'close_1505', 'manual_intraday', 'manual', 'close'];
  sessions.sort((a, b) => {{
    const ai = sortOrder.indexOf(a.session_key);
    const bi = sortOrder.indexOf(b.session_key);
    return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
  }});
  const formatSnapshotReviewRate = (value) => {{
    if (value === undefined || value === null || Number.isNaN(Number(value))) return '--';
    return `${{Number(value).toFixed(1)}}%`;
  }};
  container.innerHTML = `<div class="snapshot-wrap">${{sessions.map(session => {{
    const summary = session.summary || {{}};
    const showItems = (session.items || []).slice(0, 5);
    const hasCloseReview = session.session_key !== 'close_1505' && ((summary.close_hit_count || 0) > 0 || showItems.some(item => item.close_chg !== undefined && item.close_chg !== null));
    return `
      <div class="snapshot-card">
        <div class="title">${{session.title}}</div>
        <div class="meta">&#25235;&#21462;&#26102;&#38388;&#65306;${{session.captured_at || '--'}}</div>
        <div class="summary">
          <div class="item"><strong>${{summary.total || 0}}</strong>&#20837;&#27744;&#25968;</div>
          <div class="item"><strong>${{summary.today_new_count || 0}}</strong>&#20170;&#26085;&#26032;&#22686;</div>
          <div class="item"><strong>${{summary.selected_today_count || 0}}</strong>&#24403;&#26085;&#21629;&#20013;</div>
          <div class="item"><strong>${{summary.auction_strong_count || summary.strong_count || 0}}</strong>&#31454;&#20215;&#24378;&#31080;</div>
          ${{hasCloseReview ? `
          <div class="item"><strong>${{summary.close_hit_count || 0}}</strong>&#21629;&#20013;&#25968;</div>
          <div class="item"><strong>${{summary.close_up_count || 0}}</strong>&#19978;&#28072;&#25968;</div>
          <div class="item"><strong>${{summary.close_limit_up_count || 0}}</strong>&#28072;&#20572;&#25968;</div>
          <div class="item"><strong>${{formatSnapshotReviewRate(summary.close_success_rate)}}</strong>&#25104;&#21151;&#29575;</div>
          ` : ''}}
        </div>
        <div class="snapshot-list">${{showItems.map(item => `
          <div class="snapshot-row">
            <div class="left">
              <div class="name">${{item.name}} <span class="stock-code">${{item.code}}</span></div>
              <div class="sub">${{item.pool_group === 'today_new' ? '&#20170;&#26085;&#26032;&#22686;' : '&#21382;&#21490;&#27744;'}} / &#24378;&#24230; ${{item.leader_score || 0}} / ${{item.industry_name || '--'}}${{item.is_mainline_industry ? ' / &#20027;&#32447;' : ''}}</div>
              <div class="sub">${{gradeBadge(item.signal_grade || item.confirm_1000_grade)}}${{actionBadge(item.main_force_action_code, item.main_force_action_short || item.main_force_action_label)}}${{riskBadge(item.risk_score, item.risk_level)}}</div>
              <div class="sub">${{item.auction_chg === undefined || item.auction_chg === null ? '' : `&#31454;&#20215; ${{item.auction_chg >= 0 ? '+' : ''}}${{item.auction_chg.toFixed(2)}}%`}}${{item.open_chg_0931 === undefined || item.open_chg_0931 === null ? '' : ` / 09:31 ${{item.open_chg_0931 >= 0 ? '+' : ''}}${{item.open_chg_0931.toFixed(2)}}%`}}${{item.open_chg_1000 === undefined || item.open_chg_1000 === null ? '' : ` / 10:00 ${{item.open_chg_1000 >= 0 ? '+' : ''}}${{item.open_chg_1000.toFixed(2)}}%`}}</div>
              <div class="sub">${{item.close_price === undefined || item.close_price === null ? '' : `&#25910;&#30424; ${{item.close_price.toFixed(2)}} / ${{formatPct(item.close_chg)}}`}}</div>
              <div class="sub">${{item.auction_amount ? `&#31454;&#20215;&#37329;&#39069;${{formatAmountShort(item.auction_amount)}}` : '&#31454;&#20215;&#37329;&#39069;--'}} / &#28909;&#24230; ${{getAuctionHeatLabel(item)}}${{item.auction_tags && item.auction_tags.length ? ` / ${{item.auction_tags.join(' / ')}}` : ''}}</div>
            </div>
            <div class="right">
              <div>${{item.price ? item.price.toFixed(2) : '--'}}</div>
              <div>${{formatPct(item.chg)}}</div>
            </div>
          </div>
        `).join('')}}</div>
      </div>
    `;
  }}).join('')}}</div>`;
}}
function renderAll() {{
  renderStageFocusBoard();
  renderSnapshotBoard();
  renderSignalBoard();
  renderOverviewDetailPanel();
  if (getActiveSection() === 'table') {{
    renderTable();
    renderMobileStockListFromRenderedTable();
  }}
  applyMobileColumnsMode();
  syncMobileFilterControls();
}}

function renderInitialLoadingState() {{
  const ids = ['signalBoard', 'snapshotBoard', 'tbody', 'mobileStockList', 'overviewDetailList'];
  ids.forEach(id => {{
    const el = document.getElementById(id);
    if (!el) return;
    if (id === 'tbody') {{
      el.innerHTML = '<tr><td colspan="13" style="padding:24px;color:#667085;text-align:center">正在加载数据...</td></tr>';
    }} else {{
      el.innerHTML = '<div class="empty-state">加载中...</div>';
    }}
  }});
  const countEl = document.getElementById('showCount');
  updateTableCount(0, 0);
}}

async function initializePanelPage() {{
  initSectionFromHash();
  renderInitialLoadingState();
  applyMobileColumnsMode();
  try {{
    await loadPanelCoreData(allDates[allDates.length - 1] || '', false);
    applyUrlPreset();
    Object.assign(tableState, captureTableState());
    renderAll();
    if (getActiveSection() === 'table') {{
      await ensureTableDataReady();
      renderAll();
      await openUrlStockDetailIfNeeded();
    }}
  }} catch (err) {{
    const tbody = document.getElementById('tbody');
    if (tbody) tbody.innerHTML = '<tr><td colspan="13" style="padding:24px;color:#cf1322;text-align:center">数据加载失败，请稍后刷新重试。</td></tr>';
  }}
  fetchUpdateStatus();
  window.setInterval(fetchUpdateStatus, 10000);
  document.addEventListener('visibilitychange', () => {{
    if (!document.hidden) fetchUpdateStatus();
  }});
}}

initializePanelPage();
</script>
<script src="/app_update.js" defer></script>
</body>
</html>"""

panel_html = html

news_cards_cls = "".join(
    f"""
    <article class="news-item">
      <div class="news-source">财联社电报 · {item.get('date', '')} {item.get('time', '')}</div>
      <h3>{item.get('title', '')}</h3>
      <p>{item.get('content', '')}</p>
    </article>
    """
    for item in market_news.get("cls", [])[:12]
)
news_cards_em = "".join(
    f"""
    <article class="news-item">
      <div class="news-source">市场快讯 · {item.get('time', '')}</div>
      <h3>{item.get('title', '')}</h3>
      <p>{item.get('summary', '')}</p>
      <a href="{item.get('link', '#')}" target="_blank" rel="noreferrer">查看原文</a>
    </article>
    """
    for item in market_news.get("em", [])[:12]
)

news_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>最新资讯</title>
<style>
*{{box-sizing:border-box}}
body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;background:#f3f5f7;color:#1f2937}}
.shell{{max-width:1320px;margin:0 auto;padding:24px}}
.topbar{{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:20px}}
.back{{text-decoration:none;color:#1677ff;font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}}
.band{{background:#fff;border-radius:10px;padding:18px 20px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.band h2{{margin:0 0 6px;font-size:18px}}
.sub{{color:#667085;font-size:13px;margin-bottom:14px}}
.news-list{{display:flex;flex-direction:column;gap:12px}}
.news-item{{padding:14px 14px;border:1px solid #edf2f7;border-radius:8px;background:#fbfdff}}
.news-item h3{{margin:0 0 8px;font-size:15px;line-height:1.5}}
.news-item p{{margin:0;color:#475467;font-size:13px;line-height:1.6}}
.news-source{{font-size:12px;color:#667085;margin-bottom:8px}}
.news-item a{{display:inline-block;margin-top:8px;color:#1677ff;text-decoration:none;font-size:13px}}
.mobile-bottom-nav{{display:none}}
@media (max-width:900px){{.grid{{grid-template-columns:1fr}} .shell{{padding:16px 16px 96px}} .mobile-bottom-nav{{position:fixed;left:12px;right:12px;bottom:12px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;padding:8px;background:rgba(16,24,40,.94);backdrop-filter:blur(14px);border-radius:16px;box-shadow:0 16px 32px rgba(15,23,42,.22);z-index:40}} .mobile-bottom-nav a{{display:flex;align-items:center;justify-content:center;min-height:44px;padding:8px 6px;border-radius:12px;text-decoration:none;font-size:12px;font-weight:600;text-align:center;color:#cbd5e1;background:transparent}} .mobile-bottom-nav a.primary{{background:#fff;color:#172033}}}}
</style>
</head>
<body>
<div class="shell">
  <div class="topbar">
    <div>
      <h1 style="margin:0;font-size:24px">最新资讯</h1>
      <div class="sub">更新时间：{market_news.get("updated_at", "--")} · 用于总导航页快速查看市场动态</div>
    </div>
    <a class="back" href="/index.html">返回总导航</a>
  </div>
  <div class="grid">
    <section class="band">
      <h2>财联社电报</h2>
      <div class="news-list">{news_cards_cls or '<div class="sub">暂无资讯</div>'}</div>
    </section>
    <section class="band">
      <h2>市场快讯</h2>
      <div class="news-list">{news_cards_em or '<div class="sub">暂无资讯</div>'}</div>
    </section>
  </div>
</div>
<nav class="mobile-bottom-nav" aria-label="移动端底部导航">
  <a class="primary" href="/index.html">首页</a>
  <a href="/panel.html#overview">看板</a>
  <a href="/panel.html#table">股票池</a>
  <a href="/mx.html">AI投顾</a>
</nav>
<script src="/app_update.js" defer></script>
</body>
</html>"""

latest_news_titles = market_news.get("cls", [])[:4] or market_news.get("em", [])[:4]
latest_news_preview = "".join(
    f"<li>{item.get('title', '')}</li>"
    for item in latest_news_titles
)

def load_morning_news():
    """读取今日早报JSON，返回新闻标题列表"""
    morning_json = os.path.join(BASE_DIR, "morning_news.json")
    if os.path.isfile(morning_json):
        with open(morning_json, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

morning_data = load_morning_news()
morning_titles = morning_data.get("titles", [])
morning_news_preview = "".join(
    f"<li>{title[:80]}</li>"
    for title in morning_titles[:5]
)


def build_portal_stage_focus_html(stage_focus_map):
    cards = []
    for key in ("preopen_0915", "open_0931"):
        card = (stage_focus_map or {}).get(key, {})
        if not card:
            continue
        if not card.get("available") or not card.get("leader"):
            cards.append(
                f"""
                <div class="portal-stage-card">
                  <div><span class="portal-stage-tag">{card.get("title", "--")}</span><span class="portal-stage-time">{card.get("captured_at", "--")}</span></div>
                  <div class="portal-stage-title">等待自动刷新</div>
                  <div class="portal-stage-sub">{card.get("summary", "该时点还没有可用数据。")}</div>
                </div>
                """
            )
            continue
        leader = card["leader"]
        cards.append(
            f"""
            <div class="portal-stage-card">
              <div><span class="portal-stage-tag">{card.get("title", "--")}</span><span class="portal-stage-time">{card.get("captured_at", "--")}</span></div>
              <div class="portal-stage-title">{card.get("board_name", "--")}</div>
              <div class="portal-stage-sub">{card.get("summary", "")}</div>
              <div class="portal-stage-leader">
                <strong>{leader.get("name", "--")} {leader.get("code", "")}</strong>
                <span>强度 {round(leader.get("focus_score", 0))} · {leader.get("reason_text", "继续观察")}</span>
              </div>
            </div>
            """
        )
    return "".join(cards) or '<div class="portal-stage-card"><div class="portal-stage-title">等待 09:15 / 09:31 快照</div><div class="portal-stage-sub">两段式识别结果会自动出现在这里。</div></div>'


portal_stage_focus_html = build_portal_stage_focus_html(stage_focus_views.get(latest_date, {}))


def build_portal_bull_html(items):
    cards = []
    for item in (items or [])[:4]:
        code = item.get("code", "")
        cards.append(
            f"""
            <a class="portal-bull-item" href="/panel.html?signal=bull&code={code}#table">
              <div class="top">
                <strong>{item.get("name", "--")} <span>{item.get("code", "")}</span></strong>
                <b>{item.get("bull_score", 0)}</b>
              </div>
              <div class="sub">{item.get("bull_summary", item.get("leader_summary", "继续观察"))}</div>
              <div class="meta">{item.get("industry_name", "--")}{' · 主线' if item.get("is_mainline_industry") else ''} · 龙头 {item.get("leader_score", 0)} · 风险 {item.get("risk_score", 0)}</div>
            </a>
            """
        )
    if not cards:
        return '<div class="portal-bull-empty">当前还没有牛股候选，后面会随着竞价和开盘承接自动补出来。</div>'
    return "".join(cards)


portal_bull_html = build_portal_bull_html(alerts_payload.get("bull_items", []))

portal_html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;background:#f3f5f7;color:#111827}
.shell{max-width:1240px;margin:0 auto;padding:24px}
.hero{background:#101828;color:#fff;border-radius:16px;padding:28px 30px;margin-bottom:18px}
.hero h1{margin:0;font-size:30px}
.hero p{margin:10px 0 0;color:#cbd5e1;max-width:760px;line-height:1.7;font-size:14px}
.version-row{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
.version-pill{display:inline-flex;align-items:center;min-height:30px;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.12);font-size:12px;color:#e2e8f0}
.license-status{display:flex;align-items:center;justify-content:center;gap:8px;min-height:38px;margin-top:18px;padding:9px 14px;border-radius:12px;background:#fff;border:1px solid #e4e7ec;color:#344054;font-size:13px;font-weight:700;box-shadow:0 1px 3px rgba(16,24,40,.06)}
.license-status b{color:#d9232e}
.license-status.expired b{color:#b42318}
.license-status.admin b{color:#175cd3}
.hero-stats{display:grid;grid-template-columns:repeat(4,minmax(120px,1fr));gap:12px;margin-top:20px}
.hero-stat{display:block;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:14px 16px;text-decoration:none;color:#fff;transition:.18s}
.hero-stat:hover{transform:translateY(-1px);background:rgba(255,255,255,.1)}
.hero-stat strong{display:block;font-size:24px}
.hero-stat span{display:block;font-size:12px;color:#cbd5e1;margin-top:6px}
.hero-stat-static{cursor:default}
.hero-stat-static:hover{transform:none;background:rgba(255,255,255,.06)}
.layout{display:grid;grid-template-columns:1fr 320px;gap:18px}
.panel{background:#fff;border-radius:14px;padding:18px 20px;box-shadow:0 1px 3px rgba(16,24,40,.08)}
.panel h2{margin:0;font-size:18px}
.sub{font-size:13px;color:#667085;line-height:1.6}
.nav-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:14px}
.nav-card{border:1px solid #eaecf0;border-radius:12px;padding:16px;background:#fcfcfd}
.nav-card h3{margin:0;font-size:16px}
.nav-card p{margin:8px 0 0;font-size:13px;line-height:1.6;color:#475467}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.btn{display:inline-flex;align-items:center;justify-content:center;height:40px;padding:0 14px;border-radius:10px;text-decoration:none;font-size:14px;font-weight:600;border:1px solid transparent;cursor:pointer}
.btn.primary{background:#1677ff;color:#fff}
.btn.ghost{background:#fff;color:#101828;border-color:#d0d5dd}
.rhythm{display:flex;flex-direction:column;gap:10px;margin-top:14px}
.rhythm-item{display:flex;justify-content:space-between;gap:12px;padding:12px 14px;border-radius:12px;background:#f8fafc;border:1px solid #eaecf0}
.rhythm-item .meta{font-size:12px;color:#667085;margin-top:4px}
.pulse-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:14px}
.pulse-box{padding:14px 16px;border-radius:12px;background:#f8fafc;border:1px solid #e2e8f0}
.pulse-box strong{display:block;font-size:24px}
.pulse-box span{display:block;font-size:12px;color:#667085;margin-top:6px}
.status-note{font-size:13px;color:#475467;margin-top:14px}
.news-list{display:flex;flex-direction:column;gap:10px;margin-top:14px}
.news-item{padding:12px 14px;border:1px solid #edf2f7;border-radius:12px;background:#fbfdff}
.news-item div{font-size:13px;line-height:1.6;color:#344054}
.news-item span{display:block;font-size:12px;color:#667085;margin-bottom:4px}
.morning-preview{margin-top:12px;padding:12px 14px;border-radius:12px;background:#f8fafc;border:1px solid #e5e7eb}
.morning-preview strong{display:block;font-size:13px;color:#101828}
.morning-preview ul{margin:8px 0 0 18px;padding:0}
.morning-preview li{font-size:12px;line-height:1.6;color:#667085;margin:4px 0}
.portal-stage-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:18px}
.portal-stage-card{padding:14px 16px;border-radius:12px;background:#f8fafc;border:1px solid #e5e7eb}
.portal-stage-tag{display:inline-flex;align-items:center;min-height:24px;padding:0 10px;border-radius:999px;background:#e8f3ff;color:#0958d9;font-size:12px;font-weight:700}
.portal-stage-time{font-size:12px;color:#667085;margin-left:8px}
.portal-stage-title{margin-top:10px;font-size:17px;font-weight:700;color:#101828}
.portal-stage-sub{margin-top:6px;font-size:12px;color:#667085;line-height:1.6}
.portal-stage-leader{display:flex;flex-direction:column;gap:4px;margin-top:12px;padding:12px;border-radius:10px;background:#fff;border:1px solid #e5e7eb}
.portal-stage-leader strong{font-size:14px;color:#101828}
.portal-stage-leader span{font-size:12px;color:#667085}
.portal-bull-list{display:flex;flex-direction:column;gap:10px;margin-top:14px}
.portal-bull-item{display:block;padding:12px 14px;border-radius:12px;background:#f8fafc;border:1px solid #e5e7eb;text-decoration:none;color:#101828}
.portal-bull-item .top{display:flex;align-items:center;justify-content:space-between;gap:12px}
.portal-bull-item strong{font-size:14px}
.portal-bull-item strong span{font-size:12px;color:#667085;font-weight:500;margin-left:6px}
.portal-bull-item b{font-size:18px;color:#175cd3}
.portal-bull-item .sub{margin-top:6px}
.portal-bull-item .meta{margin-top:6px;font-size:12px;color:#667085;line-height:1.5}
.portal-bull-empty{margin-top:14px;padding:12px 14px;border-radius:12px;background:#f8fafc;border:1px dashed #d0d5dd;font-size:13px;color:#667085;line-height:1.6}
.mobile-quick-grid{display:none}
.quick-card{display:flex;flex-direction:column;justify-content:space-between;min-height:108px;padding:16px;border-radius:14px;background:#fff;color:#111827;text-decoration:none;box-shadow:0 1px 3px rgba(16,24,40,.08)}
.quick-card strong{font-size:16px}
.quick-card span{font-size:12px;line-height:1.6;color:#667085;margin-top:8px}
.mobile-bottom-nav{display:none}
@media (max-width:1024px){.layout{grid-template-columns:1fr}.hero-stats{grid-template-columns:repeat(2,minmax(0,1fr))}.nav-grid{grid-template-columns:1fr}.shell{padding:16px}}
@media (max-width:768px){body{padding-bottom:88px}.shell{padding:12px 12px 96px}.hero{padding:22px 20px;border-radius:14px}.hero h1{font-size:24px}.hero p{font-size:13px;line-height:1.6}.version-row{gap:8px}.version-pill{font-size:11px;padding:6px 10px}.hero-stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.hero-stat{padding:12px}.hero-stat strong{font-size:20px}.portal-stage-grid{grid-template-columns:1fr}.mobile-quick-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0 0 18px}.portal-rhythm-panel,.portal-refresh-panel,.portal-news-panel{display:none}.mobile-bottom-nav{position:fixed;left:12px;right:12px;bottom:12px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;padding:8px;background:rgba(16,24,40,.94);backdrop-filter:blur(14px);border-radius:16px;box-shadow:0 16px 32px rgba(15,23,42,.22);z-index:40}.mobile-bottom-nav a{display:flex;align-items:center;justify-content:center;min-height:44px;padding:8px 6px;border-radius:12px;text-decoration:none;font-size:12px;font-weight:600;text-align:center;color:#cbd5e1;background:transparent}.mobile-bottom-nav a.primary{background:#fff;color:#172033}}
</style>
<style id="role-gate-style">html:not(.mx-admin) [data-admin-only]{display:none!important}</style>
</head>
<body>
<div class="shell">
  <section class="hero">
    <h1>__H1__</h1>
    <p>__HERO_DESC__</p>
    <div class="version-row">
      <span class="version-pill">数据构建 __WEB_BUILD_AT__</span>
      <span class="version-pill">数据交易日 __DATA_TRADE_DATE__</span>
    </div>
    <div class="hero-stats">
      <a class="hero-stat" href="/panel.html#table"><strong>__POOL_COUNT__</strong><span>__POOL_LABEL__</span></a>
      <a class="hero-stat" href="/panel.html?grade=sa#table"><strong>__SA_COUNT__</strong><span>__SA_LABEL__</span></a>
      <a class="hero-stat" href="/panel.html?signal=recent_startup#table"><strong>__EARLY_COUNT__</strong><span>__EARLY_LABEL__</span></a>
      <div class="hero-stat hero-stat-static"><strong id="realtimeBjTime">__UPDATED_AT__</strong><span>__UPDATED_LABEL__</span></div>
    </div>
  </section>

  <div class="mobile-quick-grid" aria-label="移动端快捷入口">
    <a class="quick-card" href="/panel.html#overview"><strong>总览</strong><span>看强度、吸筹、风险和重点预览。</span></a>
    <a class="quick-card" href="/panel.html#table"><strong>股票池</strong><span>直接进池子筛选、排序和盯重点票。</span></a>
    <a class="quick-card" href="/news.html"><strong>资讯</strong><span>单独看最新快讯，不跟监控页混在一起。</span></a>
    <a class="quick-card" href="/panel.html#snapshots"><strong>快照</strong><span>盘前、开盘、盘中节点分开看。</span></a>
    <a class="quick-card" href="/mx.html"><strong>AI投顾</strong><span>资讯、数据、选股和自选在一页里直达。</span></a>
  </div>

  <div class="layout">
    <div class="panel portal-nav-panel">
      <h2>__NAV_H2__</h2>
      <div class="sub">__NAV_SUB__</div>
      <div class="nav-grid">
        <article class="nav-card">
          <h3>__PANEL_TITLE__</h3>
          <p>__PANEL_DESC__</p>
          <div class="actions">
            <a class="btn primary" href="/panel.html#overview">__OPEN_PANEL__</a>
            <a class="btn ghost" href="/panel.html#table">__POOL_PAGE__</a>
          </div>
        </article>
        <article class="nav-card">
          <h3>__NEWS_TITLE__</h3>
          <p>__NEWS_DESC__</p>
          <div class="actions">
            <a class="btn primary" href="/news.html">__OPEN_NEWS__</a>
          </div>
        </article>
        <article class="nav-card">
          <h3>__MORNING_TITLE__</h3>
          <p>__MORNING_DESC__</p>
          <div class="morning-preview">
            <strong>__MORNING_PREVIEW_TITLE__</strong>
            <ul>__MORNING_PREVIEW_ITEMS__</ul>
          </div>
          <div class="actions">
            <a class="btn ghost" href="/morning.html">__OPEN_MORNING__</a>
          </div>
        </article>
        <article class="nav-card">
          <h3>AI投顾中台</h3>
          <p>把AI资讯、金融数据、智能选股和自选股集中到一个手机也顺手的入口。</p>
          <div class="actions">
            <a class="btn ghost" href="/mx.html">打开AI投顾</a>
          </div>
        </article>
        <article class="nav-card" data-admin-only>
          <h3>用户授权管理</h3>
          <p>查看注册用户、授权有效期、设备绑定和登录情况，并进行延期或解绑。</p>
          <div class="actions">
            <a class="btn ghost" href="/admin.html">打开管理</a>
          </div>
        </article>
      </div>
      <div class="portal-stage-grid">__STAGE_FOCUS_PANEL__</div>

      <div class="portal-rhythm-panel">
        <h2 style="margin-top:22px">__RHYTHM_H2__</h2>
        <div class="rhythm">
          <div class="rhythm-item">
            <div>
              <strong>09:25 __PREOPEN__</strong>
              <div class="meta">__PREOPEN_DESC__</div>
            </div>
            <a class="btn ghost" href="/panel.html#snapshots">__ENTER__</a>
          </div>
          <div class="rhythm-item">
            <div>
              <strong>09:31 __OPEN__</strong>
              <div class="meta">__OPEN_DESC__</div>
            </div>
            <a class="btn ghost" href="/panel.html#snapshots">__ENTER__</a>
          </div>
          <div class="rhythm-item">
            <div>
              <strong>__CLOSE_SIGNAL__</strong>
              <div class="meta">__CLOSE_SIGNAL_DESC__</div>
            </div>
            <a class="btn ghost" href="/panel.html#signals">__ENTER__</a>
          </div>
        </div>
      </div>
    </div>

    <div style="display:flex;flex-direction:column;gap:18px">
      <section class="panel portal-bull-panel">
        <h2>__BULL_H2__</h2>
        <div class="sub">__BULL_DESC__</div>
        <div class="portal-bull-list">__BULL_ITEMS__</div>
      </section>

      <section class="panel portal-news-panel">
        <h2>__NEWS_SUMMARY_H2__</h2>
        <div class="news-list">__NEWS_ITEMS__</div>
      </section>
    </div>
  </div>

  <nav class="mobile-bottom-nav" aria-label="移动端底部导航">
    <a class="primary" href="/index.html">首页</a>
    <a href="/panel.html#table">股票池</a>
    <a href="/news.html">资讯</a>
    <a href="/panel.html#snapshots">快照</a>
    <a href="/mx.html">AI投顾</a>
  </nav>
  <div id="licenseStatus" class="license-status">授权状态加载中</div>
</div>
<script>
async function applyRoleGate() {
  try {
    const resp = await fetch('/api/auth/me', { cache: 'no-store', credentials: 'include' });
    const data = await resp.json();
    if (data && data.user && data.user.is_admin) {
      document.documentElement.classList.add('mx-admin');
    }
    renderLicenseStatus(data && data.user);
  } catch (err) {}
}
applyRoleGate();

function renderLicenseStatus(user) {
  const el = document.getElementById('licenseStatus');
  if (!el) return;
  el.className = 'license-status';
  if (!user) {
    el.innerHTML = '<span>授权状态</span><b>未登录</b>';
    return;
  }
  if (user.is_admin) {
    el.classList.add('admin');
    el.innerHTML = '<span>授权状态</span><b>内部版</b>';
    return;
  }
  if (user.expired) {
    el.classList.add('expired');
    el.innerHTML = '<span>授权状态</span><b>已到期，请续费</b>';
    return;
  }
  const planText = user.plan === 'trial' ? '试用版' : '正式版';
  const days = Number.isFinite(Number(user.days_left)) ? Number(user.days_left) : null;
  el.innerHTML = `<span>授权状态</span><b>${planText}${days === null ? '' : ` · 剩余 ${days} 天`}</b>`;
}

function renderPortalUpdateStatus(status) {
  const text = document.getElementById('portalUpdateStatusText');
  if (!text) return;
  const buttons = document.querySelectorAll('.update-action-btn');
  buttons.forEach(btn => btn.disabled = !!status.running);
  if (status.running) {
    text.textContent = `__STATUS_RUNNING__ ${status.last_started || '--'}`;
    return;
  }
  text.textContent = `__STATUS_PREFIX__${status.last_message || '__STATUS_EMPTY__'} · ${status.last_finished || '--'}`;
}

async function fetchPortalUpdateStatus() {
  try {
    const resp = await fetch('/api/update-status', { cache: 'no-store' });
    if (!resp.ok) return;
    const status = await resp.json();
    renderPortalUpdateStatus(status);
  } catch (err) {
    const text = document.getElementById('portalUpdateStatusText');
    if (text) text.textContent = '__STATUS_ERROR__';
  }
}

function renderRealtimeBeijingTime() {
  const el = document.getElementById('realtimeBjTime');
  if (!el) return;
  const now = new Date();
  const text = now.toLocaleString('zh-CN', {
    timeZone: 'Asia/Shanghai',
    hour12: false,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  }).replace(/\\//g, '-');
  el.textContent = text;
}

async function triggerManualUpdate(session = 'manual_intraday') {
  document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = true);
  try {
    const resp = await fetch('/api/manual-update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'refresh_intraday', session })
    });
    const payload = await resp.json();
    renderPortalUpdateStatus(payload.status || { running: false, last_message: payload.message });
    if (resp.ok) {
      window.setTimeout(() => window.location.reload(), 12000);
    } else {
      document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = false);
    }
  } catch (err) {
    const text = document.getElementById('portalUpdateStatusText');
    if (text) text.textContent = '__STATUS_MANUAL_FAIL__';
    document.querySelectorAll('.update-action-btn').forEach(btn => btn.disabled = false);
  }
}

renderRealtimeBeijingTime();
window.setInterval(renderRealtimeBeijingTime, 1000);
fetchPortalUpdateStatus();
window.setInterval(fetchPortalUpdateStatus, 10000);
</script>
<script src="/app_update.js" defer></script>
</body>
</html>"""
portal_html = (
    portal_html
    .replace('__TITLE__', '\u6295\u8d44\u5bfc\u822a\u9875')
    .replace('__H1__', '\u6295\u8d44\u5bfc\u822a\u9875')
    .replace('__HERO_DESC__', '\u9996\u9875\u53ea\u4fdd\u7559\u6838\u5fc3\u5165\u53e3\u548c\u5f53\u524d\u76d1\u63a7\u6458\u8981\uff0c\u8be6\u7ec6\u5185\u5bb9\u8fdb\u5165\u76d1\u63a7\u770b\u677f\u518d\u5c55\u5f00\u3002')
    .replace('__POOL_LABEL__', '\u5f53\u524d\u76d1\u63a7\u6c60')
    .replace('__SA_LABEL__', 'S/A \u542f\u52a8')
    .replace('__EARLY_LABEL__', '\u8fd13\u5929\u9996\u6b21\u542f\u52a8')
    .replace('__UPDATED_LABEL__', '\u5b9e\u65f6\u5317\u4eac\u65f6\u95f4')
    .replace('__WEB_VERSION__', web_version)
    .replace('__WEB_BUILD_AT__', web_build_at)
    .replace('__DATA_TRADE_DATE__', data_trade_date)
    .replace('__NAV_H2__', '\u5bfc\u822a\u5165\u53e3')
    .replace('__NAV_SUB__', '\u9996\u9875\u53ea\u653e\u5165\u53e3\uff0c\u660e\u7ec6\u9875\u518d\u5c55\u5f00\u770b\u3002')
    .replace('__PANEL_TITLE__', '\u76d1\u63a7\u9762\u677f')
    .replace('__PANEL_DESC__', '\u603b\u89c8\u3001\u5f3a\u4fe1\u53f7\u3001\u5feb\u7167\u3001\u80a1\u7968\u6c60\u548c\u8fd0\u7ef4\u90fd\u5728\u8fd9\u91cc\u3002')
    .replace('__OPEN_PANEL__', '\u6253\u5f00\u9762\u677f')
    .replace('__POOL_PAGE__', '\u80a1\u7968\u6c60')
    .replace('__NEWS_TITLE__', '\u6700\u65b0\u8d44\u8baf')
    .replace('__NEWS_DESC__', '\u8d22\u8054\u793e\u548c\u4e1c\u65b9\u8d22\u5bcc\u5feb\u8baf\uff0c\u9002\u5408\u76d8\u524d\u5feb\u901f\u626b\u9898\u6750\u3002')
    .replace('__OPEN_NEWS__', '\u6253\u5f00\u8d44\u8baf')
    .replace('__MORNING_TITLE__', '\u4eca\u65e5\u65e9\u62a5')
    .replace('__MORNING_DESC__', '\u76d8\u524d\u6458\u8981\u3001\u70ed\u70b9\u548c\u91cd\u70b9\u80a1\u7968\u6982\u89c8\u3002')
    .replace('__MORNING_PREVIEW_TITLE__', '\u4eca\u65e9\u6458\u8981')
    .replace('__MORNING_PREVIEW_ITEMS__', morning_news_preview or '<li>\u6682\u65e0\u4eca\u65e9\u6458\u8981\uff0c09:00 \u81ea\u52a8\u5237\u65b0\u540e\u4f1a\u51fa\u73b0\u5728\u8fd9\u91cc\u3002</li>')
    .replace('__OPEN_MORNING__', '\u6253\u5f00\u65e9\u62a5')
    .replace('__OPS_TITLE__', '\u8fd0\u7ef4\u5165\u53e3')
    .replace('__OPS_DESC__', '\u624b\u52a8\u66f4\u65b0\u3001\u72b6\u6001\u68c0\u67e5\u3001\u4efb\u52a1\u65e5\u5fd7\u3002')
    .replace('__OPEN_OPS__', '\u6253\u5f00\u8fd0\u7ef4')
    .replace('__STAGE_FOCUS_PANEL__', portal_stage_focus_html)
    .replace('__RHYTHM_H2__', '\u76d8\u524d\u8282\u594f')
    .replace('__PREOPEN__', '\u7ade\u4ef7\u6c60')
    .replace('__PREOPEN_DESC__', '\u5148\u7b5b\u7ade\u4ef7\u6da8\u5e45\u3001\u7ade\u4ef7\u989d\u548c\u6d3b\u8dc3\u5ea6\u3002')
    .replace('__OPEN__', '\u5f00\u76d8\u786e\u8ba4')
    .replace('__OPEN_DESC__', '\u786e\u8ba4\u662f\u5426\u8f83\u7ade\u4ef7\u7ee7\u7eed\u52a0\u5f3a\uff0c\u8fc7\u6ee4\u865a\u5f3a\u3002')
    .replace('__CLOSE_SIGNAL__', '\u6536\u76d8\u770b\u5f3a\u4fe1\u53f7')
    .replace('__CLOSE_SIGNAL_DESC__', '\u56de\u770b\u6a2a\u76d8\u7a81\u7834\u3001\u653e\u91cf\u542f\u52a8\u548c\u81ea\u9009\u4ee5\u6765\u6da8\u5e45\u3002')
    .replace('__ENTER__', '\u8fdb\u5165')
    .replace('__BULL_H2__', '\u725b\u80a1\u5019\u9009')
    .replace('__BULL_DESC__', '\u4f18\u5148\u770b\u4e3b\u7ebf\u3001\u627f\u63a5\u548c\u98ce\u9669\u4e09\u8005\u76f8\u5bf9\u5747\u8861\u7684\u524d\u6392\u5f3a\u7968\u3002')
    .replace('__PULSE_H2__', '\u76d8\u9762\u8109\u640f')
    .replace('__S_LABEL__', 'S\u7ea7\u542f\u52a8')
    .replace('__A_LABEL__', 'A\u7ea7\u542f\u52a8')
    .replace('__B_LABEL__', 'B\u7ea7\u5f02\u52a8')
    .replace('__RECENT_LABEL__', '\u8fd13\u5929\u9996\u6b21\u542f\u52a8')
    .replace('__REFRESH_H2__', '\u624b\u52a8\u5feb\u5237')
    .replace('__REFRESH_DESC__', '\u9700\u8981\u65f6\u5728\u8fd9\u91cc\u8865\u6293\uff0c\u4e0d\u518d\u628a\u6309\u94ae\u585e\u6ee1\u9996\u9875\u3002')
    .replace('__MANUAL__', '\u624b\u52a8')
    .replace('__MANUAL_INTRADAY__', '\u624b\u52a8\u76d8\u4e2d')
    .replace('__STATUS_WAIT__', '\u72b6\u6001\uff1a\u7b49\u5f85\u67e5\u8be2')
    .replace('__NEWS_SUMMARY_H2__', '\u8d44\u8baf\u6458\u8981')
    .replace('__STATUS_RUNNING__', '\u72b6\u6001\uff1a\u6b63\u5728\u66f4\u65b0\uff0c\u5f00\u59cb\u4e8e')
    .replace('__STATUS_PREFIX__', '\u72b6\u6001\uff1a')
    .replace('__STATUS_EMPTY__', '\u672a\u6267\u884c\u66f4\u65b0')
    .replace('__STATUS_ERROR__', '\u72b6\u6001\uff1a\u65e0\u6cd5\u83b7\u53d6\u66f4\u65b0\u72b6\u6001')
    .replace('__STATUS_MANUAL_FAIL__', '\u72b6\u6001\uff1a\u624b\u52a8\u66f4\u65b0\u5931\u8d25')
    .replace('__POOL_COUNT__', str(len(stocks_enriched)))
    .replace('__SA_COUNT__', str(s_count + a_count))
    .replace('__EARLY_COUNT__', str(len(recent_startups)))
    .replace('__UPDATED_AT__', web_build_at)
    .replace('__S_COUNT__', str(s_count))
    .replace('__A_COUNT__', str(a_count))
    .replace('__B_COUNT__', str(b_count))
    .replace('__RECENT_COUNT__', str(len(recent_startups)))
    .replace('__BULL_ITEMS__', portal_bull_html)
    .replace('__NEWS_ITEMS__', ''.join(f'<div class="news-item"><span>\u5e02\u573a\u5feb\u8baf</span><div>{item.get("title", "")}</div></div>' for item in latest_news_titles[:3]) or '<div class="news-item"><div>\u6682\u65e0\u8d44\u8baf</div></div>')
)

with open(PANEL_PATH, "w", encoding="utf-8") as f:
    f.write(panel_html)
with open(NEWS_PATH, "w", encoding="utf-8") as f:
    f.write(news_html)
with open(INDEX_PATH, "w", encoding="utf-8") as f:
    f.write(portal_html)

print(f"页面已生成: {PANEL_PATH}")
print(f"导航已生成: {INDEX_PATH} | 资讯页: {NEWS_PATH}")
print(f"监控股票: {len(stocks_enriched)} 只 | 交易日: {len(all_dates)}")
print(f"启动信号: {len(startup_alerts)} 只 | 平均自选以来涨幅: {f'{avg_since_gain:+.2f}%' if avg_since_gain is not None else '--'}")



