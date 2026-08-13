"""
app.py — Flask backend jo scanner.py aur index_analysis.py ko jodta hai
aur mobile browser ke liye API + UI serve karta hai.

CHALANE KA TAREEKA:
--------------------
1. pip install flask kiteconnect pandas numpy
2. Neeche API_KEY / API_SECRET daalein
3. python app.py
4. Phone/laptop browser me http://<server-ip>:5000 kholein
5. Pehli baar "Login with Kite" button dabayein — Zerodha login hoga,
   access token khud-ba-khud save ho jayega (us din ke liye valid).
6. Phone pe "Add to Home Screen" karke ye ek app jaisa icon ban jayega.

NOTE: Access token roz expire hota hai — roz ek baar "Login with Kite"
dabana hoga (isko automate karna alag topic hai, jaise TOTP-based
auto-login — chahen to wo bhi bana sakte hain).
"""

import json
import os
from flask import Flask, request, redirect, jsonify, render_template
from kiteconnect import KiteConnect

import scanner
import index_analysis

app = Flask(__name__)

API_KEY = os.environ.get("KITE_API_KEY", "YOUR_API_KEY")
API_SECRET = os.environ.get("KITE_API_SECRET", "YOUR_API_SECRET")

TOKEN_FILE = "access_token.json"


def save_access_token(token):
    with open(TOKEN_FILE, "w") as f:
        json.dump({"access_token": token}, f)


def load_access_token():
    if not os.path.exists(TOKEN_FILE):
        return None
    with open(TOKEN_FILE) as f:
        return json.load(f).get("access_token")


def get_kite():
    kite = KiteConnect(api_key=API_KEY)
    token = load_access_token()
    if not token:
        return None
    kite.set_access_token(token)
    return kite


# ------------------------- LOGIN FLOW -------------------------------------

@app.route("/login")
def login():
    kite = KiteConnect(api_key=API_KEY)
    return redirect(kite.login_url())


@app.route("/kite-callback")
def kite_callback():
    request_token = request.args.get("request_token")
    kite = KiteConnect(api_key=API_KEY)
    data = kite.generate_session(request_token, api_secret=API_SECRET)
    save_access_token(data["access_token"])
    return redirect("/")


@app.route("/api/status")
def status():
    token = load_access_token()
    return jsonify({"logged_in": token is not None})


# ------------------------- MAIN PAGE ---------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


# ------------------------- API: STOCK SCANNER -------------------------------

@app.route("/api/stocks")
def api_stocks():
    kite = get_kite()
    if kite is None:
        return jsonify({"error": "not_logged_in"}), 401
    results = scanner.scan_watchlist(kite)
    return jsonify(results)


# ------------------------- API: NIFTY / BANKNIFTY ---------------------------

@app.route("/api/index/<name>")
def api_index(name):
    kite = get_kite()
    if kite is None:
        return jsonify({"error": "not_logged_in"}), 401
    name = name.upper()
    if name not in index_analysis.INDEX_TOKENS:
        return jsonify({"error": "invalid_index"}), 400
    token = index_analysis.INDEX_TOKENS[name]
    try:
        result = index_analysis.analyze_index(kite, name, token)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
