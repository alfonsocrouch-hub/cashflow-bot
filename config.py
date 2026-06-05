import os
from dotenv import load_dotenv

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
AUTHORIZED_PHONE = os.getenv("AUTHORIZED_PHONE", "")
DB_PATH = os.getenv("DB_PATH", "cashflow.db")
APP_URL = os.getenv("APP_URL", "http://localhost:8000")
ALERT_THRESHOLD_INASCA = float(os.getenv("ALERT_THRESHOLD_INASCA", "100000"))
ALERT_THRESHOLD_APC = float(os.getenv("ALERT_THRESHOLD_APC", "50000"))
PORT = int(os.getenv("PORT", "8000"))
