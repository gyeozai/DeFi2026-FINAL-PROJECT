"""Download Kraken trades for the March 2023 depeg and store them as 5-minute bars.

Provenance only: the CSV files this writes are committed next to it, so the
project never needs the network. Usage: python data/fetch_kraken.py USDCUSDT DAIUSDT
Source: Kraken public REST API, GET /0/public/Trades (about one call per second per pair).
"""
import csv
import datetime as dt
import json
import pathlib
import sys
import time
import urllib.request

START = dt.datetime(2023, 3, 10, tzinfo=dt.timezone.utc)
END = dt.datetime(2023, 3, 15, tzinfo=dt.timezone.utc)
BAR = 300  # seconds
URL = "https://api.kraken.com/0/public/Trades?pair={}&since={}&count=1000"
HERE = pathlib.Path(__file__).parent


def pages(pair):
    since, end = int(START.timestamp() * 1e9), END.timestamp()
    while True:
        for attempt in range(8):
            try:
                with urllib.request.urlopen(URL.format(pair, since), timeout=30) as r:
                    reply = json.load(r)
                if not reply["error"]:
                    break
            except OSError:
                pass
            time.sleep(2 + 2 * attempt)
        else:
            raise SystemExit(f"{pair}: gave up at since={since}")
        (trades,) = [v for k, v in reply["result"].items() if k != "last"]
        yield [t for t in trades if t[2] < end]
        if not trades or trades[-1][2] >= end or int(reply["result"]["last"]) == since:
            return
        since = int(reply["result"]["last"])
        time.sleep(1.0)


def main(pair):
    bars, seen = {}, set()
    for page in pages(pair):
        for price, volume, when, _side, _kind, _misc, trade_id in page:
            if trade_id in seen:
                continue
            seen.add(trade_id)
            p, v = float(price), float(volume)
            b = bars.setdefault(int(when // BAR) * BAR, [p, p, p, p, 0.0, 0.0, 0])
            b[1], b[2], b[3] = max(b[1], p), min(b[2], p), p
            b[4] += v
            b[5] += p * v
            b[6] += 1
    out = HERE / f"kraken_{pair.lower()}_5min.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_utc", "open", "high", "low", "close", "vwap", "volume_base", "trades"])
        for t in sorted(bars):
            o, h, l, c, v, pv, n = bars[t]
            stamp = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            w.writerow([stamp, o, h, l, c, round(pv / v, 6), round(v, 2), n])
    print(f"{out.name}: {len(seen)} trades, {len(bars)} bars", flush=True)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        main(name)
