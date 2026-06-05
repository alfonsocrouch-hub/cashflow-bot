from datetime import date, datetime, timedelta


def fmt_money(amount: float) -> str:
    return f"RD$ {amount:,.2f}"


def fmt_money_short(amount: float) -> str:
    if abs(amount) >= 1_000_000:
        return f"RD$ {amount/1_000_000:.2f}M"
    if abs(amount) >= 1_000:
        return f"RD$ {amount/1_000:.1f}K"
    return f"RD$ {amount:,.0f}"


def fmt_date(d) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return d.strftime("%d/%m/%Y")


def fmt_month(d) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    months = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
              "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    return f"{months[d.month - 1]} {d.year}"


def parse_amount(text: str):
    text = text.strip().upper().replace(" ", "").replace(",", "")
    try:
        if text.endswith("M"):
            return float(text[:-1]) * 1_000_000
        if text.endswith("K"):
            return float(text[:-1]) * 1_000
        return float(text)
    except (ValueError, AttributeError):
        return None


def parse_date(text: str):
    text = text.strip().lower()
    today = date.today()
    if text in ("hoy", "today"):
        return today
    if text in ("ayer", "yesterday"):
        return today - timedelta(days=1)
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def list_opts(options: dict) -> str:
    return "\n".join(f"{k}. {v}" for k, v in options.items())
