import os
from dotenv import load_dotenv
load_dotenv()
class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or os.urandom(24).hex()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
    SITE_URL = os.getenv("SITE_URL", "http://127.0.0.1:5000")
    ALLOW_INDEXING = os.getenv("ALLOW_INDEXING", "false").lower() == "true"
    EVENT_START = os.getenv("EVENT_START", "2026-12-07T14:00:00+05:30")
    MAPS_URL = os.getenv("MAPS_URL", "https://www.google.com/maps/search/?api=1&query=Radha+Rani+Palace+Belwar+Road+Sujanganj")
    CONTACTS = [os.getenv("CONTACT_1", "9956845446"), os.getenv("CONTACT_2", "7007342818")]
    CONTACT_NAMES = ["Vinay Singh", "Aditya Singh"]
    DATABASE = os.getenv("DATABASE", "instance/engagement.db")
    MAX_CONTENT_LENGTH = 16 * 1024
    DEBUG = False
