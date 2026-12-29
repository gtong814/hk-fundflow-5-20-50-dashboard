import json
from io import StringIO
from pathlib import Path
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
CCASS_HIST_CSV = ROOT / "data" / "ccass_history.csv"
NORTH_CSV = ROOT / "data" / "north_history.csv"
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"

REMOTE_LATEST_JSON = "https://raw.githubusercontent.com/gtong814/hk-ccass-dashboard2/main/data/latest.json"
REMOTE_HISTORY_CSV = "https://raw.githubusercontent.com/gtong814/hk-ccass-alert/main/data/ccass_history.csv"
SOUTH_SEATS = {"A00003", "A00004"}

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
]


def norm_code(val) -> str:
    digits = "".join(ch for ch in str(val) if ch.isdigit())
    return digits.zfill(5) if digits else str(val).strip()


def to_millions(val):
    if val is None or val == "":
        return None
    v = float(val)
    if abs(v) >= 1_000_000:
        return round(v / 1_000_000, 2)
    if abs(v) >= 10_000:
        return round(v / 1_000, 2)
    return round(v, 2)


def fetch_prices(codes: list[str]) -> dict[str, float]:
    out = {}
    for i in range(0, len(codes), 36):
        chunk = codes[i : i + 36]
        tickers = [f"{int(c):04d}.HK" for c in chunk if c.isdigit()]
        if not tickers:
            continue
        try:
            df = yf.download(tickers, period="5d", interval="1d", progress=False, auto_adjust=True, threads=True)
            close = df["Close"] if "Close" in df else df
            if isinstance(close, pd.Series):
                s = close.dropna()
                if not s.empty:
                    out[chunk[0]] = round(float(s.iloc[-1]), 2)
            else:
                for c, tk in zip(chunk, tickers):
                    if tk in close.columns:
                        s = close[tk].dropna()
                        if not s.empty:
                            out[c] = round(float(s.iloc[-1]), 2)
        except Exception:
            continue
    return out


def fetch_json(url: str) -> dict:
    try:
        r = requests.get(url, timeout=15)
        return r.json() if r.ok else {}
    except Exception:
        return {}


def fetch_csv(url: str) -> pd.DataFrame:
    try:
        r = requests.get(url, timeout=20)
        return pd.read_csv(StringIO(r.text)) if r.ok and r.text.strip() else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


def calc_windows(series_by_date: pd.Series):
    s = series_by_date.dropna()
    if s.empty:
        return None, None, None
    n = len(s)
    w5 = round(float(s.tail(5).sum()), 2) if n >= 1 else None
    w20 = round(float(s.tail(20).sum()), 2) if n >= 20 else None
    w50 = round(float(s.tail(50).sum()), 2) if n >= 50 else None
    return w5, w20, w50


def extract_history(df: pd.DataFrame, prices: dict[str, float]):
    ccass_map, north_map = {}, {}
    if df.empty:
        return ccass_map, north_map
    code_col = next((c for c in ["code", "symbol", "stock_code"] if c in df.columns), None)
    if not code_col:
        return ccass_map, north_map
    work = df.copy()
    work["_code"] = work[code_col].apply(norm_code)
    if "date" in work.columns:
        work = work.sort_values("date")
    seat_col = next((c for c in ["participant_id", "seat", "ccass_id", "broker_id"] if c in work.columns), None)
    chg_col = next((c for c in ["change_m", "net_m", "flow_m", "diff_m"] if c in work.columns), None)
    sh_col = next((c for c in ["change", "diff", "shares_diff"] if c in work.columns), None)

    for code, g in work.groupby("_code"):
        px = prices.get(code, 0.0)
        if chg_col:
            vals = pd.to_numeric(g[chg_col], errors="coerce")
        elif sh_col and px:
            vals = pd.to_numeric(g[sh_col], errors="coerce") * px / 1e6
        else:
            vals = None
        if vals is not None:
            by_d = g.assign(_v=vals).groupby("date")["_v"].sum() if "date" in g.columns else vals
            ccass_map[code] = calc_windows(by_d)
        if seat_col and vals is not None:
            sub = g[g[seat_col].astype(str).str.upper().isin(SOUTH_SEATS)]
            if not sub.empty:
                s_vals = vals.loc[sub.index]
                n_by_d = sub.assign(_v=s_vals).groupby("date")["_v"].sum() if "date" in sub.columns else s_vals
                d_last = str(sub["date"].iloc[-1]) if "date" in sub.columns else ""
                north_map[code] = (*calc_windows(n_by_d), d_last)
    return ccass_map, north_map


def main():
    codes = [norm_code(c) for c, _, _ in RAW_WATCHLIST]
    prices = fetch_prices(codes)
    latest_json = fetch_json(REMOTE_LATEST_JSON)
    latest_map = {
        norm_code(it.get("code", "")): it
        for it in (latest_json.get("rows") or latest_json.get("stocks") or [])
        if norm_code(it.get("code", ""))
    }
    hist_df = pd.read_csv(CCASS_HIST_CSV) if CCASS_HIST_CSV.exists() else fetch_csv(REMOTE_HISTORY_CSV)
    ccass_hist, north_hist = extract_history(hist_df, prices)

    latest_date = str(latest_json.get("updated_at", "") or "")
    rows = []
    for raw_c, name, sector in RAW_WATCHLIST:
        code = norm_code(raw_c)
        lj = latest_map.get(code, {})
        price = prices.get(code) or lj.get("price")

        n5 = to_millions(lj.get("southNet"))
        n20 = n50 = None
        if code in north_hist:
            hn5, hn20, hn50, d_last = north_hist[code]
            if hn5 is not None:
                n5 = hn5
            n20, n50 = hn20, hn50
            if d_last > latest_date:
                latest_date = d_last

        c5 = to_millions(lj.get("instNet")) if lj.get("instNet") is not None else n5
        c20 = c50 = None
        if code in ccass_hist:
            hc5, hc20, hc50 = ccass_hist[code]
            if hc5 is not None:
                c5 = hc5
            c20, c50 = hc20, hc50

        rows.append({
            "code": code, "name": name, "sector": sector,
            "price": round(float(price), 2) if price is not None else None,
            "north_5d": n5, "north_20d": n20, "north_50d": n50,
            "ccass_5d": c5, "ccass_20d": c20, "ccass_50d": c50,
        })

    now_hkt = pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d %H:%M HKT")
    payload = {"updated_at": f"{now_hkt} (src:{latest_date})" if latest_date else now_hkt, "rows": rows}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(text, encoding="utf-8")
    OUT_DOCS.write_text(text, encoding="utf-8")
    print(f"Wrote {len(rows)} rows (hist_rows={len(hist_df)}, north_hist={len(north_hist)}, ccass_hist={len(ccass_hist)})")


if __name__ == "__main__":
    main()
