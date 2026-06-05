from datetime import date, timedelta

import database as db
from bot.constants import COMPANIES, PRODUCTS_BY_COMPANY, HELP_TEXT
from utils.formatters import parse_amount, fmt_money, fmt_date, list_opts

# ── helpers ─────────────────────────────────────────────────────────────────

def _company(msg: str):
    return COMPANIES.get(msg.strip()) or COMPANIES.get(msg.strip().lower())


def _condition(msg: str):
    m = msg.strip().lower()
    mapping = {"1": "contado", "contado": "contado",
               "2": "credito", "credito": "credito", "crédito": "credito"}
    return mapping.get(m)


# ── state machine ────────────────────────────────────────────────────────────

def handle(state: str, data: dict, message: str) -> tuple:
    """Returns (responses: list[str], new_state: str, new_data: dict)"""

    if state in ("idle_ingreso", "ingreso_empresa"):
        if state == "idle_ingreso":
            return (
                ["📋 *Registrar Ingreso*\n\n¿Para qué empresa?\n1. INASCA Agroindustrial\n2. APC (Agro Piñas del Caribe)"],
                "ingreso_empresa", {}
            )
        company = _company(message)
        if not company:
            return (["❌ Elige 1 (INASCA) o 2 (APC)."], "ingreso_empresa", data)
        products = PRODUCTS_BY_COMPANY[company]
        data["company"] = company
        return (
            [f"¿Qué producto?\n\n{list_opts(products)}"],
            "ingreso_producto", data
        )

    elif state == "ingreso_producto":
        products = PRODUCTS_BY_COMPANY[data["company"]]
        product = products.get(message.strip()) or products.get(message.strip().lower())
        if not product:
            return (
                [f"❌ Opción no válida. Elige:\n\n{list_opts(products)}"],
                "ingreso_producto", data
            )
        data["product"] = product
        return (["¿Nombre del cliente?"], "ingreso_cliente", data)

    elif state == "ingreso_cliente":
        msg = message.strip()
        if len(msg) < 2:
            return (["❌ Ingresa un nombre de cliente válido."], "ingreso_cliente", data)
        data["client"] = msg
        return (["¿Monto de la venta en RD$?"], "ingreso_monto", data)

    elif state == "ingreso_monto":
        amount = parse_amount(message)
        if not amount or amount <= 0:
            return (["❌ Monto no válido. Ejemplo: 50000 o 1.5M"], "ingreso_monto", data)
        data["amount"] = amount
        return (
            ["¿Condición de pago?\n1. Contado\n2. Crédito"],
            "ingreso_condicion", data
        )

    elif state == "ingreso_condicion":
        cond = _condition(message)
        if not cond:
            return (["❌ Elige 1 (Contado) o 2 (Crédito)."], "ingreso_condicion", data)
        data["payment_condition"] = cond
        if cond == "credito":
            return (
                ["¿Días de crédito? (Ej: 30, 45, 60, 90)"],
                "ingreso_dias", data
            )
        return _save(data, None)

    elif state == "ingreso_dias":
        try:
            days = int(message.strip())
            if not (1 <= days <= 365):
                raise ValueError
        except ValueError:
            return (["❌ Ingresa un número de días válido (1-365)."], "ingreso_dias", data)
        return _save(data, days)

    return ([HELP_TEXT], "idle", {})


def _save(data: dict, credit_days) -> tuple:
    today = date.today()
    exp_date = (today + timedelta(days=credit_days)).isoformat() if credit_days else today.isoformat()

    tx_id = db.insert_transaction({
        "company": data["company"],
        "type": "ingreso",
        "product": data["product"],
        "client": data["client"],
        "amount": data["amount"],
        "transaction_date": today.isoformat(),
        "payment_condition": data["payment_condition"],
        "credit_days": credit_days or 0,
        "expected_payment_date": exp_date,
        "is_future": False,
        "is_paid": False,
    })

    cond_line = "Contado ✅"
    if credit_days:
        cond_line = f"Crédito {credit_days} días\n💰 Cobro esperado: {fmt_date(exp_date)}"

    msg = (
        f"✅ *Ingreso registrado* (#{tx_id})\n\n"
        f"🏢 Empresa: {data['company']}\n"
        f"📦 Producto: {data['product']}\n"
        f"👤 Cliente: {data['client']}\n"
        f"💵 Monto: {fmt_money(data['amount'])}\n"
        f"📋 Condición: {cond_line}\n\n"
        "Escribe otro comando cuando quieras."
    )
    return ([msg], "idle", {})
