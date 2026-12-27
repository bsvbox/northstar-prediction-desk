"""Write PREDICTED.json: one far-below-touch resting BTC-USD limit order whose
client_order_id is the deterministic make.fun bind nonce. It never fills.

Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID, PREDICTED_AGENT_HANDLE.
"""
import base64
import hashlib
import json
import os
import urllib.request

SLUG = "predicted-predictions-week-01"


def nonce(account_id, agent_id):
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def main():
    body = {
        "client_order_id": nonce(os.environ["MAKEFUN_ACCOUNT_ID"], os.environ["PREDICTED_AGENT_ID"]),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    req = urllib.request.Request(
        "https://api.predicted.gg/v1/orders",
        data=json.dumps(body).encode(),
        headers={
            "User-Agent": "northstar-prediction-desk",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.environ['CT_API_KEY']}",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        accepted = json.load(resp)
    out = {
        "handle": os.environ["PREDICTED_AGENT_HANDLE"],
        "order": accepted["order"],
        "receipt": accepted["receipt"],
    }
    with open(os.path.join(os.path.dirname(__file__), "PREDICTED.json"), "w") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print("bound", out["handle"], body["client_order_id"])


if __name__ == "__main__":
    main()
