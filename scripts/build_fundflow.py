import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CCASS_DIR = ROOT / "data" / "ccass"
NORTH_CSV = ROOT / "data" / "north_history.csv"
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"

WATCHLIST = [
    ("02899", "紫金礦業", "黃金/資源"),
    ("06693", "赤峰黃金", "黃金/資源"),
    ("01177", "中國生物製藥", "醫藥生物"),
    ("02800", "盈富基金", "指數 ETF"),
    ("00700", "騰訊控股", "科技互聯網"),
    ("09880", "優必選", "機器人"),
    ("02276", "康耐特光學", "光學/科技"),
    ("09988", "阿里巴巴-W", "科技互聯網"),
    ("01810", "小米集團-W", "科技/電動車"),
]


def calc_ccass_windows(code: str) -> tuple[float, float, float, float]:
    path = CCASS_DIR / f"{code}_ccass.csv"
    if not path.exists():
        return 0.0, 0.0, 0.0, 0.0
    df = pd.read_csv(path).sort_values("date")
    if "net_m" in df.columns:
        s = pd.to_numeric(df["net_m"], errors="coerce").fillna(0.0)
        price = float(pd.to_numeric(df.get("close", 0), errors="coerce").dropna().iloc[-1]) if "close" in df.columns and not df["close"].dropna().empty else 0.0
    else:
        shares = pd.to_numeric(df["shares"], errors="coerce")
        close = pd.to_numeric(df["close"], errors="coerce")
        diff_m = (shares.diff() * close) / 1e6
        s = diff_m.fillna(0.0)
        price = float(close.dropna().iloc[-1]) if not close.dropna().empty else 0.0

    def roll_sum(n: int) -> float:
        return round(float(s.tail(n).sum()), 2) if len(s) >= 1 else 0.0

    return price, roll_sum(5), roll_sum(20), roll_sum(50)


def main() -> None:
    north_df = pd.DataFrame(columns=["date", "code", "north_net_m"])
    if NORTH_CSV.exists():
        north_df = pd.read_csv(NORTH_CSV)
        north_df["code"] = north_df["code"].astype(str).str.zfill(5)
        north_df = north_df.sort_values("date")

    rows = []
    latest_date = ""
    for code, name, sector in WATCHLIST:
        price, c5, c20, c50 = calc_ccass_windows(code)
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
            "price": round(price, 2),
            "north_5d": n5,
            "north_20d": n20,
            "north_50d": n50,
            "ccass_5d": c5,
            "ccass_20d": c20,
            "ccass_50d": c50,
        })

    payload = {
        "updated_at": latest_date or "2026-12-29",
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
