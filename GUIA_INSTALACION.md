# Guía de instalación — SalónOS

Setup manual para desplegar SalónOS en un salón nuevo. Pensada para Adrián (implementador), no para la dueña. Tiempo estimado: 3–5 horas **una vez que todos los pre-requisitos estén listos** (chip, Meta Business Account, Google Sheets, API keys).

---

## 0. Pre-requisitos (los consigue la dueña del salón)

Ver [`SOLICITUD_DOCUMENTOS_META.md`](SOLICITUD_DOCUMENTOS_META.md). En resumen:

- [ ] Chip WhatsApp limpio (sin WA personal ni WA Business activos).
- [ ] Acceso admin al Meta Business Manager (email del salón).
- [ ] Cuenta Instagram convertida a Business.
- [ ] Datos del salón: nombre, dirección, horario, banco/cuenta/RUT/titular, handle IG.

---

## 1. Google Cloud + Service Account

Tiempo: ~15 min.

1. https://console.cloud.google.com/ → crear proyecto `salon-ia-<slug-salon>` (ej: `salon-ia-estiloycolor`).
2. APIs & Services → Library → habilitar **Google Sheets API** y **Google Drive API**.
3. IAM & Admin → Service Accounts → Create → nombre `salon-ia-sheets` → role `Editor` (o más restringido si preferís).
4. Click en el SA creado → Keys → Add Key → JSON → descargar el archivo.
5. Del JSON descargado, extraé:
   - `client_email` → va a env var `GOOGLE_SERVICE_ACCOUNT_EMAIL`.
   - `private_key` → va a env var `GOOGLE_PRIVATE_KEY` **con los `\n` literales tal cual están en el JSON** (gotcha #2). Si lo pegás en Easypanel, NO reemplazar por newlines reales.

---

## 2. Google Sheets — crear la planilla

Tiempo: ~20 min.

1. Google Drive de la dueña → Nuevo → Google Sheets → nombre: `SalónOS — <nombre del salón>`.
2. Crear las 10 hojas según [`sheets_template.md`](sheets_template.md), **con los nombres exactos** (mayúsculas, sin tildes): `CONFIGURACION`, `CLIENTAS`, `ESTILISTAS`, `SERVICIOS`, `AGENDA`, `GASTOS`, `PAGOS`, `INSCRIPCIONES`, `METRICAS_USO`, `ERRORES_LOG`.
3. Fila 1 de cada hoja = headers exactos de la tabla en `sheets_template.md`.
4. Poblar **CONFIGURACION** con los valores del salón (al menos los parámetros mínimos listados en el template).
5. Poblar **ESTILISTAS** con las estilistas del salón (1 o más — el sistema es agnóstico al número).
6. Poblar **SERVICIOS** con el catálogo por estilista.
7. Compartir la planilla con el email del Service Account como **Editor**.
8. Copiar el ID de la planilla (parte de la URL entre `/d/` y `/edit`) — va a env var `GOOGLE_SPREADSHEET_ID`.

---

## 3. Meta Business + WABA

Tiempo: ~45 min (+ 24-48h espera de aprobación de templates).

1. https://business.facebook.com/ → crear Business Account (si no existe) con email del salón.
2. https://developers.facebook.com/apps/ → Create App → tipo **Business** → asociar al Business Account.
3. Dentro de la app: Add Product → **WhatsApp** → Setup.
4. API Setup → Add phone number → registrar +56 9 9935 1493 (o el chip que corresponda). Meta envía código SMS/call al número.
5. Copiar valores:
   - `Phone number ID` → env var `WABA_PHONE_NUMBER_ID`.
   - `WhatsApp Business Account ID` → env var `WABA_BUSINESS_ACCOUNT_ID`.
6. Settings → Basic → copiar App ID (`WABA_APP_ID`) y App Secret (`WABA_APP_SECRET`).
7. **Generar System User token permanente** (importante — los de 24h no sirven):
   - Business Settings → Users → System Users → Add → nombre `salon-ia-system` → role Admin.
   - Seleccionar el system user → Generate New Token → app de WhatsApp → scopes: `whatsapp_business_messaging`, `whatsapp_business_management` → Generate.
   - Copiar el token → env var `WABA_ACCESS_TOKEN`. **Este token no se regenera, guardarlo seguro.**
8. Inventar un string aleatorio para `WABA_VERIFY_TOKEN` (ej: `salon-ia-verify-abc123xyz`). Se usa una sola vez, al registrar el webhook.

**Registrar los templates** (se puede hacer después del deploy de n8n, pero mejor arrancar temprano por la espera):

- WhatsApp Manager → Message Templates → Create Template.
- Para el MVP: `recordatorio_cita_24h`, `recordatorio_cita_2h`, `reprogramacion_cita`, `vuelve_pronto`, `cita_confirmada`.
- Categorías: `UTILITY` para recordatorios/confirmaciones, `MARKETING` para `vuelve_pronto`.
- Idioma: `es` (español).
- Aprobación Meta: **24–48h**.

---

## 4. Instagram Business Login

Tiempo: ~20 min.

1. En la misma app Meta → Add Product → **Instagram** → Business Login (no Instagram Basic Display).
2. Seguir el flujo para invitar la cuenta IG del salón como Evaluadora.
3. Desde el celular, en la app Instagram de la dueña: Configuración → Apps y sitios web → aceptar la invitación.
4. De vuelta en la app Meta: Generate Token → copiar token largo `IGAA...` → env var `IG_ACCESS_TOKEN`.
5. Copiar el Instagram User ID asociado → env var `IG_USER_ID`.
6. Confirmar que la cuenta sigue en modo **Business** o **Creator** (no Personal).

**Nota:** el token IG dura 60 días. Renovación: `WF12_renovar_tokens` (pendiente de construir) corre diario y alerta a `SOPORTE_TECNICO_WHATSAPP` cuando quedan menos de 10 días.

---

## 5. OpenAI + Ideogram

Tiempo: ~5 min.

1. https://platform.openai.com/api-keys → Create new secret key → copiar → `OPENAI_API_KEY`.
2. Confirmar que el plan tiene crédito y acceso a GPT-4o + GPT-4o-mini + Vision + Images.
3. https://ideogram.ai/manage → API → crear key → copiar → `IDEOGRAM_API_KEY`.

---

## 6. Easypanel — proyecto y servicios

Tiempo: ~20 min. Usamos el mismo VPS Contabo que el voleibol, **pero en proyecto separado**.

1. Login en el panel.
2. Create Project → nombre `salon-ia`.
3. Dentro del proyecto `salon-ia`:

   **a) Servicio PostgreSQL**
   - Add Service → Database → PostgreSQL → versión 16.
   - Name: `postgres`.
   - Database name: `n8n`, user: `n8n`, password: autogenerado (copiar).

   **b) Servicio n8n**
   - Add Service → App → Docker Image → `n8nio/n8n:1.91.3`.
   - Name: `n8n`.
   - Domain: `salon-ia-n8n.<tu-vps>.easypanel.host` (o custom domain si tenés).
   - Exponer puerto interno `5678`.
   - Volumen: `/home/node/.n8n` → persistente.
   - **Env vars** (ver sección 7 abajo).

4. Deploy ambos servicios. Esperar que el healthcheck de n8n pase.
5. Abrir `https://salon-ia-n8n.<tu-vps>.easypanel.host/` → crear usuario owner inicial.

---

## 7. Variables de entorno del servicio n8n

Lista completa. Pegar en Easypanel → servicio n8n → Environment.

```bash
# --- n8n core ---
N8N_HOST=salon-ia-n8n.<tu-vps>.easypanel.host
N8N_PROTOCOL=https
N8N_PORT=5678
WEBHOOK_URL=https://salon-ia-n8n.<tu-vps>.easypanel.host/
N8N_EDITOR_BASE_URL=https://salon-ia-n8n.<tu-vps>.easypanel.host/
GENERIC_TIMEZONE=America/Santiago
TZ=America/Santiago

# --- Code node builtins (gotcha #4) ---
NODE_FUNCTION_ALLOW_BUILTIN=crypto,fs,path

# --- Postgres ---
DB_TYPE=postgresdb
DB_POSTGRESDB_HOST=postgres
DB_POSTGRESDB_PORT=5432
DB_POSTGRESDB_DATABASE=n8n
DB_POSTGRESDB_USER=n8n
DB_POSTGRESDB_PASSWORD=<el-autogenerado>

# --- WhatsApp Business Cloud API ---
WABA_PHONE_NUMBER_ID=
WABA_BUSINESS_ACCOUNT_ID=
WABA_APP_ID=
WABA_APP_SECRET=
WABA_ACCESS_TOKEN=
WABA_VERIFY_TOKEN=

# --- Instagram Business Login ---
IG_ACCESS_TOKEN=
IG_USER_ID=
INSTAGRAM_HANDLE=@estiloycolor

# --- Google Sheets (Service Account) ---
GOOGLE_SERVICE_ACCOUNT_EMAIL=
GOOGLE_PRIVATE_KEY=
# ↑ mantener los \n literales (2 caracteres) tal como vienen en el JSON — gotcha #2
GOOGLE_SPREADSHEET_ID=

# --- OpenAI / Ideogram ---
OPENAI_API_KEY=
IDEOGRAM_API_KEY=

# --- Operativas ---
SOPORTE_TECNICO_WHATSAPP=+56990921299
DRY_RUN=true
DASHBOARD_KEY=<generar-random-32-chars>
```

**Después de pegar todas las env vars, reiniciar el servicio n8n COMPLETO** (Stop → Start desde el panel). Gotcha #1: un simple PATCH de envs NO recarga el contenedor n8n — hay que detener e iniciar.

---

## 8. Validar el setup con `onboarding_check.py`

Tiempo: ~5 min.

```bash
# Desde tu máquina local, con el config lleno
cd c:\salon_ia
pip install cryptography  # si no lo tenés
python scripts/onboarding_check.py --config scripts/salon_config.json
```

Output esperado: 7 bloques de checks todos en ✔. Si algo está en ✖ (fail), resolvelo antes de avanzar.

---

## 9. Importar y probar WF01

Tiempo: ~10 min.

1. Abrir n8n en el navegador → Workflows → Import from File → `workflows/WF01_hola_mundo.json`.
2. Abrir el nodo "Webhook GET /whatsapp (verificación Meta)" → copiar la **Production URL**.
3. En Meta → App → WhatsApp → Configuration → Webhook:
   - Callback URL: pegar la URL del paso 2.
   - Verify Token: pegar el valor de `WABA_VERIFY_TOKEN`.
   - Click **Verify and save** → Meta hace GET al webhook → n8n responde el challenge → Meta confirma.
4. En la misma página, suscribir el webhook al field `messages`.
5. Activar el workflow en n8n (toggle superior derecho).
6. Desde otro teléfono, enviar "hola" al +56 9 9935 1493.
7. Camila debe responder con el texto de bienvenida leído desde la hoja CONFIGURACION.

Si no responde → ver sección Troubleshooting de [`workflows/README.md`](workflows/README.md).

---

## 10. Activar operación real

Cuando WF01 responde correctamente y la dueña está lista:

1. Cambiar `DRY_RUN=false` en las env vars → reiniciar n8n.
2. Importar los workflows WF02 en adelante a medida que se construyan.
3. Agregar a la dueña en hoja `ESTILISTAS` con rol `dueña` (para que los agentes la reconozcan como tal).
4. Poblar `CLIENTAS` con el histórico existente si lo hay (o dejarla vacía y que las clientas se vayan registrando).
5. Comunicar a las clientas el nuevo número/flujo.

---

## Tiempos totales estimados

| Fase | Tiempo |
|---|---|
| 1. Google Cloud + SA | 15 min |
| 2. Google Sheets + llenar CONFIGURACION/ESTILISTAS/SERVICIOS | 20–60 min (depende del detalle) |
| 3. Meta + WABA + templates | 45 min + 24–48h espera |
| 4. Instagram Business Login | 20 min |
| 5. OpenAI + Ideogram | 5 min |
| 6. Easypanel + servicios | 20 min |
| 7. Env vars | 10 min |
| 8. Validación con onboarding_check | 5 min |
| 9. Import + verify webhook + test WF01 | 10 min |
| **Total activo** | **~2.5 h** |
| **Total incluyendo espera de templates** | **~48 h** |
