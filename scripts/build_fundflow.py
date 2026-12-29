import json
from pathlib import Path
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
CCASS_DIR = ROOT / "data" / "ccass"
CCASS_HIST_CSV = ROOT / "data" / "ccass_history.csv"
NORTH_CSV = ROOT / "data" / "north_history.csv"
OUT_DATA = ROOT / "data" / "fundflow_5_20_50.json"
OUT_DOCS = ROOT / "docs" / "fundflow_5_20_50.json"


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


def try_fetch_akshare_north(codes: list[str]) -> dict[str, tuple[float, float, float, str]]:
    """嘗試以 akshare 抓取港股通個股淨買入序列；若來源變動或逾時則安全回傳空字典。"""
    north_map: dict[str, tuple[float, float, float, str]] = {}
    try:
        import akshare as ak  # type: ignore

        for fn_name in ("stock_hsgt_hold_stock_em", "stock_hk_ggt_components_em"):
            if not hasattr(ak, fn_name):
                continue
            try:
                df = getattr(ak, fn_name)()
                if df is None or df.empty:
                    continue
                code_col = next((c for c in ["代码", "證券代碼", "code", "symbol"] if c in df.columns), None)
                net_col = next((c for c in ["今日增持市值", "净买入额", "淨買入", "增持市值"] if c in df.columns), None)
                if code_col and net_col:
                    tmp = df.copy()
                    tmp["_code"] = tmp[code_col].apply(norm_code)
                    tmp["_val"] = pd.to_numeric(tmp[net_col], errors="coerce").fillna(0.0)
                    today_str = pd.Timestamp.now(tz="Asia/Hong_Kong").strftime("%Y-%m-%d")
                    for code, g in tmp.groupby("_code"):
                        if code in codes:
                            val = round(float(g["_val"].sum()) / 1e6 if abs(float(g["_val"].iloc[0])) > 1e5 else float(g["_val"].sum()), 2)
                            north_map[code] = (val, val, val, today_str)
                    if north_map:
                        return north_map
            except Exception:
                continue
    except Exception:
        pass
    return north_map


def calc_ccass_from_history(hist_df: pd.DataFrame) -> dict[str, tuple[float, float, float, float]]:
    result: dict[str, tuple[float, float, float, float]] = {}
    if hist_df.empty:
        return result
    code_col = next((c for c in ["code", "symbol", "stock_code"] if c in hist_df.columns), None)
    if not code_col:
        return result
    df = hist_df.copy()
    df["_code"] = df[code_col].apply(norm_code)
    if "date" in df.columns:
        df = df.sort_values("date")

    for code, g in df.groupby("_code"):
        price = 0.0
        if "close" in g.columns:
            c_vals = pd.to_numeric(g["close"], errors="coerce").dropna()
            if not c_vals.empty:
                price = float(c_vals.iloc[-1])
        if "net_m" in g.columns:
            s = pd.to_numeric(g["net_m"], errors="coerce").fillna(0.0)
        elif "shares" in g.columns:
            shares = pd.to_numeric(g["shares"], errors="coerce")
            close = pd.to_numeric(g["close"], errors="coerce") if "close" in g.columns else pd.Series(price, index=g.index)
            s = ((shares.diff() * close) / 1e6).fillna(0.0)
        else:
            s = pd.Series([0.0])
        result[code] = (
            round(price, 2),
            round(float(s.tail(5).sum()), 2),
            round(float(s.tail(20).sum()), 2),
            round(float(s.tail(50).sum()), 2),
        )
    return result


def calc_ccass_per_file(code: str) -> tuple[float, float, float, float]:
    path = CCASS_DIR / f"{code}_ccass.csv"
    if not path.exists():
        return 0.0, 0.0, 0.0, 0.0
    df = pd.read_csv(path)
    if "date" in df.columns:
        df = df.sort_values("date")
    price = (
        float(pd.to_numeric(df["close"], errors="coerce").dropna().iloc[-1])
        if "close" in df.columns and not df["close"].dropna().empty
        else 0.0
    )
    if "net_m" in df.columns:
        s = pd.to_numeric(df["net_m"], errors="coerce").fillna(0.0)
    elif "shares" in df.columns:
        shares = pd.to_numeric(df["shares"], errors="coerce")
        close = pd.to_numeric(df["close"], errors="coerce") if "close" in df.columns else pd.Series(price, index=df.index)
        s = ((shares.diff() * close) / 1e6).fillna(0.0)
    else:
        return round(price, 2), 0.0, 0.0, 0.0
    return (
        round(price, 2),
        round(float(s.tail(5).sum()), 2),
        round(float(s.tail(20).sum()), 2),
        round(float(s.tail(50).sum()), 2),
    )


def main() -> None:
    if not OUT_DATA.exists():
        raise FileNotFoundError("找不到 data/fundflow_5_20_50.json")

    payload = json.loads(OUT_DATA.read_text(encoding="utf-8"))
    existing_rows = payload.get("rows", [])
    codes = [norm_code(r.get("code", "")) for r in existing_rows]

    yf_prices = fetch_prices_batched(codes)

    ccass_hist_map: dict[str, tuple[float, float, float, float]] = {}
    if CCASS_HIST_CSV.exists():
        ccass_hist_map = calc_ccass_from_history(pd.read_csv(CCASS_HIST_CSV))

    north_map: dict[str, tuple[float, float, float, str]] = {}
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
                north_map[code] = (
                    round(float(ns.tail(5).sum()), 2),
                    round(float(ns.tail(20).sum()), 2),
                    round(float(ns.tail(50).sum()), 2),
                    d_last,
                )

    ak_north = try_fetch_akshare_north(codes)

    rows = []
    latest_date = ""
    for r in existing_rows:
        code = norm_code(r.get("code", ""))
        if code in ccass_hist_map:
            csv_price, c5, c20, c50 = ccass_hist_map[code]
        else:
            csv_price, c5, c20, c50 = calc_ccass_per_file(code)

        if code in north_map:
            n5, n20, n50, d_last = north_map[code]
        elif code in ak_north:
            n5, n20, n50, d_last = ak_north[code]
        else:
            n5 = float(r.get("north_5d", 0.0) or 0.0)
            n20 = float(r.get("north_20d", 0.0) or 0.0)
            n50 = float(r.get("north_50d", 0.0) or 0.0)
            d_last = ""

        if d_last > latest_date:
            latest_date = d_last

        price = yf_prices.get(code) or csv_price or float(r.get("price", 0.0) or 0.0)

        rows.append({
            "code": code,
            "name": r.get("name", code),
            "sector": r.get("sector", "港股"),
            "price": round(price, 2),
            "north_5d": round(n5, 2),
            "north_20d": round(n20, 2),
            "north_50d": round(n50, 2),
            "ccass_5d": c5,
            "ccass_20d": c20,
            "ccass_50d": c50,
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
