COMPANIES = {
    "1": "INASCA",
    "inasca": "INASCA",
    "2": "APC",
    "apc": "APC",
}

INASCA_PRODUCTS = {
    "1": "Palma (RFF)",
    "2": "Aceite Crudo de Palma (ACP)",
    "3": "CPKO",
    "4": "Torta de palmiste",
    "5": "Piña MD2",
    "6": "Plátano",
    "7": "Chinola",
    "8": "Yautía",
    "9": "Ganadería",
}

APC_PRODUCTS = {
    "1": "Piña MD2",
}

PRODUCTS_BY_COMPANY = {
    "INASCA": INASCA_PRODUCTS,
    "APC": APC_PRODUCTS,
}

EXPENSE_CATEGORIES = {
    "1": "Nómina",
    "2": "Compras",
    "3": "Otros",
}

COMPRAS_SUBCATS = {
    "1": "Insumos",
    "2": "Materiales",
    "3": "Combustible",
    "4": "Otro",
}

OTROS_SUBCATS = {
    "1": "Impuestos",
    "2": "Préstamos / Cuotas bancarias",
    "3": "Igualas",
    "4": "Consultorías",
    "5": "Misceláneos",
}

SUBCATS_BY_CATEGORY = {
    "Nómina": None,
    "Compras": COMPRAS_SUBCATS,
    "Otros": OTROS_SUBCATS,
}

HELP_TEXT = """💰 *Gestión de Flujo de Caja*
INASCA · Agro Piñas del Caribe

Comandos disponibles:
• *ingreso* — Registrar una venta
• *egreso* — Registrar un gasto
• *transferencia* — Transferencia intercompany
• *saldo* — Ver saldos actuales
• *cobros* — Cobros próximos 14 días
• *reporte* — Generar Excel del mes
• *proyeccion [N]* — Proyección de flujo (default 3 meses)
• *cancelar* — Cancelar operación actual

_Montos en pesos dominicanos (RD$)_"""
