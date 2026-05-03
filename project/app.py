from flask import Flask, render_template, request
import requests
import re
import random

app = Flask(__name__)

WEIGHTS = {
    "price": 0.5,
    "liquidity": 0.3,
    "latency": 0.2
}

# ---------------- NLP ----------------
def nlp_parser(statement):
    statement = statement.lower()

    asset = "oil" if "oil" in statement else "bitcoin" if "btc" in statement else None
    direction = "above" if "above" in statement else "below"

    match = re.search(r"\$?(\d+)", statement)
    threshold = int(match.group(1)) if match else None

    return {"asset": asset, "direction": direction, "threshold": threshold}

# ---------------- APIs ----------------
def fetch_polymarket():
    try:
        url = "https://gamma-api.polymarket.com/markets"
        data = requests.get(url, timeout=5).json()

        return [{
            "source": "Polymarket",
            "title": m.get("question", ""),
            "price": float(m.get("outcomes", [{}])[0].get("price", 0.5)),
            "liquidity": float(m.get("liquidity", 1000)),
            "latency": random.uniform(0.1, 0.5)
        } for m in data]
    except:
        return []

def fetch_kalshi():
    try:
        url = "https://trading-api.kalshi.com/v1/markets"
        data = requests.get(url, timeout=5).json()

        return [{
            "source": "Kalshi",
            "title": m.get("title", ""),
            "price": float(m.get("yes_bid", 50)) / 100,
            "liquidity": float(m.get("volume", 1000)),
            "latency": random.uniform(0.2, 0.6)
        } for m in data.get("markets", [])]
    except:
        return []

def fetch_hl():
    return [{
        "source": "Hyperliquid",
        "title": "Will oil exceed $50 this month?",
        "price": 0.55,
        "liquidity": 5000,
        "latency": 0.15
    }]

# ---------------- Logic ----------------
def match_markets(intent, markets):
    results = []
    for m in markets:
        t = m["title"].lower()
        if intent["asset"] and intent["asset"] in t:
            if intent["threshold"] and str(intent["threshold"]) in t:
                results.append(m)
    return results if results else markets[:5]

def normalize(vals):
    min_v, max_v = min(vals), max(vals)
    return [(v - min_v) / (max_v - min_v) if max_v != min_v else 1 for v in vals]

def score_markets(markets):
    prices = [1 - m["price"] for m in markets]
    liquidity = [m["liquidity"] for m in markets]
    latency = [m["latency"] for m in markets]

    np, nl, nt = normalize(prices), normalize(liquidity), normalize(latency)

    for i, m in enumerate(markets):
        m["score"] = round(
            WEIGHTS["price"] * np[i] +
            WEIGHTS["liquidity"] * nl[i] -
            WEIGHTS["latency"] * nt[i], 4
        )
    return markets

# ---------------- Routes ----------------
@app.route("/", methods=["GET", "POST"])
def index():
    result = None

    if request.method == "POST":
        statement = request.form["statement"]

        intent = nlp_parser(statement)
        markets = fetch_polymarket() + fetch_kalshi() + fetch_hl()
        matched = match_markets(intent, markets)
        scored = score_markets(matched)
        best = max(scored, key=lambda x: x["score"])

        result = {
            "intent": intent,
            "markets": scored,
            "best": best
        }

    return render_template("index.html", result=result)

if __name__ == "__main__":
    app.run(debug=True)