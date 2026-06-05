"""
Main conversation router. Receives (phone, message), updates state, dispatches
to the right handler, and sends responses via Twilio.
"""
import asyncio
import logging
import re

import database as db
from bot.constants import HELP_TEXT
from bot import ingreso, egreso, transferencia
from bot.queries import handle_saldo, handle_cobros, handle_reporte, handle_proyeccion
from services.twilio_client import send_message
from config import AUTHORIZED_PHONE

logger = logging.getLogger(__name__)


async def process_message(phone: str, raw_message: str):
    # Normalize phone
    phone = phone.replace("whatsapp:", "").strip()
    auth = AUTHORIZED_PHONE.replace("whatsapp:", "").strip()

    if auth and phone != auth:
        logger.warning("Unauthorized from %s", phone)
        return

    message = raw_message.strip()

    try:
        state, data = await asyncio.to_thread(db.get_state, phone)

        # Global cancel
        if message.lower() in ("cancelar", "cancel", "salir", "exit"):
            await asyncio.to_thread(db.save_state, phone, "idle", {})
            await send_message(phone, "❌ Operación cancelada.\n\n" + HELP_TEXT)
            return

        responses, new_state, new_data = await asyncio.to_thread(
            _route, state, data, message
        )

        await asyncio.to_thread(db.save_state, phone, new_state, new_data)

        for resp in responses:
            await send_message(phone, resp)

    except Exception:
        logger.exception("Error processing message from %s", phone)
        await asyncio.to_thread(db.save_state, phone, "idle", {})
        await send_message(phone, "❌ Error interno. Por favor intenta nuevamente.")


def _route(state: str, data: dict, message: str) -> tuple:
    msg = message.lower().strip()

    # ── Idle commands ─────────────────────────────────────────────────────
    if state == "idle":
        if msg == "ingreso":
            return ingreso.handle("idle_ingreso", {}, message)
        if msg == "egreso":
            return egreso.handle("idle_egreso", {}, message)
        if msg == "transferencia":
            return transferencia.handle("idle_transferencia", {}, message)
        if msg == "saldo":
            return (handle_saldo(), "idle", {})
        if msg == "cobros":
            return (handle_cobros(), "idle", {})
        if msg == "reporte":
            return (handle_reporte(), "idle", {})
        if re.match(r"^proyecci[oó]n?(\s+\d+)?$", msg):
            parts = msg.split()
            months = int(parts[1]) if len(parts) > 1 else 3
            months = max(1, min(18, months))
            return (handle_proyeccion(months), "idle", {})
        # Unknown command — show help
        return ([HELP_TEXT], "idle", {})

    # ── Active flows ──────────────────────────────────────────────────────
    if state.startswith("ingreso_"):
        return ingreso.handle(state, data, message)
    if state.startswith("egreso_"):
        return egreso.handle(state, data, message)
    if state.startswith("transferencia_"):
        return transferencia.handle(state, data, message)

    # Fallback
    return ([HELP_TEXT], "idle", {})
