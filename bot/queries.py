"""
Handlers for read-only queries: saldo, cobros, reporte, proyeccion.
All return list[str] (messages to send).
"""
from datetime import date, timedelta
from calendar import monthrange

import database as db
from config import APP_URL, ALERT_THRESHOLD_INASCA, ALERT_THRESHOLD_APC
from utils.formatters import fmt_money, fmt_date, fmt_month

THRESHOLDS = {"INASCA": ALERT_THRESHOLD_INASCA, "APC": ALERT_THRESHOLD_APC}
COMPANY_LABELS = {
    "INASCA": "🏢 INASCA Agroindustrial",
    "APC": "🌿 Agro Piñas del Caribe (APC)",
}


# ── SALDO ────────────────────────────────────────────────────────────────────

def handle_saldo() -> list:
    today = date.today()
    lines = [f"💰 *SALDOS AL {fmt_date(today)}*\n"]

    totals = {"balance": 0.0, "pending_in": 0.0}

    for company in ("INASCA", "APC"):
        b = db.get_balance(company)
        label = COMPANY_LABELS[company]
        sign = "✅" if b["balance"] >= 0 else "🔴"
        lines.append(
            f"{label}\n"
            f"  Ingresos recibidos:  {fmt_money(b['cash_in'])}\n"
            f"  Egresos realizados:  {fmt_money(b['cash_out'])}\n"
            f"  Transferencias neto: {fmt_money(b['transfers_in'] - b['transfers_out'])}\n"
            f"  {'─' * 32}\n"
            f"  Balance efectivo:   {fmt_money(b['balance'])} {sign}\n"
            f"  Por cobrar (crédito): {fmt_money(b['pending_in'])}\n"
            f"  Balance total:      {fmt_money(b['total_balance'])}\n"
        )
        totals["balance"] += b["balance"]
        totals["pending_in"] += b["pending_in"]

    lines.append(
        f"📊 *CONSOLIDADO*\n"
        f"  Balance efectivo: {fmt_money(totals['balance'])}\n"
        f"  Total por cobrar: {fmt_money(totals['pending_in'])}\n"
        f"  Balance total:    {fmt_money(totals['balance'] + totals['pending_in'])}"
    )
    return ["\n".join(lines)]


# ── COBROS ───────────────────────────────────────────────────────────────────

def handle_cobros() -> list:
    today = date.today()
    end = today + timedelta(days=14)
    pending = db.get_pending_collections(start_date=today.isoformat(), end_date=end.isoformat())

    if not pending:
        return [f"📅 *COBROS PRÓXIMOS 14 DÍAS*\n\nNo hay cobros pendientes entre {fmt_date(today)} y {fmt_date(end)}."]

    lines = [f"📅 *COBROS PRÓXIMOS 14 DÍAS*\n({fmt_date(today)} – {fmt_date(end)})\n"]
    total = 0.0
    current_company = None

    for t in pending:
        if t["company"] != current_company:
            current_company = t["company"]
            lines.append(f"\n{COMPANY_LABELS[current_company]}:")
        days_left = (date.fromisoformat(t["expected_payment_date"]) - today).days
        days_tag = "🔴 HOY" if days_left == 0 else f"en {days_left}d"
        lines.append(
            f"  • {fmt_date(t['expected_payment_date'])} ({days_tag})\n"
            f"    {t.get('client', '—')} · {t.get('product', '—')}\n"
            f"    {fmt_money(t['amount'])} ({t['credit_days']} días crédito)"
        )
        total += t["amount"]

    lines.append(f"\n💵 *Total próximos 14 días: {fmt_money(total)}*")
    return ["\n".join(lines)]


# ── REPORTE ──────────────────────────────────────────────────────────────────

def handle_reporte() -> list:
    from services.excel_generator import generate_monthly_report

    token = generate_monthly_report()
    url = f"{APP_URL}/reports/{token}"
    month_label = fmt_month(date.today())

    return [
        f"📊 *Reporte {month_label} generado*\n\n"
        f"Descarga tu Excel aquí:\n{url}\n\n"
        "_El archivo incluye: flujo por empresa, consolidado, detalle de transacciones y cuentas por cobrar._\n"
        "_Disponible por 24 horas._"
    ]


# ── PROYECCIÓN ───────────────────────────────────────────────────────────────

def handle_proyeccion(months: int = 3) -> list:
    months = max(1, min(18, months))
    today = date.today()

    messages = []
    header = f"📈 *PROYECCIÓN DE FLUJO — {months} {'MES' if months == 1 else 'MESES'}*\n"

    for company in ("INASCA", "APC"):
        avgs = db.get_historical_averages(company, months=3)
        balance = db.get_balance(company)["balance"]
        threshold = THRESHOLDS[company]

        company_lines = [f"\n{'═' * 28}\n{COMPANY_LABELS[company]}\n{'═' * 28}\n"]
        company_lines.append(f"Saldo actual: {fmt_money(balance)}\n")

        current_balance = balance
        for i in range(months):
            # Calculate month dates
            month_start = _add_months(today.replace(day=1), i)
            month_end = month_start.replace(
                day=monthrange(month_start.year, month_start.month)[1]
            )

            # Real data: committed income (by expected payment date)
            real_in = sum(
                t["amount"]
                for t in db.get_pending_collections(
                    company=company,
                    start_date=month_start.isoformat(),
                    end_date=month_end.isoformat()
                )
            )
            # Real data: committed expenses
            real_out = sum(
                t["amount"]
                for t in db.get_transactions(
                    company=company,
                    start_date=month_start.isoformat(),
                    end_date=month_end.isoformat(),
                    tx_type="egreso"
                )
            )

            # Fill gaps with historical averages
            income = real_in if real_in > 0 else avgs["avg_income"]
            expense = real_out if real_out > 0 else avgs["avg_expense"]

            net = income - expense
            current_balance += net
            alert = " ⚠️" if current_balance < threshold else " ✅"

            note = " _(histórico)_" if real_in == 0 and real_out == 0 else ""
            company_lines.append(
                f"📅 {fmt_month(month_start)}{note}\n"
                f"  Ingresos:  {fmt_money(income)}\n"
                f"  Egresos:   {fmt_money(expense)}\n"
                f"  Neto:      {fmt_money(net)}\n"
                f"  Saldo:     {fmt_money(current_balance)}{alert}\n"
            )

        messages.append(header + "\n".join(company_lines))
        header = ""  # only first message gets the header

    # Check alerts
    alerts = _check_alerts()
    if alerts:
        messages.append(alerts)

    # For projections > 3 months, also generate Excel
    if months > 3:
        try:
            from services.excel_generator import generate_projection_report
            token = generate_projection_report(months)
            messages.append(
                f"📊 Proyección completa en Excel:\n{APP_URL}/reports/{token}"
            )
        except Exception:
            pass

    return messages


def _add_months(d: date, months: int) -> date:
    month = d.month + months
    year = d.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    return d.replace(year=year, month=month)


def _check_alerts() -> str:
    alerts = []
    for company in ("INASCA", "APC"):
        b = db.get_balance(company)
        threshold = THRESHOLDS[company]
        if b["balance"] < threshold:
            alerts.append(
                f"⚠️ *ALERTA {company}*: Saldo efectivo {fmt_money(b['balance'])} "
                f"por debajo del umbral {fmt_money(threshold)}"
            )
    return "\n".join(alerts) if alerts else ""


def check_and_send_alerts() -> str:
    """Called by the scheduler — returns alert text or empty string."""
    return _check_alerts()
