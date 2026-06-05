# CashFlow Bot — WhatsApp

Chatbot de WhatsApp para gestión de flujo de caja de **INASCA Agroindustrial** y **Agro Piñas del Caribe (APC)**.

**Stack:** Python · FastAPI · SQLite · Twilio · Railway.app

---

## Requisitos previos

- Cuenta en [Twilio](https://www.twilio.com) (plan gratuito funciona para pruebas)
- Cuenta en [Railway.app](https://railway.app)
- Python 3.9+ (solo para desarrollo local)
- Un número de WhatsApp para recibir los mensajes del bot

---

## Paso 1 — Configurar Twilio WhatsApp

### 1.1 Activar el Sandbox de WhatsApp

1. Entra a [console.twilio.com](https://console.twilio.com)
2. Ve a **Messaging → Try it out → Send a WhatsApp message**
3. Sigue las instrucciones para conectar tu WhatsApp al sandbox:
   - Envía el código que aparece (ej. `join <palabra>`) al número `+1 415 523 8886`
   - Twilio confirmará la conexión

> Para producción (número propio de WhatsApp Business), solicita la aprobación en
> **Messaging → Senders → WhatsApp senders**. El sandbox es suficiente para empezar.

### 1.2 Obtener credenciales

En [console.twilio.com](https://console.twilio.com), en la pantalla principal (Account Info):

| Variable | Dónde encontrarla |
|---|---|
| `TWILIO_ACCOUNT_SID` | Account SID (empieza con `AC`) |
| `TWILIO_AUTH_TOKEN` | Auth Token (clic en el ojo para revelar) |
| `TWILIO_WHATSAPP_FROM` | `whatsapp:+14155238886` (sandbox) |

---

## Paso 2 — Deploy en Railway

### 2.1 Subir el código a GitHub

```bash
cd cashflow-bot
git init
git add .
git commit -m "Initial commit"
# Crea un repo en github.com y luego:
git remote add origin https://github.com/TU_USUARIO/cashflow-bot.git
git push -u origin main
```

### 2.2 Crear el proyecto en Railway

1. Entra a [railway.app](https://railway.app) → **New Project**
2. Elige **Deploy from GitHub repo**
3. Selecciona el repo `cashflow-bot`
4. Railway detectará automáticamente el `railway.toml` y usará `nixpacks`

### 2.3 Agregar las variables de entorno

En Railway, ve a tu proyecto → pestaña **Variables** → **Add Variable** y agrega cada una:

```
TWILIO_ACCOUNT_SID      = ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN       = xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_WHATSAPP_FROM    = whatsapp:+14155238886
AUTHORIZED_PHONE        = +18091234567
APP_URL                 = https://TU-APP.up.railway.app
ALERT_THRESHOLD_INASCA  = 100000
ALERT_THRESHOLD_APC     = 50000
```

> **AUTHORIZED_PHONE**: Tu número de WhatsApp con código de país, sin espacios.
> Ejemplo: `+18091234567` para República Dominicana (809).
>
> **APP_URL**: Lo encuentras en Railway → tu proyecto → pestaña **Settings** → **Domains**.
> Si aún no existe, genera uno con **Generate Domain**.

Después de agregar las variables, Railway redesplegará la app automáticamente.

### 2.4 Verificar que la app está corriendo

Abre en tu navegador:
```
https://TU-APP.up.railway.app/health
```
Debes ver:
```json
{"status": "ok", "app_url": "https://TU-APP.up.railway.app"}
```

---

## Paso 3 — Conectar Twilio con Railway (Webhook)

1. En Twilio, ve a **Messaging → Try it out → Send a WhatsApp message**
2. Baja hasta la sección **Sandbox Settings**
3. En el campo **"When a message comes in"**, pega:
   ```
   https://TU-APP.up.railway.app/webhook
   ```
4. Método: `HTTP POST`
5. Clic en **Save**

A partir de ahora, cada mensaje que envíes al número del sandbox llegará al bot.

---

## Paso 4 — Prueba inicial

Envía `hola` (o cualquier texto) al número del sandbox en WhatsApp. El bot responderá con el menú de comandos:

```
💰 Gestión de Flujo de Caja
INASCA · Agro Piñas del Caribe

Comandos disponibles:
• ingreso — Registrar una venta
• egreso — Registrar un gasto
• transferencia — Transferencia intercompany
• saldo — Ver saldos actuales
• cobros — Cobros próximos 14 días
• reporte — Generar Excel del mes
• proyeccion [N] — Proyección de flujo (default 3 meses)
• cancelar — Cancelar operación actual
```

---

## Desarrollo local (opcional)

```bash
# Clonar e instalar dependencias
git clone https://github.com/TU_USUARIO/cashflow-bot.git
cd cashflow-bot
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt

# Copiar y editar variables de entorno
copy .env.example .env
# Edita .env con tus credenciales

# Iniciar el servidor
python main.py
```

Para recibir mensajes de Twilio en local, necesitas exponer el puerto con **ngrok**:

```bash
ngrok http 8000
```

Copia la URL `https://xxxx.ngrok.io/webhook` y pégala en el webhook de Twilio.

---

## Persistencia de datos en Railway

Railway puede reiniciar el contenedor en cualquier momento (deploys, actualizaciones).
SQLite guarda el archivo `cashflow.db` en el sistema de archivos del contenedor, que
**se pierde en cada redeploy**.

Para producción con datos persistentes, hay dos opciones:

### Opción A — Railway Volume (recomendado)

1. En Railway → tu proyecto → **Add Service → Volume**
2. Mount path: `/app/data`
3. Agrega la variable: `DB_PATH=/app/data/cashflow.db`

### Opción B — Railway + PlanetScale / Turso (alternativa)

Migrar de SQLite a un motor externo. Requiere refactorizar `database.py`.
La Opción A es más simple y suficiente para este caso de uso.

---

## Alertas automáticas

El bot revisa los saldos automáticamente a las **8:00 AM, 2:00 PM y 8:00 PM** (hora de Santo Domingo, AST) y envía una alerta si algún saldo baja del umbral configurado.

Puedes ajustar los umbrales con las variables:
- `ALERT_THRESHOLD_INASCA` (default: RD$ 100,000)
- `ALERT_THRESHOLD_APC` (default: RD$ 50,000)

---

## Comandos de referencia rápida

| Comando | Ejemplo |
|---|---|
| Registrar ingreso | `ingreso` |
| Registrar egreso | `egreso` |
| Transferencia entre empresas | `transferencia` |
| Ver saldos | `saldo` |
| Cobros próximos 14 días | `cobros` |
| Reporte Excel del mes | `reporte` |
| Proyección 3 meses (default) | `proyeccion` |
| Proyección 6 meses | `proyeccion 6` |
| Proyección 12 meses | `proyeccion 12` |
| Cancelar operación | `cancelar` |

---

## Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| Bot no responde | Webhook mal configurado | Verifica la URL en Twilio Sandbox Settings |
| `401 Unauthorized` en Twilio | Auth Token incorrecto | Revisa `TWILIO_AUTH_TOKEN` en Railway Variables |
| Bot responde a cualquier número | `AUTHORIZED_PHONE` vacío | Agrega tu número con código de país |
| Excel no descarga | `APP_URL` incorrecto | Verifica que la URL no tenga barra final |
| Datos perdidos tras redeploy | Sin volumen persistente | Configura Railway Volume (ver sección Persistencia) |

---

## Estructura del proyecto

```
cashflow-bot/
├── main.py                  # FastAPI app, webhook, file serving
├── config.py                # Variables de entorno
├── database.py              # Operaciones SQLite
├── bot/
│   ├── constants.py         # Productos, categorías, textos
│   ├── conversation.py      # Router principal
│   ├── ingreso.py           # Flujo de registro de ventas
│   ├── egreso.py            # Flujo de registro de gastos
│   ├── transferencia.py     # Transferencias intercompany
│   └── queries.py           # Saldo, cobros, reporte, proyección
├── services/
│   ├── twilio_client.py     # Cliente Twilio async
│   └── excel_generator.py  # Generador de reportes Excel
├── utils/
│   └── formatters.py        # Formateo de montos, fechas
├── requirements.txt
├── railway.toml
└── .env.example
```
