# main.py
import os
import random
import string
import requests
from time import localtime, strftime, sleep
from flask import Flask, request, render_template_string

app = Flask(__name__)

# --- Config from env ---
BIN_KEY = os.environ.get("BIN_KEY")           # required to authenticate (your 'key')
BIN_ID = os.environ.get("BIN_ID")             # optional: if present, update this bin; if not, create new
BIN_HEADER = os.environ.get("BIN_HEADER", "X-Master-Key")  # header name JSONBin expects (default common)
BIN_API_BASE = os.environ.get("BIN_API_BASE", "https://api.jsonbin.io/v3")  # base API URL (default jsonbin.io v3)
# Example: on Render set BIN_KEY (and optionally BIN_ID). Do NOT commit keys to git.

class SapphireGen:
    def __init__(self, code_type: str, prox="False", codes=1):
        self.type = code_type
        self.codes = int(codes)
        self.proxies = prox
        self.session = requests.Session()
        self.prox_api = "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt"

    def __proxies__(self):
        try:
            r = self.session.get(self.prox_api, timeout=15)
            r.raise_for_status()
            lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()]
            # store in memory as list
            return [f"https://{p}" for p in lines]
        except Exception:
            return []

    def send_to_bin(self, code):
        """
        Send the valid code to the JSON storage (jsonbin.io style).
        Behavior:
         - If BIN_ID provided: update existing bin via PUT to /b/<BIN_ID>
           (we will GET the content first and append into 'valid_codes' list)
         - Else: create new bin via POST to /bins with content {"valid_codes":[code]}
        """
        if not BIN_KEY:
            return {"ok": False, "error": "BIN_KEY not set in env"}

        headers = {
            BIN_HEADER: BIN_KEY,
            "Content-Type": "application/json"
        }

        # If BIN_ID exists -> try to GET existing, append, then PUT
        if BIN_ID:
            get_url = f"{BIN_API_BASE}/bins/{BIN_ID}"
            put_url = f"{BIN_API_BASE}/bins/{BIN_ID}"
            try:
                # GET existing content
                g = self.session.get(get_url, headers=headers, timeout=10)
                if g.status_code == 200:
                    data = g.json().get("record", {})
                else:
                    # If can't GET, initialize empty
                    data = {}
                # Ensure list
                codes_list = data.get("valid_codes", [])
                if not isinstance(codes_list, list):
                    codes_list = []
                codes_list.append({"code": code, "time": strftime("%Y-%m-%d %H:%M:%S", localtime())})
                data["valid_codes"] = codes_list
                p = self.session.put(put_url, headers=headers, json=data, timeout=10)
                if p.status_code in (200, 201):
                    return {"ok": True, "action": "updated", "status_code": p.status_code}
                else:
                    return {"ok": False, "status_code": p.status_code, "text": p.text}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        else:
            # Create new bin
            post_url = f"{BIN_API_BASE}/bins"
            payload = {
                "valid_codes": [
                    {"code": code, "time": strftime("%Y-%m-%d %H:%M:%S", localtime())}
                ]
            }
            try:
                p = self.session.post(post_url, headers=headers, json=payload, timeout=10)
                if p.status_code in (200, 201):
                    resp = p.json()
                    # try to extract created id if available
                    created_id = resp.get("metadata", {}).get("id") or resp.get("id") or resp.get("record", {}).get("id")
                    return {"ok": True, "action": "created", "status_code": p.status_code, "id": created_id, "response": resp}
                else:
                    return {"ok": False, "status_code": p.status_code, "text": p.text}
            except Exception as e:
                return {"ok": False, "error": str(e)}

    def generate(self, scrape="False"):
        results = []
        proxies_pool = []
        if scrape == "True" and self.proxies == "True":
            proxies_pool = self.__proxies__()

        for i in range(self.codes):
            try:
                prox = None
                if self.proxies == "True" and proxies_pool:
                    prox_choice = random.choice(proxies_pool)
                    prox = {"http": prox_choice, "https": prox_choice}

                if self.type == "boost":
                    code = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(24))
                else:
                    code = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(16))

                url = f"https://discordapp.com/api/entitlements/gift-codes/{code}"
                try:
                    r = self.session.get(url, proxies=prox, timeout=10)
                    status = r.status_code
                except requests.exceptions.RequestException as e:
                    results.append(f"[{strftime('%H:%M', localtime())}] Network error for {code}: {e}")
                    continue

                if status == 200:
                    results.append(f"[{strftime('%H:%M', localtime())}] discord.gift/{code} | VALID")
                    # send to remote bin
                    send_resp = self.send_to_bin(code)
                    results.append(f" -> remote save: {send_resp}")
                elif status == 404:
                    results.append(f"[{strftime('%H:%M', localtime())}] discord.gift/{code} | invalid")
                elif status == 429:
                    results.append(f"[{strftime('%H:%M', localtime())}] discord.gift/{code} | ratelimited")
                else:
                    results.append(f"[{strftime('%H:%M', localtime())}] discord.gift/{code} | status {status}")

                # polite pause to avoid local rate issues
                if (i + 1) % 3 == 0:
                    results.append(f"[{strftime('%H:%M', localtime())}] Throttle pause 3s")
                    sleep(3)

            except Exception as e:
                results.append(f"[{strftime('%H:%M', localtime())}] EXCEPTION: {e}")

        results.append(f"[{strftime('%H:%M', localtime())}] Done. Checked {self.codes} codes.")
        return "<br>".join(results)


# --- Simple web UI ---
HTML_FORM = """
<!doctype html>
<html>
  <head>
    <meta charset="utf-8"/>
    <title>SapphireGen Web</title>
  </head>
  <body style="font-family: Arial; margin:20px">
    <h2>SapphireGen</h2>
    <p><strong>Env:</strong> BIN_KEY is {bin_key_set}. BIN_ID is {bin_id_set}.</p>
    <form method="post">
      <label>Code type:
        <select name="code_type">
          <option value="classic">classic</option>
          <option value="boost">boost</option>
        </select>
      </label><br><br>

      <label>Use proxies:
        <select name="prox">
          <option value="False">False</option>
          <option value="True">True</option>
        </select>
      </label><br><br>

      <label>Scrape proxies:
        <select name="scrape_proxy">
          <option value="False">False</option>
          <option value="True">True</option>
        </select>
      </label><br><br>

      <label>Number of codes:
        <input type="number" name="codes" value="5" min="1" max="1000"/>
      </label><br><br>

      <button type="submit">Run</button>
    </form>

    {% if output %}
      <h3>Output</h3>
      <div style="white-space: pre-wrap; border:1px solid #ddd; padding:10px; background:#fafafa;">{{ output|safe }}</div>
    {% endif %}
  </body>
</html>
""".format(bin_key_set=("set" if BIN_KEY else "NOT set"), bin_id_set=(BIN_ID or "not set"))


@app.route("/", methods=["GET", "POST"])
def index():
    output = None
    if request.method == "POST":
        code_type = request.form.get("code_type", "classic")
        prox = request.form.get("prox", "False")
        scrape_proxy = request.form.get("scrape_proxy", "False")
        codes = request.form.get("codes", "5")

        gen = SapphireGen(code_type=code_type, prox=prox, codes=codes)
        output = gen.generate(scrape=scrape_proxy)
    return render_template_string(HTML_FORM, output=output)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # For production on Render, use the environment PORT they provide
    app.run(host="0.0.0.0", port=port)
