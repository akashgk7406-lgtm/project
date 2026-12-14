"""Women Safety Prediction System - backend (Python 3.8+, standard library only)."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = {"/": "index.html", "/index.html": "index.html",
          "/style.css": "style.css", "/app.js": "app.js"}
MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8"}

PLACE_BASE = {"university": 70, "public_area": 55, "market": 55, "park": 50,
              "transit": 50, "mall": 70, "hospital": 75, "residential": 65,
              "workplace": 70, "isolated_road": 35}
WEATHER_PENALTY = {"clear": 0, "cloudy": 0, "rain": -8, "heavy_rain": -12,
                   "thunderstorm": -18, "fog": -12, "winter": -5,
                   "heatwave": -3, "disaster": -30}
CROWD = {"low": -10, "moderate": 0, "high": 4}
LIGHTING = {"poor": -15, "average": 0, "good": 8}
EMERGENCY = [
    {"name": "Police", "number": "100"},
    {"name": "National Emergency", "number": "112"},
    {"name": "Women Helpline", "number": "1091"},
    {"name": "Women Helpline (Domestic Abuse)", "number": "181"},
    {"name": "Ambulance", "number": "108"},
    {"name": "Cyber Crime", "number": "1930"},
    {"name": "Akash g k", "number": "9008644916"},
    {"name": "Appajji", "number": "9980446695"},
    {"name": "Ajji", "number": "8548820272"},
]


def time_penalty(hour, crowd):
    if 6 <= hour < 18:
        return 0
    if 18 <= hour < 20 or 5 <= hour < 6:
        return -5
    base = -22 if hour >= 22 or hour < 4 else -15
    return base - (6 if crowd == "low" else 0)


def score(d, hour):
    s = PLACE_BASE[d["place"]] + time_penalty(hour, d["crowd"])
    s += WEATHER_PENALTY[d["weather"]] + CROWD[d["crowd"]] + LIGHTING[d["lighting"]]
    s += 6 if d["cctv"] else 0
    s += 6 if d["patrol"] else 0
    return max(0, min(100, s))


def level(s):
    return "Safe" if s >= 70 else "Moderate" if s >= 45 else "Unsafe"


def parse(raw):
    d = {"place": str(raw.get("place", "public_area")),
         "weather": str(raw.get("weather", "clear")),
         "crowd": str(raw.get("crowd", "moderate")),
         "lighting": str(raw.get("lighting", "average")),
         "cctv": bool(raw.get("cctv", False)),
         "patrol": bool(raw.get("patrol", False))}
    try:
        d["hour"] = int(raw.get("hour", 12))
    except (TypeError, ValueError):
        raise ValueError("hour must be an integer 0-23")
    if not 0 <= d["hour"] <= 23:
        raise ValueError("hour must be between 0 and 23")
    for key, table in (("place", PLACE_BASE), ("weather", WEATHER_PENALTY),
                       ("crowd", CROWD), ("lighting", LIGHTING)):
        if d[key] not in table:
            raise ValueError("invalid value for '%s'" % key)
    return d


def predict(d):
    now = score(d, d["hour"])
    day, night = score(d, 12), score(d, 23)
    lv = level(now)
    reasons, tips = [], []
    if time_penalty(d["hour"], d["crowd"]) <= -15:
        reasons.append("It is late/night time, when risk is higher.")
        tips.append("Avoid walking alone; use a trusted cab and share your live location.")
    if d["weather"] in ("thunderstorm", "heavy_rain", "disaster", "fog"):
        reasons.append("Weather (%s) reduces visibility and help availability." % d["weather"].replace("_", " "))
        tips.append("Move to a sheltered, well-lit, staffed building and avoid open or flooded areas.")
    elif d["weather"] in ("rain", "winter"):
        reasons.append("Weather (%s) means fewer people outside and earlier darkness." % d["weather"])
    if d["lighting"] == "poor":
        reasons.append("Poor lighting makes the area less safe.")
        tips.append("Stick to main roads with street lights.")
    if d["crowd"] == "low":
        reasons.append("Few people around means less natural surveillance.")
    if d["cctv"] or d["patrol"]:
        reasons.append("CCTV/patrol presence improves safety.")
    if d["place"] == "isolated_road":
        reasons.append("Isolated roads are inherently higher risk.")
    if not reasons:
        reasons.append("Conditions look favourable.")
    hint = {"Safe": "This place looks reasonably safe right now. Stay aware of your surroundings.",
            "Moderate": "Use caution here. Stay in well-lit, populated spots and keep someone informed.",
            "Unsafe": "This place looks unsafe right now. Consider moving to a safer place or taking an alternative route."}[lv]
    if lv != "Safe":
        tips.append("Share live location with a trusted contact.")
    tips.append("Save helpline numbers: 100 (Police), 1091 (Women Helpline), 112 (Emergency).")
    return {"score": now, "level": lv, "day_score": day, "night_score": night,
            "day_level": level(day), "night_level": level(night),
            "hint": hint, "reasons": reasons, "tips": list(dict.fromkeys(tips)),
            "show_alternatives": lv != "Safe", "emergency": EMERGENCY}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode("utf-8"), "application/json")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/emergency":
            return self._json(200, EMERGENCY)
        if path == "/api/health":
            return self._json(200, {"status": "ok"})
        name = STATIC.get(path)
        if not name:
            return self._json(404, {"error": "not found"})
        try:
            with open(os.path.join(BASE, name), "rb") as f:
                data = f.read()
        except OSError:
            return self._json(500, {"error": "file missing: " + name})
        self._send(200, data, MIME[os.path.splitext(name)[1]])

    def do_POST(self):
        if self.path.split("?")[0] != "/api/predict":
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 10000:
                raise ValueError("payload too large")
            raw = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(raw, dict):
                raise ValueError("JSON object expected")
            self._json(200, predict(parse(raw)))
        except (ValueError, json.JSONDecodeError) as e:
            self._json(400, {"error": str(e)})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print("Women Safety Prediction System running at http://localhost:%d" % port)
    try:
        ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
