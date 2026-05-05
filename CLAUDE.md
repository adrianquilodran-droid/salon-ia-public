# CLAUDE.md — SalónOS

Instrucciones globales para Claude Code en este repositorio.

## Qué es este proyecto

**SalónOS** es un asistente virtual de WhatsApp para peluquerías y salones de belleza en Chile. El piloto es "Estilo y Color" (Concepción), y el sistema debe ser **multi-tenant desde el día uno**: cualquier otro salón debe poder adoptarlo sin tocar código, solo cambiando env vars y la hoja `CONFIGURACIÓN`.

El asistente se llama **Camila** (configurable — `ASISTENTE_NOMBRE`) y atiende a tres roles:

- **Dueña** — acceso total: agenda, caja, reportes, publicaciones RRSS.
- **Estilistas** (4 en el piloto: 3 peluqueras + 1 masajista/manicure) — gestionan su propia agenda, marcan servicios completados, reciben avisos.
- **Clientas** — reservan, confirman, reciben recordatorios, envían comprobantes de pago.

Los **3 pilares MVP** son agenda conversacional, control de caja y difusión en Instagram. Detalles completos en `TRANSFERENCIA_ARQUITECTURA.md` (referencia técnica del proyecto hermano de voleibol) y en la memoria persistente del proyecto.

## Stack técnico

| Componente | Tecnología |
|---|---|
| Orquestación | n8n 1.91+ self-hosted |
| Base de datos | PostgreSQL 16 |
| Datos del negocio | Google Sheets (Service Account JWT firmado en Code node) |
| WhatsApp | **WABA Cloud API** (graph.facebook.com) |
| Instagram | Business Login API (graph.instagram.com) |
| LLM (chat / agentes) | DeepSeek `deepseek-v4-pro` / `deepseek-v4-flash` con tool calling (endpoint OpenAI-compatible) |
| LLM (Vision / OCR) | OpenAI GPT-4o (caption IG, futuro OCR comprobantes) |
| Imagen | Ideogram v3 (promociones) + foto real de la estilista (antes/después) |
| Hosting | Easypanel sobre VPS Contabo (proyecto separado del voleibol) |

## Regla DURA #1 — Cero hardcode

**Todo valor específico del salón vive en env vars o en la hoja `CONFIGURACIÓN`.** Nada de strings con el nombre del salón, teléfonos, horarios, precios, nombres de estilistas, textos del bot, bancos, RUT, URLs, handles de IG, cuentas bancarias, días de operación, slots de tiempo, ventanas de reserva, copys de mensajes, etc. dentro del código JS de n8n o scripts Python.

Si aparece un literal "Estilo y Color", "Camila", "9 a 18", "30", "2 días", "4 semanas", **es un bug**. Va a env var o a `CONFIGURACIÓN`.

Parámetros configurables ya comprometidos (lista viva — todos en hoja `CONFIGURACIÓN` salvo credenciales que van en env):

- `SALON_NOMBRE`, `ASISTENTE_NOMBRE`, `SALON_DIRECCION`, `SALON_TELEFONO`
- `HORARIO_APERTURA`, `HORARIO_CIERRE`, `DIAS_OPERACION` (lista: `lu,ma,mi,ju,vi,sa`)
- `SLOT_MINUTOS` (default 30)
- `RESERVA_ANTICIPACION_MIN_DIAS` (default 2)
- `RESERVA_VENTANA_MAX_DIAS` (default 28)
- `RECORDATORIOS_ACTIVOS` (kill-switch)
- `RECORDATORIO_CITA_HORAS_PREVIAS` (lista: `24,2`)
- `DIRECTORIO_WHATSAPP`, `SOPORTE_TECNICO_WHATSAPP`, `DRY_RUN`, `DASHBOARD_KEY`

**Datos bancarios = por estilista, no por salón.** Cada estilista cobra en su propia cuenta (hoja `ESTILISTAS`, columnas `banco`, `tipo_cuenta`, `numero_cuenta`, `rut_titular`, `nombre_titular`). No existe cuenta "del salón"; la dueña Carla cobra como estilista. El bot **debe forzar elegir estilista antes de mostrar datos de pago** — nunca hay fallback a cuenta genérica.

## Regla DURA #2 — Proyecto independiente

Este proyecto **no comparte código** con `C:\club-voleibol-ia\`. Solo comparten VPS físico. El voleibol se usa como **referencia de patrones** (state machines, JWT, tool calling, error handler), nunca copy-paste literal.

Si necesitás algo puntual del voleibol (un Code node específico, un workflow JSON), **pedílo al usuario** — no navegues esa carpeta. Toda duda de integración se responde primero leyendo `TRANSFERENCIA_ARQUITECTURA.md`.

## Regla DURA #3 — Fase por fase

Trabajar por checkpoints. No adelantar WF03 si estamos en WF01. Commits pequeños, mensajes en español, una fase cerrada antes de abrir la siguiente. Preguntar al usuario antes de asumir.

## Gotchas heredados (leer antes de tocar n8n)

Los 15 gotchas críticos del voleibol (§7 de `TRANSFERENCIA_ARQUITECTURA.md`) aplican tal cual. Algunos de memoria rápida:

- Gotcha #5: expressions `{{$env.X}}` en URL de HTTP Request requieren prefijo `=`.
- Gotcha #6: Switch sin `fallbackOutput='extra'` silencia outputs → webhook 500.
- Gotcha #2: `GOOGLE_PRIVATE_KEY` se mantiene con `\n` literales, no newlines reales.
- Gotcha #10: fechas calculadas server-side, nunca confiar en el LLM.
- Gotcha #14: **usar WABA Cloud API desde día 1**, no Evolution.

Al escribir código que toque alguno de estos, mencionalo explícitamente en el comentario o el commit.

## Convenciones

- **Idioma:** español en código, commits, docs, comentarios y textos del bot. Textos de Camila en español chileno natural, sin modismos exagerados.
- **Nombres de hojas:** MAYÚSCULAS, sin tildes (`CONFIGURACION`, `CLIENTAS`, `AGENDA`).
- **Nombres de tools (LLM):** snake_case en español (`consultar_disponibilidad`, `reservar_cita`, `cancelar_cita`).
- **Commits:** imperativo, descriptivo, en español. Ej: `feat(wf01): agrega webhook entrypoint y router por rol`.

## Dónde vive el contexto

- `TRANSFERENCIA_ARQUITECTURA.md` — referencia técnica heredada.
- `credenciales.md.example` — inventario de secretos a conseguir (el `.md` sin `.example` NO se commitea).
- `sheets_template.md` — schema de todas las hojas del Spreadsheet.
- `SOLICITUD_DOCUMENTOS_META.md` — qué pedirle a la dueña para Business Verification.
- `scripts/` — helpers de onboarding, smoke test, bootstrap Easypanel.
- `workflows/` — exports sanitizados de workflows n8n.
- Memoria persistente de Claude: `C:\Users\adria\.claude\projects\c--salon-ia\memory\`.
