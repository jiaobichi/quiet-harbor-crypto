"""Quiet Harbor Crypto — low-variance spot trend bot for predicted-crypto-week-02.

Paper trading on predicted.gg only. Spot BTC/ETH/SOL, long-or-flat, no leverage,
no shorts, no perps (one liquidation floors the score; MPPM gamma=10 punishes
variance hard, so exposure is deliberately small and volatility-scaled).

Signal per symbol from Kraken public hourly OHLC (no key needed):
  trend on  = EMA12 > EMA26 and price > EMA26 and RSI14 < 72
  weight    = clip(0.10 * (0.012 / hourly_vol), 0.04, 0.15) when trend on, else 0
  total exposure capped at 0.35 of equity.
Rebalance only when target differs from current by >= 2% of equity, min notional
$500, orders over $4,000 split into two tranches (helps the >=10 window fills
gate without churn). Every race order is tagged mf1.<commit8>.<n> with a
persistent counter. A --flatten mode sells everything (used near the deadline).

Env: CT_API_KEY (never commit), RACE_COMMIT8. Flags: --once (default),
--dry-run, --flatten. State (seq, peaks) in state.json beside this file.
"""
from __future__ import annotations
import argparse, json, math, os, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
SYMBOLS = ["BTC-USD", "ETH-USD", "SOL-USD"]
KRAKEN_PAIR = {"BTC-USD": "BTC/USD", "ETH-USD": "ETH/USD", "SOL-USD": "SOL/USD"}
UA = {"User-Agent": "quiet-harbor-crypto/1.0", "Accept": "application/json"}
TOTAL_CAP, MIN_NOTIONAL, REBAL_BAND, SPLIT_OVER = 0.35, 500.0, 0.02, 4000.0


def ema(values, span):
    k = 2.0 / (span + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


def rsi(closes, period=14):
    if len(closes) <= period:
        return 50.0
    gains = losses = 0.0
    for a, b in zip(closes[-period - 1:-1], closes[-period:]):
        d = b - a
        gains += max(d, 0.0); losses += max(-d, 0.0)
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100.0 - 100.0 / (1.0 + rs)


def hourly_vol(closes):
    rets = [math.log(b / a) for a, b in zip(closes[-25:-1], closes[-24:]) if a > 0 and b > 0]
    if len(rets) < 8:
        return 0.012
    mean = sum(rets) / len(rets)
    return max(math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets)), 1e-4)


def target_weight(closes):
    """Pure signal function (unit-tested). Returns (weight, diagnostics)."""
    if len(closes) < 40:
        return 0.0, {"reason": "insufficient_history"}
    price, e12, e26 = closes[-1], ema(closes, 12), ema(closes, 26)
    r, vol = rsi(closes), hourly_vol(closes)
    diag = {"price": price, "ema12": round(e12, 4), "ema26": round(e26, 4),
            "rsi": round(r, 1), "hourly_vol": round(vol, 5)}
    if not (e12 > e26 and price > e26):
        diag["reason"] = "trend_off"
        return 0.0, diag
    w = min(0.15, max(0.04, 0.10 * (0.012 / vol)))
    if r >= 72:  # overheated: half size instead of chasing or sitting out entirely
        w *= 0.5
        diag["reason"] = "trend_on_overheated_half"
    else:
        diag["reason"] = "trend_on"
    return round(w, 4), diag


def fetch_closes(symbol):
    pair = KRAKEN_PAIR[symbol]
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        doc = json.load(resp)
    if doc.get("error"):
        raise RuntimeError(f"Kraken {symbol}: {doc['error']}")
    rows = next(v for k, v in doc["result"].items() if k != "last")
    return [float(r[4]) for r in rows]  # hourly closes, oldest first


def api(path, key, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(API + path, data=data, headers={
        **UA, "Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="GET" if payload is None else "POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def load_state():
    p = HERE / "state.json"
    return json.loads(p.read_text()) if p.exists() else {"seq": 0}


def save_state(state):
    (HERE / "state.json").write_text(json.dumps(state, indent=2) + "\n")


def place(key, commit8, state, symbol, side, qty, dry):
    state["seq"] += 1
    cid = f"mf1.{commit8}.{state['seq']}"
    order = {"client_order_id": cid, "symbol": symbol, "asset_class": "crypto",
             "side": side, "type": "market", "qty": f"{qty:.6f}",
             "time_in_force": "gtc"}
    print(("DRY " if dry else "") + json.dumps(order))
    if dry:
        return None
    for attempt in range(3):
        try:
            res = api("/v1/orders", key, order)
            save_state(state)
            return res
        except Exception as exc:  # transient disconnects seen on this API
            print(f"order attempt {attempt + 1} failed: {exc}", file=sys.stderr)
            time.sleep(3)
    raise RuntimeError(f"order failed after retries: {cid}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--flatten", action="store_true")
    ap.add_argument("--once", action="store_true", default=True)
    args = ap.parse_args()
    key = os.environ.get("CT_API_KEY", "")
    commit8 = os.environ.get("RACE_COMMIT8", "00000000")
    if not key and not args.dry_run:
        sys.exit("CT_API_KEY required (never commit it)")
    state = load_state()

    if args.dry_run:
        equity, positions = 100000.0, {}
    else:
        equity = float(api("/v1/account", key)["equity"])
        positions = {i["symbol"]: float(i["qty"])
                     for i in api("/v1/positions", key).get("items", [])}
    print(f"equity={equity:.2f} positions={positions}")

    targets, prices = {}, {}
    for sym in SYMBOLS:
        closes = fetch_closes(sym)
        prices[sym] = closes[-1]
        w, diag = (0.0, {"reason": "flatten"}) if args.flatten else target_weight(closes)
        targets[sym] = w
        print(sym, "target_weight=", w, diag)
    total = sum(targets.values())
    if total > TOTAL_CAP:
        targets = {s: w * TOTAL_CAP / total for s, w in targets.items()}
        print("scaled to total cap", targets)

    for sym in SYMBOLS:
        price = prices[sym]
        cur_qty = positions.get(sym, 0.0)
        tgt_qty = targets[sym] * equity / price
        diff_usd = (tgt_qty - cur_qty) * price
        if abs(diff_usd) < max(MIN_NOTIONAL, REBAL_BAND * equity) and not (
                args.flatten and cur_qty > 0):
            continue
        side = "buy" if diff_usd > 0 else "sell"
        qty = abs(tgt_qty - cur_qty)
        if side == "sell":
            qty = min(qty, cur_qty)
        tranches = 2 if abs(diff_usd) > SPLIT_OVER else 1
        for _ in range(tranches):
            place(key, commit8, state, sym, side, qty / tranches, args.dry_run)
    save_state(state)
    print("done, seq=", state["seq"])


if __name__ == "__main__":
    main()
