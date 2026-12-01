# Namrata & Himanshu — Royal Engagement Invitation (Flask)

## Setup (Windows, VS Code)
1. Install Python 3.10+ and open this folder in VS Code.
2. `python -m venv venv` → `venv\Scripts\activate` → `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and fill it (FLASK_SECRET_KEY, ADMIN_TOKEN, optional GEMINI_API_KEY / GEMINI_MODEL, SITE_URL).
4. Add your media (the site works without them, with fallbacks):
   - `static/images/invitation.jpeg` (your invitation card; also the WhatsApp preview + download)
   - `static/videos/engagement.mp4` (hero video)
   - `static/images/bride.jpg`, `groom.jpg`, gallery photos (list them in `GALLERY` in `static/js/main.js`)
   - `static/audio/soft_instrumental.wav` is the original background music; `temple_bell.mp3` is optional (licensed files only)
5. `python app.py` → http://127.0.0.1:5000
6. Tests: `python -m unittest discover -s tests -v`

## Moderating guest wishes
`GET /api/admin/wishes` and `POST /api/admin/wishes/<id>/approve` with header `X-Admin-Token: <ADMIN_TOKEN>`. Nothing is public until approved.

## Deploy
`gunicorn -w 2 -b 0.0.0.0:8000 app:app` behind HTTPS (Render, Railway, VPS + nginx). Put `DATABASE` on a persistent disk/volume. Set `SITE_URL` to the public URL and `ALLOW_INDEXING=false` to keep it private. Debug is always off.
Note: rate limiting is in-memory per process; use Redis/Flask-Limiter for multi-worker setups.

## AI
Gemini is called only server-side. With no key (or on any failure) answers come from the rule-based fallback; the chat panel labels which one answered.
