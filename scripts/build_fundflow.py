import json
from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
CCASS_DIR = ROOT / "data" / "ccass"
NORTH_CSV = ROOT / "data" / "north_history.csv"
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"

RAW_WATCHLIST = [
    # --- 原有核心監控股 ---
    ("02899", "紫金礦業", "黃金/資源"),
    ("06693", "赤峰黃金", "黃金/資源"),
    ("02800", "盈富基金", "指數 ETF"),
    ("00700", "騰訊控股", "科技互聯網"),
    ("02276", "康耐特光學", "光學/科技"),
    ("09988", "阿里巴巴-W", "科技互聯網"),
    # --- 恒生生物科技指數 (HSBIO) 30 隻成份股 ---
    ("06160", "百濟神州", "生科醫藥 (HSBIO)"),
    ("02359", "藥明康德", "生科醫藥 (HSBIO)"),
    ("02269", "藥明生物", "生科醫藥 (HSBIO)"),
    ("01801", "信達生物", "生科醫藥 (HSBIO)"),
    ("01093", "石藥集團", "生科醫藥 (HSBIO)"),
    ("01177", "中國生物製藥", "生科醫藥 (HSBIO)"),
    ("03692", "翰森製藥", "生科醫藥 (HSBIO)"),
    ("01548", "金斯瑞生物科技", "生科醫藥 (HSBIO)"),
    ("09926", "康方生物", "生科醫藥 (HSBIO)"),
    ("06990", "科倫博泰生物", "生科醫藥 (HSBIO)"),
    ("01530", "三生製藥", "生科醫藥 (HSBIO)"),
    ("02268", "藥明合聯", "生科醫藥 (HSBIO)"),
    ("09688", "再鼎醫藥", "生科醫藥 (HSBIO)"),
    ("06618", "京東健康", "生科醫藥 (HSBIO)"),
    ("02228", "晶泰控股", "生科醫藥 (HSBIO)"),
    ("03696", "英矽智能", "生科醫藥 (HSBIO)"),
    ("09969", "諾誠健華", "生科醫藥 (HSBIO)"),
    ("00867", "康哲藥業", "生科醫藥 (HSBIO)"),
    ("01099", "國藥控股", "生科醫藥 (HSBIO)"),
    ("02252", "微創機器人-B", "生科醫藥 (HSBIO)"),
    ("02096", "先聲藥業", "生科醫藥 (HSBIO)"),
    ("06855", "亞盛醫藥", "生科醫藥 (HSBIO)"),
    ("00241", "阿里健康", "生科醫藥 (HSBIO)"),
    ("03320", "華潤醫藥", "生科醫藥 (HSBIO)"),
    ("03933", "聯邦制藥", "生科醫藥 (HSBIO)"),
    ("00853", "微創醫療", "生科醫藥 (HSBIO)"),
    ("01066", "威高股份", "生科醫藥 (HSBIO)"),
    ("09606", "映恩生物-B", "生科醫藥 (HSBIO)"),
    ("00512", "遠大醫藥", "生科醫藥 (HSBIO)"),
    ("02526", "德適-B", "生科醫藥 (HSBIO)"),
    # --- 機器人 / AI 產業鏈 (本體) ---
    ("09880", "優必選", "本體"),
    ("02432", "越疆", "本體"),
    ("02590", "極智嘉-W", "本體"),
    ("03275", "微億智造", "本體"),
    ("06600", "臥安機械人", "本體"),
    ("02563", "樂動機器人", "本體"),
    ("02675", "精鋒醫療-B", "本體"),
    # --- 機器人 / AI 產業鏈 (零部件) ---
    ("03952", "來福諧波", "零部件"),
    ("02050", "三花智控", "零部件"),
    ("02692", "兆威機電", "零部件"),
    ("00179", "德昌電機控股", "零部件"),
    ("00425", "敏實集團", "零部件"),
    ("00558", "力勁科技", "零部件"),
    ("01316", "耐世特", "零部件"),
    ("01286", "鷹普精密", "零部件"),
    # --- 機器人 / AI 產業鏈 (感測器) ---
    ("02498", "速騰聚創", "感測器"),
    ("02525", "禾賽-W", "感測器"),
    ("02382", "舜宇光學科技", "感測器"),
    ("02018", "瑞聲科技", "感測器"),
    ("01478", "丘鈦科技", "感測器"),
    ("01415", "高偉電子", "感測器"),
    ("06088", "鴻騰精密", "感測器"),
    # --- 機器人 / AI 產業鏈 (AI晶片) ---
    ("09660", "地平線機器人-W", "AI晶片"),
    ("02533", "黑芝麻智能", "AI晶片"),
    ("00020", "商湯-W", "AI晶片"),
    ("00068", "群核科技", "AI晶片"),
    ("02121", "創新奇智", "AI晶片"),
    ("06682", "第四範式", "AI晶片"),
    ("06810", "商米科技-W", "AI晶片"),
    ("01392", "海清智元", "AI晶片"),
    # --- 機器人 / AI 產業鏈 (自動化) ---
    ("01651", "津上機床中國", "自動化"),
    ("01882", "海天國際", "自動化"),
    ("01157", "中聯重科", "自動化"),
    ("00631", "三一國際", "自動化"),
    ("00285", "比亞迪電子", "自動化"),
    # --- 機器人 / AI 產業鏈 (跨界生態) ---
    ("09868", "小鵬汽車-W", "跨界生態"),
    ("01810", "小米集團-W", "跨界生態"),
    ("02015", "理想汽車-W", "跨界生態"),
    ("00175", "吉利汽車", "跨界生態"),
    ("01211", "比亞迪股份", "跨界生態"),
    ("00697", "首程控股", "跨界生態"),
    ("00992", "聯想集團", "跨界生態"),
]


def dedup_watchlist(items):
    seen = set()
    out = []
    for code, name, sector in items:
        c = str(code).strip().zfill(5)
        if c not in seen:
            seen.add(c)
            out.append((c, name, sector))
    return out


WATCHLIST = dedup_watchlist(RAW_WATCHLIST)


def fetch_latest_prices(codes: list[str], batch_size: int = 36) -> dict[str, float]:
    prices: dict[str, float] = {}
    for i in range(0, len(codes), batch_size):
        chunk = codes[i : i + batch_size]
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
                    prices[chunk[0]] = round(float(s.iloc[-1]), 2)
            else:
                for code, tk in zip(chunk, tickers):
                    if tk in close.columns:
                        s = close[tk].dropna()
                        if not s.empty:
                            prices[code] = round(float(s.iloc[-1]), 2)
        except Exception:
            continue
    return prices


def calc_ccass_windows(code: str) -> tuple[float, float, float, float]:
    path = CCASS_DIR / f"{code}_ccass.csv"
    if not path.exists():
        return 0.0, 0.0, 0.0, 0.0
    df = pd.read_csv(path).sort_values("date")
    if "net_m" in df.columns:
        s = pd.to_numeric(df["net_m"], errors="coerce").fillna(0.0)
        price = (
            float(pd.to_numeric(df.get("close", 0), errors="coerce").dropna().iloc[-1])
            if "close" in df.columns and not df["close"].dropna().empty
            else 0.0
        )
    else:
        shares = pd.to_numeric(df["shares"], errors="coerce")
        close = pd.to_numeric(df["close"], errors="coerce")
        diff_m = (shares.diff() * close) / 1e6
        s = diff_m.fillna(0.0)
        price = float(close.dropna().iloc[-1]) if not close.dropna().empty else 0.0

    def roll_sum(n: int) -> float:
        return round(float(s.tail(n).sum()), 2) if len(s) >= 1 else 0.0

    return round(price, 2), roll_sum(5), roll_sum(20), roll_sum(50)


def main() -> None:
    codes = [c for c, _, _ in WATCHLIST]
    yf_prices = fetch_latest_prices(codes)

    north_df = pd.DataFrame(columns=["date", "code", "north_net_m"])
    if NORTH_CSV.exists():
        north_df = pd.read_csv(NORTH_CSV)
        north_df["code"] = north_df["code"].astype(str).str.zfill(5)
        north_df = north_df.sort_values("date")

    rows = []
    latest_date = ""
    for code, name, sector in WATCHLIST:
        csv_price, c5, c20, c50 = calc_ccass_windows(code)
        price = yf_prices.get(code) or csv_price or 0.0

        sub = north_df[north_df["code"] == code]
        if not sub.empty:
            ns = pd.to_numeric(sub["north_net_m"], errors="coerce").fillna(0.0)
            n5 = round(float(ns.tail(5).sum()), 2)
            n20 = round(float(ns.tail(20).sum()), 2)
            n50 = round(float(ns.tail(50).sum()), 2)
            d_last = str(sub["date"].iloc[-1])
            if d_last > latest_date:
                latest_date = d_last
        else:
            n5 = n20 = n50 = 0.0

        rows.append({
            "code": code,
            "name": name,
            "sector": sector,
            "price": price,
            "north_5d": n5,
            "north_20d": n20,
            "north_50d": n50,
            "ccass_5d": c5,
            "ccass_20d": c20,
            "ccass_50d": c50,
        })

    payload = {
        "updated_at": latest_date or pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d %H:%M HKT"),
        "rows": rows,
    }
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_DATA.write_text(text, encoding="utf-8")
    OUT_DOCS.write_text(text, encoding="utf-8")
    print(f"Wrote {len(rows)} rows -> {OUT_DATA} & {OUT_DOCS}")


if __name__ == "__main__":
    main()
