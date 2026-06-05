"""
Excel report generator using openpyxl.
Produces a multi-sheet workbook with monthly cash flow, consolidado,
transaction detail, and accounts-receivable sheets.
"""
import uuid
from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import (Alignment, Border, Font, GradientFill,
                              PatternFill, Side)
from openpyxl.utils import get_column_letter

import database as db
from utils.formatters import fmt_date, fmt_month

REPORTS_DIR = Path("reports")

# ── Palette ──────────────────────────────────────────────────────────────────
DARK_BLUE = "1F4E79"
MID_BLUE = "2E75B6"
LIGHT_BLUE = "BDD7EE"
GREEN_FILL = "E2EFDA"
RED_FILL = "FCE4D6"
YELLOW_FILL = "FFF2CC"
WHITE = "FFFFFF"
DARK_GRAY = "404040"


def _hdr_style(cell, bg=DARK_BLUE, color=WHITE, bold=True, size=11):
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(color=color, bold=bold, size=size)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _money_fmt(cell, value, negative_red=False):
    cell.value = value if value else None
    cell.number_format = "#,##0.00"
    if negative_red and value and value < 0:
        cell.font = Font(color="C00000", bold=True)


def _thin_border():
    s = Side(style="thin", color=DARK_GRAY)
    return Border(left=s, right=s, top=s, bottom=s)


# ── Month helpers ─────────────────────────────────────────────────────────────

def _month_range(first_day: date):
    last = first_day.replace(day=monthrange(first_day.year, first_day.month)[1])
    return first_day, last


def _month_weeks(first_day: date) -> list:
    """Return list of (week_start, week_end) tuples within the month."""
    weeks = []
    cur = first_day
    _, last_day_num = monthrange(first_day.year, first_day.month)
    month_end = first_day.replace(day=last_day_num)

    while cur <= month_end:
        # Week ends on Sunday or month end, whichever comes first
        days_to_sun = 6 - cur.weekday()
        week_end = min(cur + timedelta(days=days_to_sun), month_end)
        weeks.append((cur, week_end))
        cur = week_end + timedelta(days=1)
    return weeks


# ── Company flow sheet ────────────────────────────────────────────────────────

def _write_flow_sheet(wb: Workbook, company: str, transactions: list,
                      transfers: list, first_day: date):
    ws = wb.create_sheet(title=f"Flujo {company}")
    weeks = _month_weeks(first_day)
    n_weeks = len(weeks)

    # Title row
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_weeks + 2)
    title = ws.cell(1, 1, f"FLUJO DE CAJA — {company.upper()} — {fmt_month(first_day).upper()}")
    title.font = Font(bold=True, size=14, color=DARK_BLUE)
    title.alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 24

    # Week headers (row 3)
    ws.cell(3, 1, "Concepto").fill = PatternFill("solid", fgColor=DARK_BLUE)
    ws.cell(3, 1).font = Font(color=WHITE, bold=True)
    for i, (ws_d, we_d) in enumerate(weeks):
        c = ws.cell(3, i + 2, f"Sem {i+1}\n{fmt_date(ws_d)[0:5]}–{fmt_date(we_d)[0:5]}")
        _hdr_style(c, MID_BLUE)
        ws.column_dimensions[get_column_letter(i + 2)].width = 17
    c = ws.cell(3, n_weeks + 2, "TOTAL")
    _hdr_style(c, DARK_BLUE)
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions[get_column_letter(n_weeks + 2)].width = 17
    ws.row_dimensions[3].height = 30

    comp_txs = [t for t in transactions if t["company"] == company]
    comp_in = [t for t in comp_txs if t["type"] == "ingreso"]
    comp_out = [t for t in comp_txs if t["type"] == "egreso"]

    row = 4

    # ── INCOME section ────────────────────────────────────────────────────
    sec = ws.cell(row, 1, "INGRESOS")
    sec.font = Font(bold=True, size=11, color=WHITE)
    sec.fill = PatternFill("solid", fgColor="375623")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_weeks + 2)
    row += 1

    products = {}
    for t in comp_in:
        products.setdefault(t.get("product", "Otros"), []).append(t)

    total_income = 0.0
    col_income_totals = [0.0] * n_weeks

    for prod, txs in products.items():
        ws.cell(row, 1, f"  {prod}").alignment = Alignment(indent=1)
        week_amts = []
        for i, (ws_d, we_d) in enumerate(weeks):
            amt = sum(t["amount"] for t in txs
                      if ws_d.isoformat() <= t["transaction_date"] <= we_d.isoformat())
            _money_fmt(ws.cell(row, i + 2), amt)
            week_amts.append(amt)
            col_income_totals[i] += amt
        total = sum(week_amts)
        total_income += total
        _money_fmt(ws.cell(row, n_weeks + 2), total)
        ws.cell(row, n_weeks + 2).font = Font(bold=True)
        row += 1

    # Transfers in
    xfer_in = [t for t in transfers if t["dest_company"] == company]
    if xfer_in:
        ws.cell(row, 1, "  Transferencias recibidas").alignment = Alignment(indent=1)
        week_amts = []
        for i, (ws_d, we_d) in enumerate(weeks):
            amt = sum(t["amount"] for t in xfer_in
                      if ws_d.isoformat() <= t["transfer_date"] <= we_d.isoformat())
            _money_fmt(ws.cell(row, i + 2), amt)
            week_amts.append(amt)
            col_income_totals[i] += amt
        total = sum(week_amts)
        total_income += total
        _money_fmt(ws.cell(row, n_weeks + 2), total)
        row += 1

    # Income total row
    r = ws.cell(row, 1, "Total Ingresos")
    r.font = Font(bold=True, size=11)
    r.fill = PatternFill("solid", fgColor=LIGHT_BLUE)
    for i, amt in enumerate(col_income_totals):
        c = ws.cell(row, i + 2, amt)
        c.number_format = "#,##0.00"
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor=LIGHT_BLUE)
    c = ws.cell(row, n_weeks + 2, total_income)
    c.number_format = "#,##0.00"
    c.font = Font(bold=True, size=11)
    c.fill = PatternFill("solid", fgColor=LIGHT_BLUE)
    row += 2

    # ── EXPENSE section ───────────────────────────────────────────────────
    sec = ws.cell(row, 1, "EGRESOS")
    sec.font = Font(bold=True, size=11, color=WHITE)
    sec.fill = PatternFill("solid", fgColor="843C0C")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_weeks + 2)
    row += 1

    categories = {}
    for t in comp_out:
        cat = t.get("category", "Otros")
        subcat = t.get("subcategory")
        key = f"{cat} — {subcat}" if subcat else cat
        categories.setdefault(key, []).append(t)

    total_expense = 0.0
    col_expense_totals = [0.0] * n_weeks

    for cat_key, txs in categories.items():
        ws.cell(row, 1, f"  {cat_key}").alignment = Alignment(indent=1)
        week_amts = []
        for i, (ws_d, we_d) in enumerate(weeks):
            amt = sum(t["amount"] for t in txs
                      if ws_d.isoformat() <= t["transaction_date"] <= we_d.isoformat())
            _money_fmt(ws.cell(row, i + 2), amt)
            week_amts.append(amt)
            col_expense_totals[i] += amt
        total = sum(week_amts)
        total_expense += total
        _money_fmt(ws.cell(row, n_weeks + 2), total)
        ws.cell(row, n_weeks + 2).font = Font(bold=True)
        row += 1

    # Transfers out
    xfer_out = [t for t in transfers if t["source_company"] == company]
    if xfer_out:
        ws.cell(row, 1, "  Transferencias enviadas").alignment = Alignment(indent=1)
        week_amts = []
        for i, (ws_d, we_d) in enumerate(weeks):
            amt = sum(t["amount"] for t in xfer_out
                      if ws_d.isoformat() <= t["transfer_date"] <= we_d.isoformat())
            _money_fmt(ws.cell(row, i + 2), amt)
            week_amts.append(amt)
            col_expense_totals[i] += amt
        total = sum(week_amts)
        total_expense += total
        _money_fmt(ws.cell(row, n_weeks + 2), total)
        row += 1

    # Expense total row
    r = ws.cell(row, 1, "Total Egresos")
    r.font = Font(bold=True, size=11)
    r.fill = PatternFill("solid", fgColor="FCE4D6")
    for i, amt in enumerate(col_expense_totals):
        c = ws.cell(row, i + 2, amt)
        c.number_format = "#,##0.00"
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="FCE4D6")
    c = ws.cell(row, n_weeks + 2, total_expense)
    c.number_format = "#,##0.00"
    c.font = Font(bold=True, size=11)
    c.fill = PatternFill("solid", fgColor="FCE4D6")
    row += 2

    # ── NET row ───────────────────────────────────────────────────────────
    net = total_income - total_expense
    net_fill = GREEN_FILL if net >= 0 else RED_FILL
    r = ws.cell(row, 1, "FLUJO NETO")
    r.font = Font(bold=True, size=12)
    r.fill = PatternFill("solid", fgColor=net_fill)
    for i in range(n_weeks):
        col_net = col_income_totals[i] - col_expense_totals[i]
        c = ws.cell(row, i + 2, col_net)
        c.number_format = "#,##0.00"
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor=net_fill)
    c = ws.cell(row, n_weeks + 2, net)
    c.number_format = "#,##0.00"
    c.font = Font(bold=True, size=12)
    c.fill = PatternFill("solid", fgColor=net_fill)

    ws.freeze_panes = "B4"


# ── Consolidated sheet ────────────────────────────────────────────────────────

def _write_consolidated_sheet(wb: Workbook, transactions: list, transfers: list,
                               first_day: date):
    ws = wb.create_sheet(title="Consolidado")
    weeks = _month_weeks(first_day)
    n_weeks = len(weeks)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n_weeks + 2)
    t = ws.cell(1, 1, f"CONSOLIDADO AMBAS EMPRESAS — {fmt_month(first_day).upper()}")
    t.font = Font(bold=True, size=14, color=DARK_BLUE)
    t.alignment = Alignment(horizontal="center")

    headers = ["Empresa / Concepto"] + [
        f"Sem {i+1}" for i in range(n_weeks)
    ] + ["TOTAL"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(3, col, h)
        _hdr_style(c, DARK_BLUE if col == 1 or col == n_weeks + 2 else MID_BLUE)
        ws.column_dimensions[get_column_letter(col)].width = 17
    ws.column_dimensions["A"].width = 28

    row = 4
    grand_income = grand_expense = 0.0

    for company in ("INASCA", "APC"):
        # Company header
        ws.cell(row, 1, company).font = Font(bold=True, size=11)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_weeks + 2)
        ws.cell(row, 1).fill = PatternFill("solid", fgColor=MID_BLUE)
        ws.cell(row, 1).font = Font(bold=True, color=WHITE)
        row += 1

        comp_in = [t for t in transactions if t["company"] == company and t["type"] == "ingreso"]
        comp_out = [t for t in transactions if t["company"] == company and t["type"] == "egreso"]

        inc_total = _sum_by_weeks(comp_in, weeks, "transaction_date")
        out_total = _sum_by_weeks(comp_out, weeks, "transaction_date")

        ws.cell(row, 1, "  Ingresos").alignment = Alignment(indent=1)
        for i, amt in enumerate(inc_total):
            _money_fmt(ws.cell(row, i + 2), amt)
        _money_fmt(ws.cell(row, n_weeks + 2), sum(inc_total))
        row += 1

        ws.cell(row, 1, "  Egresos").alignment = Alignment(indent=1)
        for i, amt in enumerate(out_total):
            _money_fmt(ws.cell(row, i + 2), amt)
        _money_fmt(ws.cell(row, n_weeks + 2), sum(out_total))
        row += 1

        net_w = [inc_total[i] - out_total[i] for i in range(n_weeks)]
        net = sum(net_w)
        net_fill = GREEN_FILL if net >= 0 else RED_FILL
        ws.cell(row, 1, "  Flujo neto").alignment = Alignment(indent=1)
        ws.cell(row, 1).font = Font(bold=True)
        for i, amt in enumerate(net_w):
            c = ws.cell(row, i + 2, amt)
            c.number_format = "#,##0.00"
            c.fill = PatternFill("solid", fgColor=net_fill)
        c = ws.cell(row, n_weeks + 2, net)
        c.number_format = "#,##0.00"
        c.fill = PatternFill("solid", fgColor=net_fill)
        c.font = Font(bold=True)
        row += 2

        grand_income += sum(inc_total)
        grand_expense += sum(out_total)

    # Grand total
    ws.cell(row, 1, "TOTAL CONSOLIDADO").font = Font(bold=True, size=12, color=WHITE)
    ws.cell(row, 1).fill = PatternFill("solid", fgColor=DARK_BLUE)
    grand_net = grand_income - grand_expense
    net_fill = GREEN_FILL if grand_net >= 0 else RED_FILL
    ws.cell(row, n_weeks + 2, grand_net).number_format = "#,##0.00"
    ws.cell(row, n_weeks + 2).font = Font(bold=True, size=12)
    ws.cell(row, n_weeks + 2).fill = PatternFill("solid", fgColor=net_fill)

    ws.freeze_panes = "B4"


def _sum_by_weeks(txs: list, weeks: list, date_field: str) -> list:
    return [
        sum(t["amount"] for t in txs
            if ws_d.isoformat() <= t[date_field] <= we_d.isoformat())
        for ws_d, we_d in weeks
    ]


# ── Transaction detail sheet ──────────────────────────────────────────────────

def _write_detail_sheet(wb: Workbook, transactions: list, transfers: list):
    ws = wb.create_sheet(title="Detalle Transacciones")

    headers = ["#", "Fecha", "Empresa", "Tipo", "Categoría", "Subcategoría",
               "Producto", "Cliente", "Descripción", "Monto (RD$)",
               "Condición", "Días Crédito", "Fecha Cobro"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(1, col, h)
        _hdr_style(c)

    col_widths = [5, 12, 10, 9, 14, 18, 20, 22, 28, 16, 10, 12, 12]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    row = 2
    for t in transactions:
        fill_color = GREEN_FILL if t["type"] == "ingreso" else RED_FILL
        vals = [
            t["id"],
            fmt_date(t["transaction_date"]),
            t["company"],
            t["type"].capitalize(),
            t.get("category", ""),
            t.get("subcategory", ""),
            t.get("product", ""),
            t.get("client", ""),
            t.get("description", ""),
            t["amount"],
            t.get("payment_condition", ""),
            t.get("credit_days", ""),
            fmt_date(t["expected_payment_date"]) if t.get("expected_payment_date") else "",
        ]
        for col, v in enumerate(vals, 1):
            c = ws.cell(row, col, v)
            c.fill = PatternFill("solid", fgColor=fill_color)
            if col == 10:
                c.number_format = "#,##0.00"
        row += 1

    # Transfers
    if transfers:
        row += 1
        ws.cell(row, 1, "TRANSFERENCIAS INTERCOMPANY").font = Font(bold=True, size=11, color=WHITE)
        ws.cell(row, 1).fill = PatternFill("solid", fgColor=MID_BLUE)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(headers))
        row += 1

        xfer_headers = ["#", "Fecha", "Origen", "Destino", "Monto (RD$)", "Concepto"]
        for col, h in enumerate(xfer_headers, 1):
            c = ws.cell(row, col, h)
            _hdr_style(c, MID_BLUE)
        row += 1

        for t in transfers:
            vals = [t["id"], fmt_date(t["transfer_date"]),
                    t["source_company"], t["dest_company"],
                    t["amount"], t.get("concept", "")]
            for col, v in enumerate(vals, 1):
                c = ws.cell(row, col, v)
                c.fill = PatternFill("solid", fgColor=YELLOW_FILL)
                if col == 5:
                    c.number_format = "#,##0.00"
            row += 1

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


# ── Accounts receivable sheet ─────────────────────────────────────────────────

def _write_cxc_sheet(wb: Workbook, pending: list):
    ws = wb.create_sheet(title="Cuentas por Cobrar")
    today = date.today()

    headers = ["#", "Empresa", "Producto", "Cliente", "Fecha Venta",
               "Monto (RD$)", "Días Crédito", "Fecha Cobro", "Días Restantes", "Estado"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(1, col, h)
        _hdr_style(c)

    col_widths = [5, 10, 20, 24, 13, 16, 13, 13, 14, 12]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    row = 2
    total = 0.0
    for t in pending:
        exp = date.fromisoformat(t["expected_payment_date"])
        days_left = (exp - today).days
        if days_left < 0:
            estado = "VENCIDO"
            fill = RED_FILL
        elif days_left <= 7:
            estado = "PRÓXIMO"
            fill = YELLOW_FILL
        else:
            estado = "Pendiente"
            fill = GREEN_FILL

        vals = [
            t["id"], t["company"], t.get("product", ""), t.get("client", ""),
            fmt_date(t["transaction_date"]), t["amount"],
            t["credit_days"], fmt_date(t["expected_payment_date"]),
            days_left, estado,
        ]
        for col, v in enumerate(vals, 1):
            c = ws.cell(row, col, v)
            c.fill = PatternFill("solid", fgColor=fill)
            if col == 6:
                c.number_format = "#,##0.00"
        total += t["amount"]
        row += 1

    # Total row
    ws.cell(row, 5, "TOTAL").font = Font(bold=True)
    ws.cell(row, 6, total).number_format = "#,##0.00"
    ws.cell(row, 6).font = Font(bold=True)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"


# ── Public API ────────────────────────────────────────────────────────────────

def generate_monthly_report(month: date = None) -> str:
    if month is None:
        month = date.today().replace(day=1)

    _, last_day_num = monthrange(month.year, month.month)
    start = month.isoformat()
    end = month.replace(day=last_day_num).isoformat()

    transactions = db.get_transactions(start_date=start, end_date=end)
    transfers = db.get_transfers(start_date=start, end_date=end)
    pending = db.get_pending_collections()

    wb = Workbook()
    wb.remove(wb.active)

    for company in ("INASCA", "APC"):
        _write_flow_sheet(wb, company, transactions, transfers, month)

    _write_consolidated_sheet(wb, transactions, transfers, month)
    _write_detail_sheet(wb, transactions, transfers)
    _write_cxc_sheet(wb, pending)

    REPORTS_DIR.mkdir(exist_ok=True)
    token = str(uuid.uuid4())
    wb.save(str(REPORTS_DIR / f"{token}.xlsx"))
    return token


def generate_projection_report(months: int = 3) -> str:
    from bot.queries import _add_months, THRESHOLDS
    from config import ALERT_THRESHOLD_INASCA, ALERT_THRESHOLD_APC

    today = date.today()
    wb = Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet("Proyección")

    headers = ["Mes", "Empresa", "Ingresos", "Egresos", "Neto", "Saldo Final", "Estado"]
    for col, h in enumerate(headers, 1):
        c = ws.cell(1, col, h)
        _hdr_style(c)
        ws.column_dimensions[get_column_letter(col)].width = 18
    ws.column_dimensions["A"].width = 14

    row = 2
    for company in ("INASCA", "APC"):
        avgs = db.get_historical_averages(company, months=3)
        balance = db.get_balance(company)["balance"]
        threshold = THRESHOLDS[company]
        current_balance = balance

        for i in range(months):
            month_start = _add_months(today.replace(day=1), i)
            _, last_day_num = monthrange(month_start.year, month_start.month)
            month_end = month_start.replace(day=last_day_num)

            real_in = sum(
                t["amount"]
                for t in db.get_pending_collections(
                    company=company,
                    start_date=month_start.isoformat(),
                    end_date=month_end.isoformat()
                )
            )
            real_out = sum(
                t["amount"]
                for t in db.get_transactions(
                    company=company,
                    start_date=month_start.isoformat(),
                    end_date=month_end.isoformat(),
                    tx_type="egreso"
                )
            )
            income = real_in if real_in > 0 else avgs["avg_income"]
            expense = real_out if real_out > 0 else avgs["avg_expense"]
            net = income - expense
            current_balance += net
            estado = "ALERTA" if current_balance < threshold else "OK"
            fill = RED_FILL if current_balance < threshold else GREEN_FILL

            vals = [
                fmt_month(month_start), company,
                income, expense, net, current_balance, estado
            ]
            for col, v in enumerate(vals, 1):
                c = ws.cell(row, col, v)
                if col in (3, 4, 5, 6):
                    c.number_format = "#,##0.00"
                if col in (5, 6):
                    c.fill = PatternFill("solid", fgColor=fill)
                    c.font = Font(bold=True)
            row += 1
        row += 1  # blank between companies

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    REPORTS_DIR.mkdir(exist_ok=True)
    token = str(uuid.uuid4())
    wb.save(str(REPORTS_DIR / f"{token}.xlsx"))
    return token
