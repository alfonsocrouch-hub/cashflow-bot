import asyncio
import logging
import os
from pathlib import Path

import uvicorn
from fastapi import BackgroundTasks, FastAPI, Form, Response
from fastapi.responses import FileResponse

from config import AUTHORIZED_PHONE, APP_URL, PORT
from database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="CashFlow Bot", docs_url=None, redoc_url=None)

Path("reports").mkdir(exist_ok=True)


@app.on_event("startup")
async def startup():
    init_db()
    logger.info("Database initialized. Authorized phone: %s", AUTHORIZED_PHONE or "(any)")
    _start_scheduler()


# ── Scheduler for balance alerts ──────────────────────────────────────────────

def _start_scheduler():
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        scheduler = AsyncIOScheduler(timezone="America/Santo_Domingo")

        @scheduler.scheduled_job("cron", hour="8,14,20", id="balance_alert")
        async def _alert_job():
            from bot.queries import check_and_send_alerts
            from services.twilio_client import send_message
            alert = await asyncio.to_thread(check_and_send_alerts)
            if alert and AUTHORIZED_PHONE:
                await send_message(AUTHORIZED_PHONE, alert)

        scheduler.start()
        logger.info("Scheduler started (alerts at 08:00, 14:00, 20:00 AST)")
    except Exception as e:
        logger.warning("Scheduler not started: %s", e)


# ── Webhook ───────────────────────────────────────────────────────────────────

@app.post("/webhook")
async def webhook(
    background_tasks: BackgroundTasks,
    From: str = Form(...),
    Body: str = Form(default=""),
    NumMedia: int = Form(default=0),
):
    """Receive incoming WhatsApp messages from Twilio."""
    from bot.conversation import process_message

    phone = From.replace("whatsapp:", "").strip()
    message = Body.strip()

    logger.info("Incoming from %s: %r", phone, message[:80])

    background_tasks.add_task(process_message, phone, message)

    # Acknowledge immediately; actual reply sent asynchronously
    return Response(
        content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>',
        media_type="text/xml",
    )


# ── File serving for Excel reports ────────────────────────────────────────────

@app.get("/reports/{token}")
async def serve_report(token: str):
    # Sanitize token — only hex chars and hyphens (UUID format)
    import re
    if not re.match(r"^[0-9a-f\-]{36}$", token):
        return Response(status_code=404)

    filepath = Path("reports") / f"{token}.xlsx"
    if not filepath.exists():
        return Response(status_code=404)

    return FileResponse(
        str(filepath),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="reporte_flujo_caja.xlsx",
    )


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "app_url": APP_URL}


# ── Dev entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=False)
