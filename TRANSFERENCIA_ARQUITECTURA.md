# Transferencia de arquitectura — Sistema "Sofía" para Club Voleibol Concepción

> Documento de transferencia para una nueva instancia de Claude Opus que va a construir un sistema similar en otro dominio (ej: salón de eventos). Pegar este documento como contexto inicial en la nueva conversación.

**Fecha:** 2026-04-20  
**Proyecto original:** `C:\club-voleibol-ia\` (club deportivo — WhatsApp AI assistant)  
**Proyecto destino:** carpeta independiente (ej: `C:\salon-ia\`)

---

## 1. Qué hace el sistema

"Sofía" es un asistente virtual de WhatsApp para un club de voleibol. Roles que atiende simultáneamente:
- **Director**: acceso total — crea partidos, convoca jugadores, ve finanzas, registra gastos/ingresos, genera afiches con IA y los publica en Instagram, gestiona inscripciones, marca becas/licencias, paga al staff.
- **Entrenador**: marca asistencia de sus jugadores, consulta sus pagos, crea partidos de su categoría.
- **Jugador**: consulta horarios, confirma convocatorias, envía comprobantes de pago (verificados con GPT-4o Vision), marca asistencia por ubicación.
- **No registrado**: recibe mensaje de bienvenida + proceso de inscripción.

---

## 2. Stack técnico

| Componente | Tecnología | Propósito |
|---|---|---|
| Orquestación | **n8n 1.91.3** (self-hosted) | Workflows + agentes |
| Base de datos | **PostgreSQL 16** | n8n internal |
| Datos del negocio | **Google Sheets** | Source of truth (jugadores, pagos, partidos, etc.) vía Service Account JWT |
| WhatsApp | **WABA Cloud API** (graph.facebook.com) | Mensajería entrante/saliente |
| Instagram | **Business Login API** (graph.instagram.com) | Publicar afiches |
| IA — LLM | **OpenAI GPT-4o / 4o-mini** | Agentes conversacionales + extracción de datos + verificación visual |
| IA — imagen | **Ideogram v3** + **OpenAI gpt-image-1** | Generación de afiches (Ideogram mejor para texto) |
| Hosting | **Easypanel** sobre VPS (Contabo) | Docker management |
| Files | **OneDrive** / Drive | Comprobantes de gastos |

**Credenciales centralizadas en env vars del servicio n8n (Easypanel).** Cero hardcodes de tokens/IDs en el código.

---

## 3. Arquitectura de workflows (n8n)

### Workflow principal: WF01 "Bot Comunicación WhatsApp"
Entrypoint único. Recibe todos los webhooks de WhatsApp (WABA), clasifica al remitente (director / entrenador / jugador / no registrado), y **delega a WF02** según el rol.

### WF02 "Convocatorias a Partidos" (el cerebro)
Contiene 4 Code nodes gigantes, uno por rol:
- **Agente Director** (~1500 líneas JS)
- **Agente Jugador** (~500 líneas JS)
- **Agente Staff** (entrenadores, ~400 líneas JS)
- **Router** que dispatcha según `tipo`

Cada agente sigue este patrón:
1. Carga contexto (datos del usuario, configuración del club, categorías, historial).
2. **State machine basada en `/tmp/state/*.json`** para flujos multi-turn (ej: afiche draft, gasto draft, Instagram draft, inscripción draft).
3. Llama a **OpenAI Chat Completions con tool calling**. Tools mapean a acciones del negocio (`crear_partido`, `generar_afiche`, `consultar_saldo`, etc.).
4. Procesa tool calls → devuelve acción estructurada al switch downstream.
5. Switch "Acción Director/Jugador/Staff" (nodos nativos n8n) rutea a los handlers específicos (nodos HTTP que mandan WA, nodos Code que escriben sheets, etc.).

### Workflows satélite
- **WF03** Asistencia a entrenamientos (webhook con ubicación GPS).
- **WF04** Recordatorios de pago (schedule daily, usa templates WABA aprobados).
- **WF05** Verificación de pagos con IA (director aprueba/rechaza comprobantes subidos).
- **WF06** Flujo de caja (saldo, ingresos, gastos).
- **WF09** Notificador de pagos aprobados/rechazados (templates WABA).
- **WF10** Error Handler (schedule cada 15 min, detecta ejecuciones con status `error`, loggea a hoja ERRORES_LOG, alerta a soporte técnico por WA).
- **WF12** Renovación token Meta (schedule diario, alerta si WABA token < 10 días).
- **WF14** Dashboard Director (HTML generado server-side, accesible por URL con DASHBOARD_KEY).
- **WF15** Métricas Diarias (schedule 23:50, escribe a METRICAS_USO con stats: ejecuciones, mensajes WA, afiches, tokens OpenAI, llamadas Ideogram, costos).

---

## 4. Google Sheets como source of truth

**NO se usan credenciales de n8n para Google Sheets**. Todo via **Service Account JWT firmado en el propio Code node**. Patrón:

```js
const _crypto = require('crypto');
function toB64U(b){var s=(typeof b==='string'?Buffer.from(b):b).toString('base64');return s.split('+').join('-').split('/').join('_').split('=').join('');}
async function getSheetsToken() {
  const now = Math.floor(Date.now()/1000);
  const h = toB64U(JSON.stringify({alg:'RS256',typ:'JWT'}));
  const c = toB64U(JSON.stringify({iss:$env.GOOGLE_SERVICE_ACCOUNT_EMAIL,scope:'https://www.googleapis.com/auth/spreadsheets',aud:'https://oauth2.googleapis.com/token',iat:now,exp:now+3600}));
  const PK = ($env.GOOGLE_PRIVATE_KEY || '').replace(/\\n/g, '\n');
  const s = _crypto.createSign('RSA-SHA256'); s.update(h+'.'+c);
  const jwt = h+'.'+c+'.'+toB64U(s.sign(PK));
  const r = await this.helpers.httpRequest({method:'POST',url:'https://oauth2.googleapis.com/token',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer&assertion='+jwt});
  return (typeof r === 'string' ? JSON.parse(r) : r).access_token;
}
```

Luego `https://sheets.googleapis.com/v4/spreadsheets/{SHID}/values/{SHEET}` para leer/escribir.

**Hojas típicas** (esquema adaptable al dominio):
- **JUGADORES** / CLIENTES / etc. (roster)
- **STAFF** (directores, entrenadores)
- **MENSUALIDADES** / RESERVAS (pagos recurrentes)
- **GASTOS** / **INGRESOS** (finanzas)
- **PARTIDOS** / **EVENTOS** (actividades)
- **CATEGORIAS** (parámetros del negocio — evitar hardcodes)
- **CONFIGURACIÓN** (pares clave/valor — nombre, banco, cuenta, horarios, etc.)
- **ASISTENCIA** (logs)
- **INSCRIPCIONES** (solicitudes nuevas)
- **METRICAS_USO** (tracking del sistema)
- **ERRORES_LOG** (logs de errores)

**CONFIGURACIÓN** tiene formato `Parámetro | Valor` para que los agentes lean parámetros del club (nombre, datos bancarios, horarios por categoría, etc.) sin hardcodearlos.

---

## 5. Patrones clave adoptados

### Multi-tenancy / parametrización
Todo dato específico del cliente vive en **env vars** (Easypanel) o **hoja CONFIGURACIÓN**. Ejemplos:
- `CLUB_NOMBRE`, `ASISTENTE_NOMBRE` (nombre del bot, default Sofía), `CLUB_DEPORTE`
- `WABA_PHONE_NUMBER_ID`, `WABA_ACCESS_TOKEN`, `WABA_APP_ID`, `WABA_APP_SECRET`
- `IG_ACCESS_TOKEN`, `IG_USER_ID`, `INSTAGRAM_HANDLE`
- `GOOGLE_SPREADSHEET_ID`, `GOOGLE_SERVICE_ACCOUNT_EMAIL`, `GOOGLE_PRIVATE_KEY`
- `OPENAI_API_KEY`, `IDEOGRAM_API_KEY`
- `CLUB_BANCO`, `CLUB_CUENTA`, `CLUB_RUT`, `CLUB_TIPO_CUENTA`
- `DIRECTORIO_WHATSAPP` (teléfono contacto general)
- `SOPORTE_TECNICO_WHATSAPP` (alertas de errores a implementador, NO al cliente)
- `DRY_RUN` (simular envíos masivos sin enviar real)

**Categorías/parámetros del negocio** van en hoja CATEGORIAS, no en código. Agregar o renombrar una categoría = editar una fila.

### State machines con filesystem
n8n no persiste estado entre ejecuciones por defecto. Se usa `/tmp/state/*.json` para estados multi-turn:
- `gasto_drafts.json` — drafts de gastos siendo registrados
- `hist_{rol}.json` — historial de conversación por usuario
Con auto-expire 30 min. Reset global desde cualquier estado con palabras clave (`reiniciar`, `cancelar`, etc.).

### Tool calling de OpenAI
Cada agente define ~20-40 tools (funciones) que corresponden a acciones del negocio. El LLM elige qué tool llamar según la conversación. Las tools **capturan los parámetros** pero no ejecutan lógica pesada en el Code node del agente — devuelven una **acción estructurada** (`{accion: 'crear_partido', datos: {...}}`) que un nodo Switch downstream rutea a handlers específicos.

Ventaja: las tools son declarativas, los handlers son nodos n8n separados (fácil debugging).

### Generación de imagen con verify+retry
1. Prompt estructurado (no instrucciones, sino descripciones narrativas).
2. Ideogram v3 genera.
3. GPT-4o Vision evalúa el output contra criterios específicos (# pelotas, anatomía, categoría presente, texto correcto, # personas).
4. Si falla criterio crítico → retry UNA vez con prompt reforzado.
5. Overlay de logo real via Edit Image node de n8n (logo es PNG circular con fondo transparente, embebido como base64 en el Code node).

### Prompts con bloques estructurados
Cada SYSTEM prompt del agente incluye:
- Identidad (nombre, rol)
- Datos del club (inyectados desde CONFIGURACIÓN)
- Datos del usuario (nombre, rol, categoría)
- Fecha/hora actual + día de la semana (pre-calculado server-side para evitar alucinaciones)
- Lista de tools disponibles
- Reglas explícitas (qué hacer / qué NO hacer)
- Reglas anti-alucinación (usar tools en vez de calcular mentalmente fechas/sumas)

---

## 6. Integraciones externas — guías de uso

### WhatsApp (WABA Cloud API)
- **Setup**: crear app Meta tipo "Business" → agregar producto WhatsApp → verificar número → obtener Phone Number ID + WABA ID + System User Token permanente.
- **Webhook**: configurar URL a `https://<n8n-domain>/webhook/whatsapp` + verify token.
- **Envío de texto**: POST a `graph.facebook.com/v21.0/{PHONE_ID}/messages` con `{messaging_product:'whatsapp', to:'56...', type:'text', text:{body:'...'}}`.
- **Envío de imagen**: requiere subir antes a Media API (`POST /{PHONE_ID}/media` multipart) → obtener `media_id` → enviar con `type:'image', image:{id: media_id, caption:'...'}`.
- **Templates** para mensajes proactivos fuera de ventana 24h (recordatorios, notificaciones). Requieren aprobación Meta (24-48h).
- **Business Verification** sube los límites de conversations/día (250 → 1000 → 10K → ilimitado por tiers).

### Instagram (Business Login for Instagram)
- **NO requiere Facebook Page**. Usa `graph.instagram.com/v21.0/` con tokens `IGAA...`.
- **Setup**: dentro de la app Meta, agregar producto Instagram → Business Login → invitar cuenta IG como Evaluadora → aceptar desde la app móvil IG → Generar token.
- **Requiere**: cuenta IG sea "Business" o "Creator" (no Personal).
- **Publicar**: POST a `/{ig_user_id}/media` con `image_url` (público, ej: catbox.moe) + caption → devuelve `creation_id`. Luego poll hasta `status_code=FINISHED`. Luego POST a `/{ig_user_id}/media_publish` con `creation_id`.

### Google Sheets
- Service Account con Sheets API habilitado. Compartir cada Spreadsheet con el email del SA como Editor.
- No soporta crear spreadsheets propios (no tiene storage). Solo puede leer/escribir los compartidos.
- Rate limit: 60 read requests/min/user. Planificar accesos, cachear cuando se pueda.

### OpenAI
- Chat completions con `tool_calling`. Modelos: `gpt-4o` (caro, preciso), `gpt-4o-mini` (barato, suficiente para extracción de datos).
- Vision con `gpt-4o` para análisis de imágenes (verificación, extracción de estilo, descripción de logo).
- Images `gpt-image-1` (respuesta base64 directo).

### Ideogram v3
- Endpoint: `https://api.ideogram.ai/v1/ideogram-v3/generate`.
- Header: `Api-Key`, no `Authorization`.
- Body: `{prompt, aspect_ratio:'1x1', rendering_speed:'QUALITY', style_type:'GENERAL', magic_prompt:'ON', num_images:1}`.
- Respuesta: URL ephemeral (válida ~1h) — descargar y persistir local.
- Costo: ~$0.10/imagen modo QUALITY. Mejor que DALL-E para texto legible.

---

## 7. Gotchas críticos aprendidos (obligatorio leer)

| # | Gotcha | Fix |
|---|---|---|
| 1 | En Easypanel, PATCH env vars NO recarga el contenedor n8n | stop+start via trpc `services.app.stopService/startService` |
| 2 | `GOOGLE_PRIVATE_KEY` se trunca si se pega con newlines reales en env | Mantener `\n` literales (2 chars) en el env value |
| 3 | Backticks dentro de template literals JS rompen el código | Usar apóstrofos o asteriscos en texto que va en template literal |
| 4 | n8n Code node solo permite módulos builtin autorizados | `NODE_FUNCTION_ALLOW_BUILTIN=crypto,fs,path` |
| 5 | Expressions `{{$env.X}}` en HTTP Request URL requieren prefijo `=` | `url: '=https://...{{$env.X}}'` |
| 6 | Switch nodes sin `fallbackOutput='extra'` silencian outputs huérfanos → webhook 500 | Siempre habilitar fallback |
| 7 | WhatsApp Cloud API rechaza mensajes sin window 24h → usar templates aprobados | Registrar templates en WABA Manager |
| 8 | Instagram `media_publish` puede fallar con "Media ID not available" si el container aún está procesando | Polling `/{creation_id}?fields=status_code` hasta `FINISHED` antes de publish |
| 9 | DALL-E/Ideogram son malos con texto + muchas personas | Pool de escenas con max 2 personas, verify con Vision, retry si falla |
| 10 | Auto-confiar en el LLM para calcular días de la semana → alucinaciones | Tool `verificar_fecha` que computa en server-side con `Date.getDay()` |
| 11 | Drafts multi-turn quedan atascados si se corta el flujo | Handler global de reset en el primer bloque del agente |
| 12 | Conversation history viejo confunde al LLM en nuevos flows | Borrar `_dirHist[numero]` en puntos terminales (aprobado, cancelado) |
| 13 | Google Sheets rate limit 60/min se excede con flujos concurrentes | Cachear lecturas, hacer batchGet cuando sea posible |
| 14 | Evolution API (que migré desde) no es compatible con WhatsApp Business verification | Migrar TODO a WABA Cloud API desde el inicio |
| 15 | Service Account no puede crear Spreadsheets nuevos (sin quota) | Usuario crea template en su Drive, comparte con SA como Editor |

---

## 8. Setup para cliente nuevo (checklist resumida)

### Prerrequisitos
- VPS con Docker + Easypanel
- Cuenta Meta Business (para WABA)
- Cuenta Instagram Business (opcional)
- Service Account Google con Sheets + Drive APIs habilitadas
- API key OpenAI + Ideogram
- Spreadsheet template duplicado en Drive del cliente + compartido con SA

### Pasos (~4-6h)
1. Crear proyecto Easypanel → servicios PostgreSQL + n8n + (opcional Evolution API legacy).
2. Setear env vars en n8n service (ver inventario en `credenciales.md`).
3. Importar workflows (archivos JSON exportados).
4. Re-vincular credenciales Google Sheets (n8n cambia IDs al importar — gotcha #16).
5. Re-configurar errorWorkflow IDs en settings de cada WF.
6. Agregar primer director a hoja STAFF.
7. Enviar "hola" al número → verificar que responde.
8. Poner `DRY_RUN=false` cuando esté validado.

### Scripts helper en `scripts/`
- `onboarding_check.py` — valida todo el setup (env, sheets, webhook, API keys).
- `smoke_test.py` — simula 3 mensajes de prueba por WABA.
- `export_workflows.py` — exporta workflows sanitizados.
- `easypanel_bootstrap.py` — crea proyecto Easypanel + postgres + n8n desde `club_config.json`.

---

## 9. Estructura de archivos del proyecto actual

```
C:\club-voleibol-ia\
├── .git\
├── CLAUDE.md                               (instrucciones globales)
├── GUIA_INSTALACION.md                     (guía para implementadores)
├── credenciales.md                         (inventario credenciales del piloto)
├── SOLICITUD_DOCUMENTOS_META.md / .pdf     (qué pedirle al cliente para Meta Verification)
├── TRANSFERENCIA_ARQUITECTURA.md           (este documento)
├── Documentos club\                        (PDFs legales del cliente — NO commitear)
├── backups\                                (workflows JSON respaldados)
├── workflows_exported_YYYYMMDD\            (exports sanitizados para multi-tenant)
├── scripts\
│   ├── onboarding_check.py
│   ├── smoke_test.py
│   ├── export_workflows.py
│   ├── easypanel_bootstrap.py
│   └── club_config.example.json
├── logo_club_hd.png                        (logo HD original)
├── logo_club_hd_circle_200.png             (logo procesado para overlay)
└── .claude\                                (memoria persistente de Claude Code)
    └── projects\c--club-voleibol-ia\memory\
        ├── MEMORY.md                       (índice de memoria)
        ├── project_estado_*.md             (estados históricos)
        ├── project_arquitectura.md
        ├── project_multiclub_readiness.md
        ├── project_rrss_*.md
        ├── feedback_n8n_gotchas.md         (28 gotchas conocidos)
        ├── feedback_deployment_checklist.md
        ├── user_perfil.md
        └── credenciales.md
```

---

## 10. Adaptaciones para el dominio "Salón"

Si el nuevo negocio es **un salón de eventos** (o similar), estas adaptaciones conceptuales:

| Concepto voleibol | Equivalente salón (ejemplo) |
|---|---|
| Jugadores | Clientes / contactos |
| Partidos | Eventos contratados |
| Convocatorias | Confirmaciones de asistencia a eventos |
| Mensualidades | Reservas / abonos / anticipos |
| Categorías (TC Varones, Sub-14, etc.) | Tipos de evento (matrimonio, cumpleaños, corporativo, etc.) |
| Entrenadores | Personal del salón (coordinadores, catering, sonido) |
| Asistencia | Logs de servicio del día |
| Becas/Licencias | Descuentos/promociones/reservas canceladas |
| Afiche de partido | Publicación de evento disponible / promoción |
| Director | Dueño/gerente del salón |

**Lo que se mantiene tal cual:**
- Patrón de agentes por rol
- State machines con filesystem
- Multi-tenancy via env vars + CONFIGURACIÓN
- Integraciones WhatsApp/Instagram/Sheets
- Verify+retry para imagen
- Error handler a soporte técnico

**Lo que se debe adaptar:**
- Tool names (nuevos verbos del negocio)
- Prompts SYSTEM (describir el negocio)
- Schema Sheets (campos específicos del dominio)
- Workflows que son voleibol-específicos (verificación pago mensualidad, asistencia a entrenamientos) reemplazar por flujos del nuevo dominio.

---

## 11. Primeros pasos recomendados para el nuevo proyecto

1. **Leer completo este documento** + los gotchas de `feedback_n8n_gotchas.md` del proyecto original.
2. **Copiar patrones, NO código literal**: el código actual tiene lógica voleibol-específica que confunde.
3. **Arrancar por el esqueleto multi-tenant**: env vars + CONFIGURACIÓN + un agente mínimo con 2 tools.
4. **Usar los scripts helper** (`onboarding_check.py`, `easypanel_bootstrap.py`) como template, adaptar el schema de validación.
5. **No mezclar código entre proyectos**: carpeta totalmente independiente. Memoria independiente.
6. **Empezar con 1 solo rol** (ej: cliente del salón) antes de agregar dueño/staff.
7. **Usar WABA Cloud API desde el día 1** (no Evolution API — deprecado para este uso).

---

## 12. Contacto / recursos del piloto

- **Instancia n8n piloto**: `https://club-voleibol-n8n.z0puww.easypanel.host` (credenciales en `credenciales.md`).
- **Spreadsheet piloto**: ID `1CiOLcw3Jrdtlcl9wEFz4qnMwSFEVbJrvbYBSSgsqpYA`.
- **Spreadsheet template (vacío canónico)**: `https://docs.google.com/spreadsheets/d/1K0x9zebVwZ4qxoAHe2LCrTS8t4vQj6dZsSIE8hCFsjc/edit`.
- **Implementador**: Adrián Quilodrán — `adrianquilodran@gmail.com` — `+56 9 9092 1299`.

---

**Fin del documento de transferencia.**  
Al iniciar en el nuevo proyecto, la IA debe poder responder: "Entendido, este sistema usa n8n + WABA + Sheets + OpenAI con patrón multi-agente por rol, state machines con /tmp, multi-tenancy via env + CONFIGURACIÓN. Voy a adaptar al dominio salón manteniendo esos patrones y los 15 gotchas críticos."
