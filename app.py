import os, re, sqlite3, time
from collections import defaultdict, deque
from flask import Flask, render_template, jsonify, request, send_from_directory, Response, abort
from config import Config
from ai import fallback
from ai.gemini_service import generate

SCHEMA = """
CREATE TABLE IF NOT EXISTS rsvp(id INTEGER PRIMARY KEY AUTOINCREMENT, guest_name TEXT NOT NULL, mobile_number TEXT,
 attendance_status TEXT NOT NULL CHECK(attendance_status IN('yes','no')), personal_wishes TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS guest_wishes(id INTEGER PRIMARY KEY AUTOINCREMENT, guest_name TEXT NOT NULL, message TEXT NOT NULL,
 approved INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""
_hits = defaultdict(deque)
def limited(bucket, limit, window=60):
    k = (bucket, request.remote_addr); q = _hits[k]; now = time.time()
    while q and now - q[0] > window: q.popleft()
    if len(q) >= limit: return True
    q.append(now); return False

def create_app(overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides: app.config.update(overrides)
    path = app.config["DATABASE"]
    if not os.path.isabs(path): path = os.path.join(app.root_path, path)
    app.config["DB_PATH"] = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    def db():
        c = sqlite3.connect(path); c.row_factory = sqlite3.Row; return c
    with db() as c: c.executescript(SCHEMA)

    def has(rel): return os.path.exists(os.path.join(app.static_folder, rel))
    def clean(s, n): return re.sub(r"[<>]", "", (s or "")).strip()[:n]
    def err(msg, code=400): return jsonify(ok=False, error=msg), code
    def event():
        return dict(bride="Namrata Singh", groom="Himanshu Singh", start=app.config["EVENT_START"], venue="Radha Rani Palace",
            address="Belwar Road, Sujanganj", maps_url=app.config["MAPS_URL"], contacts=app.config["CONTACTS"])

    @app.after_request
    def headers(r):
        r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "SAMEORIGIN"
        if not app.config["ALLOW_INDEXING"]: r.headers["X-Robots-Tag"] = "noindex, nofollow"
        return r

    @app.route("/")
    def index():
        media = {k: has(v) for k, v in dict(video="videos/engagement.mp4", invitation="images/invitation.jpeg",
                 music="audio/soft_instrumental.wav", bell="audio/temple_bell.mp3").items()}
        return render_template("index.html", ev=event(), contact_details=list(zip(app.config["CONTACT_NAMES"], app.config["CONTACTS"])),
                               media=media, site_url=app.config["SITE_URL"], indexing=app.config["ALLOW_INDEXING"])

    @app.get("/api/event-details")
    def event_details(): return jsonify(event())

    @app.post("/api/rsvp")
    def rsvp():
        if limited("rsvp", 5): return err("Too many requests. Please try again later.", 429)
        d = request.get_json(silent=True) or {}
        if d.get("website"): return jsonify(ok=True)  # honeypot
        name, mobile = clean(d.get("guest_name"), 80), re.sub(r"[\s-]", "", str(d.get("mobile_number") or ""))
        att, wish = d.get("attendance_status"), clean(d.get("personal_wishes"), 500)
        if len(name) < 2: return err("Please enter your name.")
        if mobile and not re.fullmatch(r"\+?\d{10,13}", mobile): return err("Invalid mobile number.")
        if att not in ("yes", "no"): return err("Please choose an attendance option.")
        with db() as c:
            if c.execute("SELECT 1 FROM rsvp WHERE lower(guest_name)=lower(?) AND COALESCE(mobile_number,'')=?", (name, mobile)).fetchone():
                return err("You have already responded.", 409)
            c.execute("INSERT INTO rsvp(guest_name,mobile_number,attendance_status,personal_wishes) VALUES(?,?,?,?)", (name, mobile or None, att, wish))
        return jsonify(ok=True), 201

    @app.post("/api/wishes")
    def post_wish():
        if limited("wish", 5): return err("Too many requests", 429)
        d = request.get_json(silent=True) or {}
        name, msg = clean(d.get("guest_name"), 80), clean(d.get("message"), 400)
        if len(name) < 2 or len(msg) < 3: return err("Name and message are required.")
        with db() as c: c.execute("INSERT INTO guest_wishes(guest_name,message,approved) VALUES(?,?,0)", (name, msg))
        return jsonify(ok=True, moderation="pending"), 201

    @app.get("/api/wishes")
    def get_wishes():
        with db() as c: rows = c.execute("SELECT guest_name,message,created_at FROM guest_wishes WHERE approved=1 ORDER BY id DESC LIMIT 50").fetchall()
        return jsonify([dict(r) for r in rows])

    def admin_ok():
        t = app.config["ADMIN_TOKEN"]; return bool(t) and request.headers.get("X-Admin-Token") == t
    @app.get("/api/admin/wishes")
    def admin_list():
        if not admin_ok(): abort(403)
        with db() as c: return jsonify([dict(r) for r in c.execute("SELECT * FROM guest_wishes WHERE approved=0 ORDER BY id").fetchall()])
    @app.post("/api/admin/wishes/<int:wid>/approve")
    def admin_approve(wid):
        if not admin_ok(): abort(403)
        with db() as c: c.execute("UPDATE guest_wishes SET approved=1 WHERE id=?", (wid,))
        return jsonify(ok=True)

    @app.get("/download-invitation")
    def dl_invitation():
        if not has("images/invitation.jpeg"): return err("Invitation image not added yet", 404)
        return send_from_directory(app.static_folder, "images/invitation.jpeg", as_attachment=True, download_name="Namrata-Himanshu-Invitation.jpeg")

    @app.get("/download-calendar")
    def dl_calendar():
        # 2:00 PM IST = 08:30 UTC. End time is not on the card; 2h placeholder.
        ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Namrata Himanshu//EN\r\nBEGIN:VEVENT\r\nUID:engagement-20261207@namrata-himanshu\r\n"
               "DTSTAMP:20261201T000000Z\r\nDTSTART:20261207T083000Z\r\nDTEND:20261207T103000Z\r\n"
               "SUMMARY:Engagement Ceremony - Namrata & Himanshu\r\nLOCATION:Radha Rani Palace\\, Belwar Road\\, Sujanganj\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
        return Response(ics, mimetype="text/calendar", headers={"Content-Disposition": "attachment; filename=engagement.ics"})

    # ---------- AI ----------
    def ai_guard():
        if limited("ai", 15): return err("Too many requests", 429)
        return None
    @app.get("/api/ai/status")
    def ai_status():
        return jsonify(gemini_configured=bool(app.config["GEMINI_API_KEY"]), model=app.config["GEMINI_MODEL"])
    @app.post("/api/ai/chat")
    def ai_chat():
        if (g := ai_guard()): return g
        msg = clean((request.get_json(silent=True) or {}).get("message"), 400)
        if not msg: return err("Empty message")
        fb = fallback.answer(msg)
        text = generate(app, "Answer the guest's question in English using only verified facts.", msg)
        return jsonify(reply=text or fb["reply"], action=fb["action"] if fb["action"] in fallback.ALLOWED_ACTIONS else None,
                       source="gemini" if text else "fallback")
    @app.post("/api/ai/welcome")
    def ai_welcome():
        if (g := ai_guard()): return g
        d = request.get_json(silent=True) or {}; name = clean(d.get("name"), 40)
        if not name: return err("Name required")
        text = generate(app, f"Write a 2-sentence royal welcome in English for guest '{name}'.", name, 300)
        return jsonify(reply=text or fallback.welcome(name), source="gemini" if text else "fallback")
    @app.post("/api/ai/blessing")
    def ai_blessing():
        if (g := ai_guard()): return g
        style = clean((request.get_json(silent=True) or {}).get("style"), 40) or "traditional"
        text = generate(app, f"Write a short (max 3 sentences) {style} blessing for Namrata and Himanshu's engagement. No invented personal history.", style, 400)
        return jsonify(reply=text or fallback.blessing(style), source="gemini" if text else "fallback")
    @app.post("/api/ai/poetry")
    def ai_poetry():
        if (g := ai_guard()): return g
        text = generate(app, "Write an original 4-line English poem for Namrata and Himanshu's engagement. No invented personal history.", "poem", 400)
        return jsonify(reply=text or fallback.poetry(), source="gemini" if text else "fallback")

    @app.errorhandler(404)
    def nf(e):
        return (jsonify(ok=False, error="Not found"), 404) if request.path.startswith("/api") else (render_template("error.html", code=404), 404)
    @app.errorhandler(403)
    def forbidden(e): return jsonify(ok=False, error="Forbidden"), 403
    @app.errorhandler(413)
    def big(e): return jsonify(ok=False, error="Too large"), 413
    return app

app = create_app()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
