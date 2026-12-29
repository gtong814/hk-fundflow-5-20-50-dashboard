import json
from pathlib import Path
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
CCASS_DIR = ROOT / "data" / "ccass"
CCASS_HIST_CSV = ROOT / "data" / "ccass_history.csv"
NORTH_CSV = ROOT / "data" / "north_history.csv"
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"

REMOTE_LATEST_JSON = "https://raw.githubusercontent.com/gtong814/hk-ccass-dashboard2/main/data/latest.json"
REMOTE_HISTORY_CSV = "https://raw.githubusercontent.com/gtong814/hk-ccass-alert/main/data/ccass_history.csv"

SOUTH_SEATS = {"A00003", "A00004"}


def norm_code(val) -> str:
    s = str(val).strip().replace(".HK", "").replace(".hk", "")
    digits = "".join(ch for ch in s if ch.isdigit())
    return digits.zfill(5) if digits else s


def fetch_prices_batched(codes: list[str], batch_size: int = 36) -> dict[str, float]:
    prices: dict[str, float] = {}
    for i in range(0, len(codes), batch_size):
        chunk = codes[i : i + batch_size]
        tickers = [f"{int(c):04d}.HK" for c in chunk if c.isdigit()]
        if not tickers:
            continue
        try:
            df = yf.download(tickers, period="5d", interval="1d", progress=False, auto_adjust=True, threads=True)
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


def fetch_remote_json(url: str) -> dict:
    try:
        r = requests.get(url, timeout=15)
        if r.ok:
            return r.json()
    except Exception:
        pass
    return {}


def fetch_remote_csv(url: str) -> pd.DataFrame:
    try:
        r = requests.get(url, timeout=20)
        if r.ok and r.text.strip():
            from io import StringIO
            return pd.read_csv(StringIO(r.text))
    except Exception:
        pass
    return pd.DataFrame()


def extract_from_ccass_history(df: pd.DataFrame, price_map: dict[str, float]) -> tuple[dict, dict]:
    ccass_map: dict[str, tuple[float, float, float]] = {}
    north_map: dict[str, tuple[float, float, float, str]] = {}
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
    share_chg_col = next((c for c in ["change", "diff", "shares_diff"] if c in work.columns), None)

    for code, g in work.groupby("_code"):
        px = price_map.get(code, 0.0)
        if "close" in g.columns:
            c_vals = pd.to_numeric(g["close"], errors="coerce").dropna()
            if not c_vals.empty:
                px = float(c_vals.iloc[-1])

        if chg_col:
            s_all = pd.to_numeric(g[chg_col], errors="coerce").fillna(0.0)
        elif share_chg_col:
            s_all = (pd.to_numeric(g[share_chg_col], errors="coerce").fillna(0.0) * px) / 1e6
        else:
            s_all = pd.Series(dtype=float)

        if not s_all.empty:
            by_date = g.assign(_v=s_all).groupby("date")["_v"].sum() if "date" in g.columns else s_all
            ccass_map[code] = (
                round(float(by_date.tail(5).sum()), 2),
                round(float(by_date.tail(20).sum()), 2),
                round(float(by_date.tail(50).sum()), 2),
            )

        if seat_col and (chg_col or share_chg_col):
            sub = g[g[seat_col].astype(str).str.upper().isin(SOUTH_SEATS)]
            if not sub.empty:
                if chg_col:
                    nv = pd.to_numeric(sub[chg_col], errors="coerce").fillna(0.0)
                else:
                    nv = (pd.to_numeric(sub[share_chg_col], errors="coerce").fillna(0.0) * px) / 1e6
                n_by_date = sub.assign(_v=nv).groupby("date")["_v"].sum() if "date" in sub.columns else nv
                d_last = str(sub["date"].iloc[-1]) if "date" in sub.columns else ""
                north_map[code] = (
                    round(float(n_by_date.tail(5).sum()), 2),
                    round(float(n_by_date.tail(20).sum()), 2),
                    round(float(n_by_date.tail(50).sum()), 2),
                    d_last,
                )

    return ccass_map, north_map


def main() -> None:
    if not OUT_DATA.exists():
        raise FileNotFoundError("找不到 data/fundflow_5_20_50.json")

    payload = json.loads(OUT_DATA.read_text(encoding="utf-8"))
    existing_rows = payload.get("rows", [])
    codes = [norm_code(r.get("code", "")) for r in existing_rows]

    yf_prices = fetch_prices_batched(codes)

    latest_json = fetch_remote_json(REMOTE_LATEST_JSON)
    latest_map: dict[str, dict] = {}
    if isinstance(latest_json, dict):
        for item in latest_json.get("rows", latest_json.get("stocks", []) if isinstance(latest_json.get("stocks"), list) else []):
            c = norm_code(item.get("code", ""))
            if c:
                latest_map[c] = item

    hist_df = pd.read_csv(CCASS_HIST_CSV) if CCASS_HIST_CSV.exists() else fetch_remote_csv(REMOTE_HISTORY_CSV)
    ccass_hist_map, north_hist_map = extract_from_ccass_history(hist_df, yf_prices)

    north_csv_map: dict[str, tuple[float, float, float, str]] = {}
    if NORTH_CSV.exists():
        ndf = pd.read_csv(NORTH_CSV)
        code_col = next((c for c in ["code", "symbol", "stock_code"] if c in ndf.columns), ndf.columns[1] if len(ndf.columns) > 1 else ndf.columns[0])
        val_col = next((c for c in ["north_net_m", "net_m", "net_inflow"] if c in ndf.columns), None)
        if val_col:
            ndf["_code"] = ndf[code_col].apply(norm_code)
            if "date" in ndf.columns:
                ndf = ndf.sort_values("date")
            for code, g in ndf.groupby("_code"):
                ns = pd.to_numeric(g[val_col], errors="coerce").fillna(0.0)
                d_last = str(g["date"].iloc[-1]) if "date" in g.columns and not g.empty else ""
                north_csv_map[code] = (
                    round(float(ns.tail(5).sum()), 2),
                    round(float(ns.tail(20).sum()), 2),
                    round(float(ns.tail(50).sum()), 2),
                    d_last,
                )

    rows = []
    latest_date = ""
    for r in existing_rows:
        code = norm_code(r.get("code", ""))
        price = yf_prices.get(code) or float(r.get("price", 0.0) or 0.0)

        if code in ccass_hist_map:
            c5, c20, c50 = ccass_hist_map[code]
        else:
            lj = latest_map.get(code, {})
            c5 = float(lj.get("ccass_5d", r.get("ccass_5d", 0.0)) or 0.0)
            c20 = float(lj.get("ccass_20d", r.get("ccass_20d", 0.0)) or 0.0)
            c50 = float(lj.get("ccass_50d", r.get("ccass_50d", 0.0)) or 0.0)

        if code in north_csv_map:
            n5, n20, n50, d_last = north_csv_map[code]
        elif code in north_hist_map:
            n5, n20, n50, d_last = north_hist_map[code]
        else:
            lj = latest_map.get(code, {})
            n5 = float(lj.get("north_5d", r.get("north_5d", 0.0)) or 0.0)
            n20 = float(lj.get("north_20d", r.get("north_20d", 0.0)) or 0.0)
            n50 = float(lj.get("north_50d", r.get("north_50d", 0.0)) or 0.0)
            d_last = str(latest_json.get("updated_at", ""))

        if d_last > latest_date:
            latest_date = d_last

        rows.append({
            "code": code,
            "name": r.get("name", code),
            "sector": r.get("sector", "港股"),
            "price": round(price, 2),
            "north_5d": round(n5, 2),
            "north_20d": round(n20, 2),
            "north_50d": round(n50, 2),
            "ccass_5d": round(c5, 2),
            "ccass_20d": round(c20, 2),
            "ccass_50d": round(c50, 2),
        })

    payload["updated_at"] = latest_date or pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d %H:%M HKT")
    payload["rows"] = rows
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_DOCS.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(text, encoding="utf-8")
    OUT_DOCS.write_text(text, encoding="utf-8")
    print(f"Wrote {len(rows)} rows -> {OUT_DATA} & {OUT_DOCS}")


if __name__ == "__main__":
    main()
