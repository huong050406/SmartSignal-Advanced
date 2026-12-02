"""SmartSignal Day 1: migrate legacy OHLCV, audit, coverage and SSI paging probe.
Usage from project root:
    python scripts/finalize_day1.py
    python scripts/finalize_day1.py --probe
No API credentials are logged; no stock orders are sent.
"""
import argparse
import csv
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

SYMBOL_GROUPS = {
    "Ngan hang": "VCB MBB TCB STB ACB VPB",
    "Chung khoan": "SSI VND VCI HCM",
    "Bat dong san": "DIG DXG PDR KDH NLG NVL",
    "Cong nghiep/nang luong": "HPG DGC DCM DPM PVD",
    "Cong nghe/tieu dung": "FPT MWG FRT PNJ VNM",
    "Ha tang/logistics": "GEX GMD HAH VRE",
}
SYMBOLS = {s: g for g, group in SYMBOL_GROUPS.items() for s in group.split()}
PERIOD_START = "2023-01-01"
PERIOD_END = "2026-11-15"
PRICE_UNIT = "VND/share (provisional; verify with SSI)"
ADJUSTMENT_STATUS = "unverified"

def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def table_exists(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def columns(conn, name):
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')}


def init_schema(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS symbols (
        symbol TEXT PRIMARY KEY,
        sector TEXT NOT NULL,
        universe TEXT NOT NULL DEFAULT 'SMARTSIGNAL_30',
        selected_at TEXT NOT NULL,
        notes TEXT
    );
    CREATE TABLE IF NOT EXISTS daily_bars (
        symbol TEXT NOT NULL,
        trading_date TEXT NOT NULL,
        open REAL NOT NULL,
        high REAL NOT NULL,
        low REAL NOT NULL,
        close REAL NOT NULL,
        volume INTEGER NOT NULL,
        value REAL,
        source TEXT NOT NULL DEFAULT 'SSI_FastConnect_V3',
        timeframe TEXT NOT NULL DEFAULT '1d',
        adjustment_status TEXT NOT NULL DEFAULT 'unverified',
        price_unit TEXT NOT NULL DEFAULT 'VND/share (provisional; verify with SSI)',
        imported_at TEXT,
        PRIMARY KEY (symbol, trading_date),
        FOREIGN KEY(symbol) REFERENCES symbols(symbol)
    );
    CREATE TABLE IF NOT EXISTS market_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT,
        captured_at TEXT NOT NULL,
        trading_date TEXT,
        last_price REAL,
        volume INTEGER,
        source TEXT,
        payload_json TEXT,
        FOREIGN KEY(symbol) REFERENCES symbols(symbol)
    );
    CREATE TABLE IF NOT EXISTS ingestion_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_at TEXT NOT NULL,
        operation TEXT NOT NULL,
        symbol TEXT,
        status TEXT NOT NULL,
        http_status INTEGER,
        page_index INTEGER,
        page_size INTEGER,
        rows_count INTEGER,
        rate_limit TEXT,
        rate_remaining TEXT,
        rate_reset TEXT,
        message TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_daily_bars_date ON daily_bars(trading_date);
    CREATE INDEX IF NOT EXISTS idx_ingestion_log_run ON ingestion_log(run_at);
    """)
    for symbol, sector in SYMBOLS.items():
        conn.execute("INSERT OR IGNORE INTO symbols(symbol,sector,universe,selected_at) VALUES (?,?,?,?)",
                     (symbol, sector, "SMARTSIGNAL_30", "2026-11-15"))
    conn.commit()


def migrate_legacy(conn):
    if not table_exists(conn, "ohlcv"):
        return 0
    required = {"symbol", "trading_date", "open", "high", "low", "close", "volume"}
    if not required.issubset(columns(conn, "ohlcv")):
        raise ValueError("Bang ohlcv cu thieu cot bat buoc; chua thay doi du lieu")
    # INSERT OR IGNORE means re-running never duplicates records or overrides previously edited rows.
    # Legacy table is retained as a backup. Do not label the imported prices as adjusted.
    before = conn.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
    conn.execute("""
        INSERT OR IGNORE INTO daily_bars
        (symbol, trading_date, open, high, low, close, volume, value,
         source, timeframe, adjustment_status, price_unit, imported_at)
        SELECT symbol, REPLACE(trading_date, '/', '-'),
               CAST(open AS REAL), CAST(high AS REAL), CAST(low AS REAL),
               CAST(close AS REAL), CAST(volume AS INTEGER), CAST(value AS REAL),
               'SSI_FastConnect_V3', '1d', 'unverified',
               'VND/share (provisional; verify with SSI)', ?
        FROM ohlcv
        WHERE symbol IN (SELECT symbol FROM symbols)
    """, (utcnow(),))
    after = conn.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
    inserted = after - before
    conn.execute("""INSERT INTO ingestion_log(run_at,operation,status,rows_count,message)
                    VALUES (?, 'legacy_migration', 'success', ?, ?)""",
                 (utcnow(), inserted, "Copied from ohlcv; legacy table preserved"))
    conn.commit()
    return inserted


def write_csv(path, columns_, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(columns_)
        writer.writerows(rows)


def audit(conn, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    bars = conn.execute("""SELECT symbol, trading_date, open, high, low, close, volume, value
                          FROM daily_bars ORDER BY symbol, trading_date""").fetchall()
    by_symbol = {s: [] for s in SYMBOLS}
    for bar in bars:
        if bar[0] in by_symbol:
            by_symbol[bar[0]].append(bar)
    all_dates = {r[0] for r in conn.execute("SELECT DISTINCT trading_date FROM daily_bars")}
    coverage_rows, flags, sample_fpt = [], [], []
    for sym in SYMBOLS:
        rows = by_symbol[sym]
        dates = [r[1] for r in rows]
        date_set = set(dates)
        prev = None
        invalid, missing, zero_volume, jumps = 0, 0, 0, 0
        for r in rows:
            _, day, op, high, low, close, vol, value = r
            reasons = []
            if None in (op, high, low, close, vol) or min(op, high, low, close) <= 0:
                reasons.append("missing_or_nonpositive_price")
            elif high < max(op, close, low) or low > min(op, close):
                reasons.append("ohlc_inconsistent")
            if vol is None or vol < 0:
                reasons.append("invalid_volume")
            elif vol == 0:
                zero_volume += 1
                reasons.append("zero_volume_review")
            if prev is not None and prev > 0 and close is not None:
                ret = close / prev - 1
                if abs(ret) > 0.15:
                    jumps += 1
                    reasons.append("abs_close_change_over_15pct")
            if reasons:
                flags.append((sym, day, ";".join(reasons), op, high, low, close, vol, value))
            if any(x in reasons for x in ("missing_or_nonpositive_price", "ohlc_inconsistent", "invalid_volume")):
                invalid += 1
            if close is not None:
                prev = close
            if sym == "FPT" and len(sample_fpt) < 10:
                sample_fpt.append(r)
        missing = len(all_dates - date_set)
        coverage_rows.append((sym, SYMBOLS[sym], len(rows), min(dates) if dates else "",
                              max(dates) if dates else "", missing, invalid, zero_volume, jumps,
                              "unverified", "unverified"))
    write_csv(out_dir / "coverage_30.csv",
              ["symbol", "sector", "sessions", "start_date", "end_date", "missing_vs_union",
               "invalid_rows", "zero_volume", "close_change_over_15pct",
               "adjustment_status", "corporate_actions_checked"], coverage_rows)
    write_csv(out_dir / "quality_flags.csv",
              ["symbol", "trading_date", "flags", "open", "high", "low", "close", "volume", "value"], flags)
    write_csv(out_dir / "fpt_sample.csv",
              ["symbol", "trading_date", "open", "high", "low", "close", "volume", "value"], sample_fpt)
    duplicate = conn.execute("""SELECT COUNT(*) FROM (
        SELECT symbol, trading_date FROM daily_bars GROUP BY symbol, trading_date HAVING COUNT(*) > 1
    )""").fetchone()[0]
    summaries = [
        "SMARTSIGNAL DAY 1 - DATA AUDIT",
        f"Run UTC: {utcnow()}",
        f"Database records: {len(bars)}",
        f"Symbols with records: {sum(bool(x) for x in by_symbol.values())}/30",
        f"Date union: {len(all_dates)} sessions",
        f"Primary-key duplicates: {duplicate}",
        f"Quality flags: {len(flags)} (including non-fatal warnings)",
        "Price unit: VND/share is plausible but NOT officially verified by this script",
        "Adjusted prices: UNVERIFIED; no adjustment applied",
        "Calendar gaps: compared to union of available symbol dates, not exchange calendar",
        "Snapshots: created EMPTY intentionally (not inferred from historical OHLCV)",
        "Backtest: do not use raw series before corporate-action/adjustment review",
    ]
    report = "\n".join(summaries) + "\n"
    (out_dir / "day1_audit.txt").write_text(report, encoding="utf-8")
    print(report)
    print("FPT first 3 rows:")
    for r in sample_fpt[:3]:
        print(r)
    print("Coverage (symbol / sessions / missing relative to union):")
    for sym, _, n, _, _, missing, *_ in coverage_rows:
        print(f"{sym}: {n} / missing {missing}")
    print("Reports:", out_dir)


def probe_ssi(conn):
    try:
        import requests
        from dotenv import load_dotenv
    except ImportError:
        print("Install dependencies: python -m pip install requests python-dotenv")
        return
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")
    key = os.getenv("SSI_API_KEY")
    secret = os.getenv("SSI_API_SECRET")
    base = os.getenv("SSI_BASE_URL", "https://api.ssi.com.vn").strip().rstrip("/")
    if not key or not secret:
        print("Missing SSI_API_KEY or SSI_API_SECRET; offline audit has still completed")
        return
    try:
        auth = requests.post(base + "/api/v3/auth/token", json={"apiKey": key, "apiSecret": secret}, timeout=20)
        if auth.status_code != 200:
            print("SSI authentication HTTP:", auth.status_code)
            return
        token = auth.json().get("accessToken")
        if not token:
            print("SSI auth returned no accessToken")
            return
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
        page_dates = []
        for page in [1, 2]:
            # Exact timestamp format confirmed successful by the user.
            params = {"symbol": "FPT", "from": "2026/10/01 00:00:00",
                      "to": "2026/10/31 23:59:59", "timeFrame": "1d",
                      "pageIndex": page, "pageSize": 5}
            response = requests.get(base + "/api/v3/data/ohlc", headers=headers, params=params, timeout=30)
            rate = {h: response.headers.get(h, "not provided") for h in
                    ["X-RATELIMIT-LIMIT", "X-RATELIMIT-REMAINING", "X-RATELIMIT-RESET"]}
            print(f"SSI page {page}: HTTP {response.status_code}; rate headers: {rate}")
            dates = []
            message = ""
            if response.status_code == 200:
                data = response.json().get("data", [])
                dates = [bar.get("tradingDate") for bar in data if isinstance(bar, dict)] if isinstance(data, list) else []
                print(f"Records: {len(dates)}, dates: {dates}")
                page_dates.extend(dates)
            else:
                try:
                    payload = response.json()
                    message = str({k: payload.get(k) for k in ("code", "msg", "message") if k in payload})[:300]
                except ValueError:
                    message = "Non-JSON error response"
                print("SSI request rejected:", message)
            conn.execute("""INSERT INTO ingestion_log
                (run_at,operation,symbol,status,http_status,page_index,page_size,rows_count,
                 rate_limit,rate_remaining,rate_reset,message)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (utcnow(), "probe_ohlcv", "FPT", "success" if response.status_code == 200 else "error",
                 response.status_code, page, 5, len(dates),
                 rate["X-RATELIMIT-LIMIT"], rate["X-RATELIMIT-REMAINING"],
                 rate["X-RATELIMIT-RESET"], message))
            conn.commit()
            if response.status_code != 200:
                break
            time.sleep(0.4)
        if len(page_dates) > len(set(page_dates)):
            print("WARNING: pagination pages overlap; inspect before refreshing full history")
        elif len(page_dates) == 10:
            print("Pagination verified for FPT: two distinct full pages with pageSize=5")
        else:
            print("Pagination probe inconclusive: inspect record counts")
        print("Maximum page size and per-key rate are NOT inferred from this 2-page test")
    except requests.exceptions.RequestException as exc:
        print("SSI network failure:", type(exc).__name__)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true", help="Probe SSI API paging and rate headers (2 calls)")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    db = root / "data" / "smartsignal.db"
    if not db.exists():
        raise FileNotFoundError(f"Expected existing database: {db}")
    conn = sqlite3.connect(db)
    try:
        init_schema(conn)
        migrated = migrate_legacy(conn)
        print("New rows migrated:", migrated)
        audit(conn, root / "data" / "reports")
        if args.probe:
            probe_ssi(conn)
        print("Tables:", [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")])
        print("Original ohlcv is kept unchanged as backup")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
