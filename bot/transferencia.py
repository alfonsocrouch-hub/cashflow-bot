from datetime import date

import database as db
from bot.constants import COMPANIES, HELP_TEXT
from utils.formatters import parse_amount, fmt_money, fmt_date


def _company(msg: str):
    return COMPANIES.get(msg.strip()) or COMPANIES.get(msg.strip().lower())


def handle(state: str, data: dict, message: str) -> tuple:
    """Returns (responses, new_state, new_data)"""

    if state in ("idle_transferencia", "transferencia_origen"):
        if state == "idle_transferencia":
            return (
                ["🔄 *Transferencia Intercompany*\n\n¿Empresa de *origen* (quien envía)?\n1. INASCA Agroindustrial\n2. APC (Agro Piñas del Caribe)"],
                "transferencia_origen", {}
            )
        company = _company(message)
        if not company:
            return (["❌ Elige 1 (INASCA) o 2 (APC)."], "transferencia_origen", data)
        data["source_company"] = company
        other = "APC" if company == "INASCA" else "INASCA"
        return (
            [f"¿Empresa de *destino* (quien recibe)?\n(Solo disponible: {other})"],
            "transferencia_destino", data
        )

    elif state == "transferencia_destino":
        company = _company(message)
        if not company:
            return (["❌ Elige 1 (INASCA) o 2 (APC)."], "transferencia_destino", data)
        if company == data["source_company"]:
            return (
                ["❌ La empresa destino debe ser diferente a la de origen."],
                "transferencia_destino", data
            )
        data["dest_company"] = company
        return (["¿Monto de la transferencia en RD$?"], "transferencia_monto", data)

    elif state == "transferencia_monto":
        amount = parse_amount(message)
        if not amount or amount <= 0:
            return (["❌ Monto no válido."], "transferencia_monto", data)
        data["amount"] = amount
        return (["¿Concepto u observación de la transferencia?"], "transferencia_concepto", data)

    elif state == "transferencia_concepto":
        concept = message.strip()
        if len(concept) < 2:
            return (["❌ Ingresa un concepto válido."], "transferencia_concepto", data)
        data["concept"] = concept
        return _save(data)

    return ([HELP_TEXT], "idle", {})


def _save(data: dict) -> tuple:
    today = date.today().isoformat()
    tx_id = db.insert_transfer({
        "source_company": data["source_company"],
        "dest_company": data["dest_company"],
        "amount": data["amount"],
        "concept": data["concept"],
        "transfer_date": today,
    })

    msg = (
        f"✅ *Transferencia registrada* (#{tx_id})\n\n"
        f"🏢 Origen: {data['source_company']}\n"
        f"🏢 Destino: {data['dest_company']}\n"
        f"💵 Monto: {fmt_money(data['amount'])}\n"
        f"📅 Fecha: {fmt_date(today)}\n"
        f"📝 Concepto: {data['concept']}\n\n"
        "_Esta transferencia afecta el flujo de ambas empresas._\n\n"
        "Escribe otro comando cuando quieras."
    )
    return ([msg], "idle", {})
