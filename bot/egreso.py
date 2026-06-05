from datetime import date

import database as db
from bot.constants import COMPANIES, EXPENSE_CATEGORIES, SUBCATS_BY_CATEGORY, HELP_TEXT
from utils.formatters import parse_amount, parse_date, fmt_money, fmt_date, list_opts


def _company(msg: str):
    return COMPANIES.get(msg.strip()) or COMPANIES.get(msg.strip().lower())


def handle(state: str, data: dict, message: str) -> tuple:
    """Returns (responses, new_state, new_data)"""

    if state in ("idle_egreso", "egreso_empresa"):
        if state == "idle_egreso":
            return (
                ["📋 *Registrar Egreso*\n\n¿Para qué empresa?\n1. INASCA Agroindustrial\n2. APC (Agro Piñas del Caribe)"],
                "egreso_empresa", {}
            )
        company = _company(message)
        if not company:
            return (["❌ Elige 1 (INASCA) o 2 (APC)."], "egreso_empresa", data)
        data["company"] = company
        return (
            [f"¿Categoría del gasto?\n\n{list_opts(EXPENSE_CATEGORIES)}"],
            "egreso_categoria", data
        )

    elif state == "egreso_categoria":
        cat = EXPENSE_CATEGORIES.get(message.strip())
        if not cat:
            return (
                [f"❌ Categoría no válida. Elige:\n\n{list_opts(EXPENSE_CATEGORIES)}"],
                "egreso_categoria", data
            )
        data["category"] = cat
        subcats = SUBCATS_BY_CATEGORY.get(cat)
        if subcats:
            return (
                [f"¿Subcategoría?\n\n{list_opts(subcats)}"],
                "egreso_subcategoria", data
            )
        # Nómina has no subcats — go straight to amount
        data["subcategory"] = None
        return (["¿Monto en RD$?"], "egreso_monto", data)

    elif state == "egreso_subcategoria":
        cat = data["category"]
        subcats = SUBCATS_BY_CATEGORY.get(cat, {})
        subcat = subcats.get(message.strip())
        if not subcat:
            return (
                [f"❌ Subcategoría no válida. Elige:\n\n{list_opts(subcats)}"],
                "egreso_subcategoria", data
            )
        data["subcategory"] = subcat
        return (["¿Monto en RD$?"], "egreso_monto", data)

    elif state == "egreso_monto":
        amount = parse_amount(message)
        if not amount or amount <= 0:
            return (["❌ Monto no válido. Ejemplo: 80000 o 1.2M"], "egreso_monto", data)
        data["amount"] = amount
        return (
            ["¿Fecha del gasto?\n(hoy / ayer / DD-MM-YYYY)\nPuedes ingresar fechas futuras para gastos comprometidos."],
            "egreso_fecha", data
        )

    elif state == "egreso_fecha":
        d = parse_date(message)
        if not d:
            return (
                ["❌ Fecha no válida. Usa: hoy, ayer o DD-MM-YYYY"],
                "egreso_fecha", data
            )
        data["transaction_date"] = d.isoformat()
        data["is_future"] = d > date.today()
        return (["¿Descripción del gasto?"], "egreso_descripcion", data)

    elif state == "egreso_descripcion":
        desc = message.strip()
        if len(desc) < 2:
            return (["❌ Ingresa una descripción válida."], "egreso_descripcion", data)
        data["description"] = desc
        return _save(data)

    return ([HELP_TEXT], "idle", {})


def _save(data: dict) -> tuple:
    tx_id = db.insert_transaction({
        "company": data["company"],
        "type": "egreso",
        "category": data["category"],
        "subcategory": data.get("subcategory"),
        "amount": data["amount"],
        "transaction_date": data["transaction_date"],
        "description": data["description"],
        "is_future": data.get("is_future", False),
    })

    future_tag = " _(egreso futuro comprometido)_" if data.get("is_future") else ""
    subcat_line = f"\n📌 Subcategoría: {data['subcategory']}" if data.get("subcategory") else ""

    msg = (
        f"✅ *Egreso registrado* (#{tx_id}){future_tag}\n\n"
        f"🏢 Empresa: {data['company']}\n"
        f"🗂 Categoría: {data['category']}{subcat_line}\n"
        f"💵 Monto: {fmt_money(data['amount'])}\n"
        f"📅 Fecha: {fmt_date(data['transaction_date'])}\n"
        f"📝 Descripción: {data['description']}\n\n"
        "Escribe otro comando cuando quieras."
    )
    return ([msg], "idle", {})
