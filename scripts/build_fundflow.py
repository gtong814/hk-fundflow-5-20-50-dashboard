import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import StringIO
from pathlib import Path
import numpy as np
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"
HISTORY_LOCAL_CSV = ROOT / "data" / "ccass_history.csv"

REMOTE_LATEST_JSON = "https://raw.githubusercontent.com/gtong814/hk-ccass-dashboard2/main/data/latest.json"
REMOTE_CCASS_RAW_BASE = "https://raw.githubusercontent.com/gtong814/hk-ccass-alert/main/data"
REMOTE_HISTORY_CSV = f"{REMOTE_CCASS_RAW_BASE}/ccass_history.csv"
REMOTE_HISTORY_JSON_CANDIDATES = [
    f"{REMOTE_CCASS_RAW_BASE}/history_summary.json",
    f"{REMOTE_CCASS_RAW_BASE}/data/history_summary.json",
    "https://raw.githubusercontent.com/gtong814/hk-ccass-alert/main/history_summary.json",
]
REMOTE_HISTORY_CSV_CANDIDATES = [
    REMOTE_HISTORY_CSV,
    f"{REMOTE_CCASS_RAW_BASE}/data/ccass_history.csv",
]
SOUTH_SEATS = {"A00003", "A00004"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

RAW_WATCHLIST = [
    ("02899", "紫金礦業", "黃金/資源"), ("06693", "赤峰黃金", "黃金/資源"),
    ("02800", "盈富基金", "指數 ETF"), ("00700", "騰訊控股", "科技互聯網"),
    ("02276", "康耐特光學", "光學/科技"), ("09988", "阿里巴巴-W", "科技互聯網"),
    ("06160", "百濟神州", "生科醫藥 (HSBIO)"), ("02359", "藥明康德", "生科醫藥 (HSBIO)"),
    ("02269", "藥明生物", "生科醫藥 (HSBIO)"), ("01801", "信達生物", "生科醫藥 (HSBIO)"),
    ("01093", "石藥集團", "生科醫藥 (HSBIO)"), ("01177", "中國生物製藥", "生科醫藥 (HSBIO)"),
    ("03692", "翰森製藥", "生科醫藥 (HSBIO)"), ("01548", "金斯瑞生物科技", "生科醫藥 (HSBIO)"),
    ("09926", "康方生物", "生科醫藥 (HSBIO)"), ("06990", "科倫博泰生物", "生科醫藥 (HSBIO)"),
    ("01530", "三生製藥", "生科醫藥 (HSBIO)"), ("02268", "藥明合聯", "生科醫藥 (HSBIO)"),
    ("09688", "再鼎醫藥", "生科醫藥 (HSBIO)"), ("06618", "京東健康", "生科醫藥 (HSBIO)"),
    ("02228", "晶泰控股", "生科醫藥 (HSBIO)"), ("03696", "英矽智能", "生科醫藥 (HSBIO)"),
    ("09969", "諾誠健華", "生科醫藥 (HSBIO)"), ("00867", "康哲藥業", "生科醫藥 (HSBIO)"),
    ("01099", "國藥控股", "生科醫藥 (HSBIO)"), ("02252", "微創機器人-B", "生科醫藥 (HSBIO)"),
    ("02096", "先聲藥業", "生科醫藥 (HSBIO)"), ("06855", "亞盛醫藥", "生科醫藥 (HSBIO)"),
    ("00241", "阿里健康", "生科醫藥 (HSBIO)"), ("03320", "華潤醫藥", "生科醫藥 (HSBIO)"),
    ("03933", "聯邦制藥", "生科醫藥 (HSBIO)"), ("00853", "微創醫療", "生科醫藥 (HSBIO)"),
    ("01066", "威高股份", "生科醫藥 (HSBIO)"), ("09606", "映恩生物-B", "生科醫藥 (HSBIO)"),
    ("00512", "遠大醫藥", "生科醫藥 (HSBIO)"), ("02526", "德適-B", "生科醫藥 (HSBIO)"),
    ("09880", "優必選", "本體"), ("02432", "越疆", "本體"),
    ("02590", "極智嘉-W", "本體"), ("03275", "微億智造", "本體"),
    ("06600", "臥安機械人", "本體"), ("02563", "樂動機器人", "本體"),
    ("02675", "精鋒醫療-B", "本體"), ("03952", "來福諧波", "零部件"),
    ("02050", "三花智控", "零部件"), ("02692", "兆威機電", "零部件"),
    ("00179", "德昌電機控股", "零部件"), ("00425", "敏實集團", "零部件"),
    ("00558", "力勁科技", "零部件"), ("01316", "耐世特", "零部件"),
    ("01286", "鷹普精密", "零部件"), ("02498", "速騰聚創", "感測器"),
    ("02525", "禾賽-W", "感測器"), ("02382", "舜宇光學科技", "感測器"),
    ("02018", "瑞聲科技", "感測器"), ("01478", "丘鈦科技", "感測器"),
    ("01415", "高偉電子", "感測器"), ("06088", "鴻騰精密", "感測器"),
    ("09660", "地平線機器人-W", "AI晶片"), ("02533", "黑芝麻智能", "AI晶片"),
    ("00020", "商湯-W", "AI晶片"), ("00068", "群核科技", "AI晶片"),
    ("02121", "創新奇智", "AI晶片"), ("06682", "第四範式", "AI晶片"),
    ("06810", "商米科技-W", "AI晶片"), ("01392", "海清智元", "AI晶片"),
    ("01651", "津上機床中國", "自動化"), ("01882", "海天國際", "自動化"),
    ("01157", "中聯重科", "自動化"), ("00631", "三一國際", "自動化"),
    ("00285", "比亞迪電子", "自動化"), ("09868", "小鵬汽車-W", "跨界生態"),
    ("01810", "小米集團-W", "跨界生態"), ("02015", "理想汽車-W", "跨界生態"),
    ("00175", "吉利汽車", "跨界生態"), ("01211", "比亞迪股份", "跨界生態"),
    ("00697", "首程控股", "跨界生態"), ("00992", "聯想集團", "跨界生態"),
    ("01339", "中國人民保險集團", "內險"),
]


def norm_code(val) -> str:
    digits = "".join(ch for ch in str(val) if ch.isdigit())
    return digits.zfill(5) if digits else str(val).strip()


def safe_float(val) -> float | None:
    if val is None or val == "":
        return None
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    if np.isnan(v) or np.isinf(v):
        return None
    return v


def to_millions(val):
    v = safe_float(val)
    if v is None:
        return None
    if abs(v) >= 1_000_000:
        return round(v / 1_000_000, 2)
    if abs(v) >= 100_000:
        return round(v / 1_000, 2)
    return round(v, 2)


def shares_to_millions(shares, price: float | None):
    sh = safe_float(shares)
    px = safe_float(price)
    if sh is None or px is None or px <= 0:
        return None
    return round(sh * px / 1e6, 2)


def build_rotation_tags(c5, c20, c50, n5, n20, price_stale: bool):
    f5 = safe_float(c5 if c5 is not None else n5)
    f20 = safe_float(c20 if c20 is not None else n20)
    f50 = safe_float(c50)

    if f5 is None and f20 is None:
        return "數據不足", "待觀察", "amber", "缺少 CCASS 與北水數據"

    if f20 is None:
        if f5 is not None and f5 > 0:
            return "僅5D參考", "短線回流", "amber", "缺 20D 歷史，暫不判主升"
        if f5 is not None and f5 < 0:
            return "僅5D參考", "弱勢流出", "red", "缺 20D 歷史，5D 偏弱"
        return "僅5D參考", "待觀察", "amber", "缺 20D 歷史，5D 持平"

    stale_suffix = "（停牌/舊價參考）" if price_stale else ""
    if f5 is not None and f5 > 0 and f20 > 0:
        persistence = "持續流入" if (f5 / 5.0) >= (f20 / 20.0) * 0.8 else "流入放緩"
        phase = "主升吸籌" if (f50 is None or f50 >= 0) else "低位換馬"
        return persistence, phase, "green", f"5D 與 20D 同步吸納{stale_suffix}"
    if (f5 or 0.0) > 0 and f20 <= 0:
        return "短線回流", "低位換馬", "amber", f"近 5 日轉正，留意是否一日遊{stale_suffix}"
    if (f5 or 0.0) <= 0 and f20 > 0:
        return "高位退潮", "動能衰減", "red", f"前期有流入，近 5 日轉走資{stale_suffix}"
    return "持續流出", "弱勢流出", "red", f"短中期資金仍偏弱{stale_suffix}"


def build_sectors_summary(rows: list[dict]) -> list[dict]:
    grouped: dict[str, dict] = {}
    for r in rows:
        sec = r.get("sector") or "未分類"
        if sec not in grouped:
            grouped[sec] = {
                "sector": sec,
                "total": 0,
                "persistent_inflow": 0,
                "low_rotation": 0,
                "outflow_or_fade": 0,
                "reference_only_5d": 0,
                "stale_price_count": 0,
                "sum_ccass_5d": 0.0,
                "sum_north_5d": 0.0,
            }
        g = grouped[sec]
        g["total"] += 1
        p = r.get("flow_persistence")
        if p == "持續流入":
            g["persistent_inflow"] += 1
        if r.get("rotation_phase") == "低位換馬":
            g["low_rotation"] += 1
        if p in ("持續流出", "高位退潮"):
            g["outflow_or_fade"] += 1
        if p in ("僅5D參考", "數據不足"):
            g["reference_only_5d"] += 1
        if r.get("price_stale"):
            g["stale_price_count"] += 1
        c5 = safe_float(r.get("ccass_5d"))
        n5 = safe_float(r.get("north_5d"))
        if c5 is not None:
            g["sum_ccass_5d"] = round(g["sum_ccass_5d"] + c5, 2)
        if n5 is not None:
            g["sum_north_5d"] = round(g["sum_north_5d"] + n5, 2)

    return sorted(
        grouped.values(),
        key=lambda x: (x["persistent_inflow"], x["low_rotation"], x["sum_ccass_5d"]),
        reverse=True,
    )


def fetch_prices(codes: list[str]) -> dict[str, float]:
    out = {}
    for i in range(0, len(codes), 36):
        chunk = codes[i : i + 36]
        tickers = [f"{int(c):04d}.HK" for c in chunk if c.isdigit()]
        if not tickers:
            continue
        try:
            df = yf.download(
                tickers,
                period="5d",
                interval="1d",
                progress=False,
                auto_adjust=True,
                threads=True,
            )
            if df is None or df.empty:
                continue
            close = df["Close"] if "Close" in df else df
            if isinstance(close, pd.Series):
                s = close.dropna()
                if not s.empty:
                    px = safe_float(s.iloc[-1])
                    if px and px > 0:
                        out[chunk[0]] = round(px, 2)
            else:
                for c, tk in zip(chunk, tickers):
                    if tk in close.columns:
                        s = close[tk].dropna()
                        if not s.empty:
                            px = safe_float(s.iloc[-1])
                            if px and px > 0:
                                out[c] = round(px, 2)
        except Exception:
            continue
    return out


def fetch_json(url: str) -> dict:
    try:
        r = requests.get(url, timeout=15)
        if not r.ok:
            return {}
        data = r.json()
        return data if isinstance(data, dict) else {"rows": data}
    except Exception:
        return {}


def fetch_csv_text(url: str) -> pd.DataFrame:
    try:
        r = requests.get(url, timeout=12)
        if not r.ok or not r.text.strip():
            return pd.DataFrame()
        return pd.read_csv(StringIO(r.text))
    except Exception:
        return pd.DataFrame()


def parse_ccass_df(df: pd.DataFrame) -> tuple[dict[str, float], dict[str, float], str]:
    if df.empty:
        return {}, {}, ""
    seat_col = next((c for c in ["中央結算系統編號", "participant_id", "seat", "ccass_id"] if c in df.columns), None)
    hold_col = next((c for c in ["持股", "holdings", "shares"] if c in df.columns), None)
    chg_col = next((c for c in ["變動", "change", "diff"] if c in df.columns), None)
    date_col = next((c for c in ["最後持股", "date"] if c in df.columns), None)
    if not seat_col or not hold_col:
        return {}, {}, ""

    work = df.copy()
    work["_seat"] = work[seat_col].astype(str).str.strip().str.upper()
    work["_hold"] = pd.to_numeric(work[hold_col], errors="coerce").fillna(0.0)
    work["_chg"] = pd.to_numeric(work[chg_col], errors="coerce").fillna(0.0) if chg_col else 0.0
    last_date = str(work[date_col].dropna().iloc[-1]) if date_col and not work[date_col].dropna().empty else ""

    hold_map = work.groupby("_seat")["_hold"].sum().to_dict()
    chg_map = work.groupby("_seat")["_chg"].sum().to_dict()
    return hold_map, chg_map, last_date


def _pick_num(d: dict, keys: list[str]):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            v = safe_float(d[k])
            if v is not None:
                return v
    return None


def load_history_windows() -> dict[str, dict[str, float | None]]:
    for url in REMOTE_HISTORY_JSON_CANDIDATES:
        data = fetch_json(url)
        items = data.get("rows") or data.get("stocks") or []
        if isinstance(data, dict) and not items:
            items = [
                {"code": k, **(v if isinstance(v, dict) else {})}
                for k, v in data.items()
                if k != "updated_at"
            ]
        if items:
            out = {}
            for it in items:
                if not isinstance(it, dict):
                    continue
                code = norm_code(it.get("code") or it.get("stock_code") or it.get("ticker") or "")
                if not code:
                    continue
                out[code] = {
                    "north_5d_sh": _pick_num(it, ["north_5d_sh", "south_5d_sh", "north_5d"]),
                    "north_20d_sh": _pick_num(it, ["north_20d_sh", "south_20d_sh", "north_20d"]),
                    "north_50d_sh": _pick_num(it, ["north_50d_sh", "south_50d_sh", "north_50d"]),
                    "ccass_5d_sh": _pick_num(it, ["ccass_5d_sh", "ccass_5d"]),
                    "ccass_20d_sh": _pick_num(it, ["ccass_20d_sh", "ccass_20d"]),
                    "ccass_50d_sh": _pick_num(it, ["ccass_50d_sh", "ccass_50d"]),
                }
            if out:
                return out

    hdf = pd.DataFrame()
    for url in REMOTE_HISTORY_CSV_CANDIDATES:
        hdf = fetch_csv_text(url)
        if not hdf.empty:
            break
    if hdf.empty:
        return {}

    code_col = next((c for c in ["code", "stock_code", "ticker"] if c in hdf.columns), None)
    date_col = next((c for c in ["date", "最後持股"] if c in hdf.columns), None)
    seat_col = next((c for c in ["participant_id", "seat", "中央結算系統編號"] if c in hdf.columns), None)
    hold_col = next((c for c in ["holdings", "持股", "shares"] if c in hdf.columns), None)
    if not all([code_col, date_col, seat_col, hold_col]):
        return {}

    work = hdf.copy()
    work["_code"] = work[code_col].map(norm_code)
    work["_seat"] = work[seat_col].astype(str).str.strip().str.upper()
    work["_hold"] = pd.to_numeric(work[hold_col], errors="coerce").fillna(0.0)
    work["_date"] = pd.to_datetime(work[date_col], errors="coerce")
    work = work.dropna(subset=["_date"]).sort_values("_date")

    result: dict[str, dict[str, float | None]] = {}
    for code, g in work.groupby("_code"):
        dates = sorted(g["_date"].unique())
        if len(dates) < 2:
            continue

        def diff_for_window(days: int, min_gap_days: int) -> tuple[float | None, float | None]:
            latest_d = dates[-1]
            target_d = latest_d - pd.Timedelta(days=days)
            candidates = [d for d in dates if d <= target_d]
            if not candidates:
                return None, None
            base_d = candidates[-1]
            if (latest_d - base_d).days < min_gap_days:
                return None, None
            cur = g[g["_date"] == latest_d].groupby("_seat")["_hold"].sum()
            prev = g[g["_date"] == base_d].groupby("_seat")["_hold"].sum()
            seats = set(cur.index) | set(prev.index)
            tot = sum(float(cur.get(s, 0.0) - prev.get(s, 0.0)) for s in seats)
            south = sum(float(cur.get(s, 0.0) - prev.get(s, 0.0)) for s in SOUTH_SEATS)
            return south, tot

        n5, c5 = diff_for_window(7, 3)
        n20, c20 = diff_for_window(28, 12)
        n50, c50 = diff_for_window(70, 30)
        result[code] = {
            "north_5d_sh": n5, "north_20d_sh": n20, "north_50d_sh": n50,
            "ccass_5d_sh": c5, "ccass_20d_sh": c20, "ccass_50d_sh": c50,
        }
    return result


def load_local_20d_ccass() -> dict[str, float]:
    if not HISTORY_LOCAL_CSV.exists():
        return {}
    try:
        df = pd.read_csv(HISTORY_LOCAL_CSV)
        if df.empty or "code" not in df.columns or "ccass_5d" not in df.columns:
            return {}
        df["code"] = df["code"].map(norm_code)
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date")
        out = {}
        for code, g in df.groupby("code"):
            if g["date"].nunique() >= 20:
                s = pd.to_numeric(g["ccass_5d"], errors="coerce").dropna().tail(20)
                if not s.empty:
                    out[code] = round(float(s.sum()), 2)
        return out
    except Exception:
        return {}


def append_local_history(rows: list[dict], run_date: str):
    if not rows or not run_date:
        return
    new_df = pd.DataFrame([
        {
            "date": run_date,
            "code": r.get("code"),
            "price": r.get("price"),
            "ccass_5d": r.get("ccass_5d"),
            "north_5d": r.get("north_5d"),
        }
        for r in rows
    ])
    if HISTORY_LOCAL_CSV.exists():
        try:
            old_df = pd.read_csv(HISTORY_LOCAL_CSV)
            df = pd.concat([old_df, new_df], ignore_index=True)
            df = df.drop_duplicates(subset=["date", "code"], keep="last")
        except Exception:
            df = new_df
    else:
        df = new_df
    HISTORY_LOCAL_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(HISTORY_LOCAL_CSV, index=False, encoding="utf-8")


def fetch_stock_ccass_pair(code: str, price: float | None):
    d_url = f"{REMOTE_CCASS_RAW_BASE}/{code}_daily.csv"
    p_url = f"{REMOTE_CCASS_RAW_BASE}/{code}_prev.csv"
    ddf = fetch_csv_text(d_url)
    if ddf.empty:
        return code, None, None, ""
    pdf = fetch_csv_text(p_url)

    d_hold, d_chg, d_date = parse_ccass_df(ddf)
    p_hold, _, _ = parse_ccass_df(pdf)
    px = safe_float(price) or 0.0

    if p_hold:
        all_seats = set(d_hold) | set(p_hold)
        total_diff_shares = sum(d_hold.get(s, 0.0) - p_hold.get(s, 0.0) for s in all_seats)
        south_diff_shares = sum(d_hold.get(s, 0.0) - p_hold.get(s, 0.0) for s in SOUTH_SEATS)
    else:
        total_diff_shares = sum(d_chg.values())
        south_diff_shares = sum(d_chg.get(s, 0.0) for s in SOUTH_SEATS)

    if px <= 0:
        return code, None, None, d_date

    ccass_m = round(total_diff_shares * px / 1e6, 2)
    north_m = round(south_diff_shares * px / 1e6, 2)
    return code, north_m, ccass_m, d_date


def main():
    codes = [norm_code(c) for c, _, _ in RAW_WATCHLIST]
    prices = fetch_prices(codes)
    latest_json = fetch_json(REMOTE_LATEST_JSON)
    latest_map = {
        norm_code(it.get("code", "")): it
        for it in (latest_json.get("rows") or latest_json.get("stocks") or [])
        if norm_code(it.get("code", ""))
    }
    history_windows = load_history_windows()
    local_20d = load_local_20d_ccass()

    ccass_pair_map: dict[str, tuple[float | None, float | None, str]] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_stock_ccass_pair, c, prices.get(c)) for c in codes]
        for fut in as_completed(futs):
            c, n_val, c_val, d_str = fut.result()
            ccass_pair_map[c] = (n_val, c_val, d_str)

    latest_date = ""
    rows = []
    matched_pairs = 0
    stale_price_count = 0

    for raw_c, name, sector in RAW_WATCHLIST:
        code = norm_code(raw_c)
        lj = latest_map.get(code, {})
        live_px = safe_float(prices.get(code))
        fallback_px = safe_float(lj.get("price"))

        if live_px is not None and live_px > 0:
            px = live_px
            price_stale = False
            price_source = "yfinance"
        elif fallback_px is not None and fallback_px > 0:
            px = fallback_px
            price_stale = True
            price_source = "stale_latest"
            stale_price_count += 1
        else:
            px = None
            price_stale = True
            price_source = "missing"
            stale_price_count += 1

        n_pair, c_pair, d_pair = ccass_pair_map.get(code, (None, None, ""))
        if d_pair and DATE_RE.match(d_pair[:10]):
            d_clean = d_pair[:10]
            if d_clean > latest_date:
                latest_date = d_clean

        lj_north = to_millions(lj.get("southNet"))
        lj_inst = to_millions(lj.get("instNet"))

        if n_pair is not None or c_pair is not None:
            matched_pairs += 1
            n5 = n_pair if n_pair is not None else lj_north
            c5 = c_pair if c_pair is not None else lj_inst
        else:
            n5 = lj_north
            c5 = lj_inst if lj_inst is not None else n5

        hw = history_windows.get(code, {})
        n20 = shares_to_millions(hw.get("north_20d_sh"), px)
        n50 = shares_to_millions(hw.get("north_50d_sh"), px)
        c20 = shares_to_millions(hw.get("ccass_20d_sh"), px)
        c50 = shares_to_millions(hw.get("ccass_50d_sh"), px)
        if c20 is None and code in local_20d:
            c20 = local_20d[code]
        if n5 is not None and abs(n5) > 500:
            n5 = None
        if c5 is not None and abs(c5) > 1000:
            c5 = None

        persistence, phase, color, note = build_rotation_tags(c5, c20, c50, n5, n20, price_stale)

        rows.append({
            "code": code,
            "name": name,
            "sector": sector,
            "price": round(px, 2) if px is not None else None,
            "price_stale": price_stale,
            "price_source": price_source,
            "north_5d": n5,
            "north_20d": n20,
            "north_50d": n50,
            "ccass_5d": c5,
            "ccass_20d": c20,
            "ccass_50d": c50,
            "ccass_date": d_pair or None,
            "flow_persistence": persistence,
            "rotation_phase": phase,
            "flow_badge_color": color,
            "rotation_note": note,
        })

    sectors_summary = build_sectors_summary(rows)
    now_hkt = pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d %H:%M HKT")
    run_date = latest_date or pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d")
    append_local_history(rows, run_date)

    payload = {
        "updated_at": f"{now_hkt} (ccass:{latest_date})" if latest_date else now_hkt,
        "stale_price_count": stale_price_count,
        "sectors_summary": sectors_summary,
        "rows": rows,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(text, encoding="utf-8")
    OUT_DOCS.write_text(text, encoding="utf-8")
    print(
        f"Wrote {len(rows)} rows "
        f"(ccass_pairs_matched={matched_pairs}, stale_prices={stale_price_count}, "
        f"local_20d_ready={len(local_20d)}, latest_map={len(latest_map)}, history_codes={len(history_windows)})"
    )


if __name__ == "__main__":
    main()
