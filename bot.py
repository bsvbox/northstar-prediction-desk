"""Northstar Prediction Desk: diversified favourite-carry bot for predicted.gg.

Strategy (built for MPPM gamma=10, which punishes variance hard):
- Scan Polymarket's most traded open markets (public Gamma + CLOB books).
- Buy the favourite side only: mid 0.82-0.965, spread <= 0.025, heavy 24h
  volume, resolving 1-45 days out. Favourites are systematically underpriced
  relative to longshots (favourite-longshot bias) and drift toward 1.00 as
  resolution nears, giving small steady carry instead of lottery swings.
- Size small and wide: ~1.6% of equity per contract, up to 24 contracts,
  total deployed capped near 38% of equity, one position per event slug.
- Exit rules each run: take profit at mid >= 0.985 (recycle the cash),
  cut at mid <= 0.65 (thesis broken), trim any position above 2.6% of equity.
- Every race order is tagged mf1.<commit8>.<n>. Paper trading only; the API
  key comes from the environment and is never committed.

Env: CT_API_KEY, RACE_COMMIT8. Optional: DRY_RUN=1 to print without ordering.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("RACE_COMMIT8", "").lower()
DRY = os.environ.get("DRY_RUN") == "1"
UA = "northstar-prediction-desk"

MIN_MID, MAX_MID = 0.82, 0.965
MAX_SPREAD = 0.025
MIN_VOLUME = 40_000.0
MIN_DAYS, MAX_DAYS = 0.7, 45.0
MAX_POSITIONS = 24
POS_FRAC = 0.016
MAX_DEPLOYED = 0.38
TAKE_PROFIT = 0.985
STOP = 0.65
TRIM_FRAC = 0.026

_seq = int(time.time())


def fetch(url, payload=None, auth=False):
    headers = {"User-Agent": UA, "Accept": "application/json", "Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = f"Bearer {KEY}"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode() if payload is not None else None, headers=headers
    )
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except Exception as exc:  # predicted.gg sometimes drops a connection
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def symbol_for(slug, side, token):
    suffix = f"_{side}.POLYMARKET"
    name = re.sub(r"[^A-Z0-9]+", "_", slug.upper()).strip("_")
    room = 64 - len(suffix)
    if len(name) > room:
        digest = hashlib.sha256(f"{name}:{token}".encode()).hexdigest()[:8].upper()
        name = f"{name[: room - 9].rstrip('_')}_{digest}"
    return name + suffix


def scan():
    """Return candidate favourites: dicts with symbol, slug, mid, bid, ask, volume, days."""
    markets = []
    for offset in range(0, 500, 100):
        markets += fetch(
            "https://gamma-api.polymarket.com/markets?active=true&closed=false"
            f"&order=volume24hr&ascending=false&limit=100&offset={offset}"
        )
    now = time.time()
    legs = {}
    for m in markets:
        slug = m.get("slug")
        tokens = m.get("clobTokenIds") or []
        if isinstance(tokens, str):
            tokens = json.loads(tokens)
        if not slug or len(tokens) != 2 or not m.get("endDate"):
            continue
        try:
            ends = datetime.fromisoformat(m["endDate"].replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        days = (ends - now) / 86400
        volume = float(m.get("volume24hr") or 0)
        if not (MIN_DAYS <= days <= MAX_DAYS) or volume < MIN_VOLUME:
            continue
        for side, token in zip(("YES", "NO"), tokens):
            legs[token] = {
                "symbol": symbol_for(slug, side, token),
                "slug": slug,
                "volume": volume,
                "days": days,
            }
    books = {}
    tokens = list(legs)
    for i in range(0, len(tokens), 100):
        for doc in fetch(
            "https://clob.polymarket.com/books",
            [{"token_id": t} for t in tokens[i : i + 100]],
        ):
            bids = [float(x["price"]) for x in doc.get("bids") or []]
            asks = [float(x["price"]) for x in doc.get("asks") or []]
            if bids and asks:
                books[doc["asset_id"]] = (max(bids), min(asks))
    out = []
    for token, leg in legs.items():
        if token not in books:
            continue
        bid, ask = books[token]
        mid = (bid + ask) / 2
        if MIN_MID <= mid <= MAX_MID and ask - bid <= MAX_SPREAD:
            # Prefer liquid, nearer-dated, tighter favourites with room to drift.
            leg.update(mid=mid, bid=bid, ask=ask)
            leg["score"] = (
                math.log10(leg["volume"])
                + 2.0 * (1 - mid)
                - 8.0 * (ask - bid)
                - 0.03 * leg["days"]
            )
            out.append(leg)
    out.sort(key=lambda c: c["score"], reverse=True)
    # One leg per event, best first.
    seen, deduped = set(), []
    for c in out:
        if c["slug"] in seen:
            continue
        seen.add(c["slug"])
        deduped.append(c)
    return deduped


def order(side, symbol, notional=None, qty=None):
    global _seq
    _seq += 1
    body = {
        "client_order_id": f"mf1.{COMMIT8}.{_seq}",
        "symbol": symbol,
        "asset_class": "prediction",
        "side": side,
        "type": "market",
        "time_in_force": "gtc",
    }
    if notional is not None:
        body["notional"] = f"{notional:.2f}"
    if qty is not None:
        body["qty"] = qty
    if DRY:
        print("DRY", body)
        return {"order": {"status": "dry"}}
    return fetch(f"{API}/v1/orders", body, auth=True)


def main():
    if not KEY or not re.fullmatch(r"[0-9a-f]{8}", COMMIT8):
        print("CT_API_KEY and RACE_COMMIT8 (8 hex) are required", file=sys.stderr)
        return 1
    account = fetch(f"{API}/v1/account", auth=True)
    equity = float(account["equity"])
    positions = {}
    for item in fetch(f"{API}/v1/positions", auth=True).get("items", []):
        if float(item.get("qty") or 0) > 0:
            positions[item["symbol"]] = item
    candidates = scan()
    by_symbol = {c["symbol"]: c for c in candidates}
    print(f"equity={equity:.2f} held={len(positions)} candidates={len(candidates)}")

    deployed = 0.0
    # Exits and trims first, using live mids where the scan still sees the leg.
    for symbol, pos in list(positions.items()):
        qty = float(pos["qty"])
        cand = by_symbol.get(symbol)
        mid = cand["mid"] if cand else None
        value = qty * mid if mid else 0.0
        deployed += value
        reason = None
        if mid is not None and mid >= TAKE_PROFIT:
            reason = f"take-profit mid={mid:.3f}"
        elif mid is not None and mid <= STOP:
            reason = f"stop mid={mid:.3f}"
        if reason:
            print(f"sell all {symbol} qty={pos['qty']} {reason}")
            try:
                print(order("sell", symbol, qty=str(pos["qty"]))["order"]["status"])
                deployed -= value
                del positions[symbol]
            except Exception as exc:
                print(f"  refused: {exc}", file=sys.stderr)
        elif mid and value > TRIM_FRAC * equity:
            excess = value - POS_FRAC * equity
            sell_qty = f"{math.floor(excess / mid * 100) / 100:.2f}"
            print(f"trim {symbol} qty={sell_qty} value={value:.0f}")
            try:
                print(order("sell", symbol, qty=sell_qty)["order"]["status"])
                deployed -= excess
            except Exception as exc:
                print(f"  refused: {exc}", file=sys.stderr)

    # Entries: fill the book up to the position and deployment caps.
    target = POS_FRAC * equity
    for cand in candidates:
        if len(positions) >= MAX_POSITIONS or deployed + target > MAX_DEPLOYED * equity:
            break
        if cand["symbol"] in positions:
            continue
        print(
            f"buy ${target:.0f} {cand['symbol']} mid={cand['mid']:.3f} "
            f"spread={cand['ask']-cand['bid']:.3f} vol={cand['volume']:.0f} days={cand['days']:.1f}"
        )
        # Slice each entry into five tranches: gentler fills on thin books
        # and a steadier order tape across the race window.
        filled = 0.0
        for _ in range(5):
            try:
                result = order("buy", cand["symbol"], notional=target / 5)
                print(" ", result.get("order", {}).get("status", "accepted"))
                filled += target / 5
            except Exception as exc:
                print(f"  tranche refused: {exc}", file=sys.stderr)
        if filled:
            positions[cand["symbol"]] = {}
            deployed += filled
    print(f"done held={len(positions)} deployed~{deployed:.0f} ({deployed/equity:.1%} of equity)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
