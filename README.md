# SalónOS — Asistente virtual de WhatsApp para salones de belleza

Sistema multi-tenant para peluquerías y salones de belleza en Chile. Atiende clientas, estilistas y dueña desde un único número WhatsApp, con agenda conversacional, control de caja y publicaciones en Instagram.

**Piloto:** Salón "Estilo y Color" (Concepción) — dueña: Elizabeth.
**Asistente:** Camila (configurable por salón).

---

## Pilares MVP

1. **Agenda conversacional de citas** — reserva, confirmación, recordatorios 24h/2h antes, cancelación, bloqueo de horarios, reprogramación.
2. **Control de costos y pagos** — gastos manuales, ingresos por cita, saldo de caja en vivo, reportes diarios y semanales.
3. **Difusión en Instagram** — *temporalmente pausado* (ver "Estado actual" abajo).

## Funcionalidades adicionales

- Multi-rol con un único webhook: dueña, estilistas, clientas, no-registradas (auto-promoción a clienta tras primera reserva).
- Historial conversacional persistente en `/tmp/state/` con TTL configurable.
- Recordatorio automático "vuelve pronto" según tiempo desde la última atención.
- Métricas diarias automáticas (mensajes WA in/out, citas, caja).
- Tono chileno natural sin voseo (post-filter automático en agentes).
- Single-stylist mode: si solo hay una estilista activa, los handlers la asumen sin preguntar.
- DRY_RUN per-request: tests inyectan `_dry_run: true` en el payload sin tocar env del container (gate seguro contra el bug que causó el bloqueo Meta del 26-abr-2026).

## Stack

n8n 1.91 · PostgreSQL 16 · Google Sheets (Service Account JWT) · WABA Cloud API v21 · Instagram Business Login · DeepSeek v4-pro / v4-flash (chat, OpenAI-compatible) + OpenAI GPT-4o (Vision) · Ideogram v3 · Easypanel (Contabo VPS)

## Multi-tenant desde el día 1

Ningún dato específico del salón está hardcodeado en el código (regla DURA #1 en `CLAUDE.md`). Todo vive en `CONFIGURACION` (Sheet) o env vars. Adoptar SalónOS en otro salón requiere solo:

1. Duplicar el Spreadsheet template y compartirlo con el Service Account.
2. Setear env vars del servicio n8n en Easypanel.
3. Registrar el número WABA y templates aprobados.
4. Ejecutar `scripts/onboarding_check.py` para validar.

Ver `GUIA_INSTALACION.md` para el procedimiento completo.

## Estructura del repo

```
salon-ia/
├── CLAUDE.md                          Instrucciones para Claude Code (reglas DURAS)
├── TRANSFERENCIA_ARQUITECTURA.md      Referencia técnica (gotchas heredados)
├── GUIA_INSTALACION.md                Guía de despliegue paso a paso
├── credenciales.md.example            Inventario de env vars (real .md gitignored)
├── sheets_template.md                 Schema de Google Sheets
├── SOLICITUD_DOCUMENTOS_META.md       Docs a pedir a la dueña para Meta
├── Documentos cliente/                Manuales del cliente (Elizabeth)
├── docs/
│   ├── INVENTARIO_SHEETS.md           Hojas, schemas reales, escrituras y lecturas
│   ├── INVENTARIO_TOOLS.md            Tools OpenAI por rol con su firma
│   ├── INVENTARIO_DRAFTS.md           State machines /tmp/state
│   ├── RUNBOOK_DEPLOY.md              Cómo importar workflows al n8n productivo
│   ├── PENDIENTES_META.md             Estado consolidado del bloqueo Meta
│   ├── ESTADO_FINAL_DIA.md            Snapshot del último gran trabajo
│   └── issues/                        Tickets abiertos
├── scripts/
│   ├── bootstrap_calendarios.py       Crea Google Calendar por estilista
│   ├── bootstrap_sheet.py             Inicializa Spreadsheet con hojas template
│   ├── crear_templates_waba.py        Registra MessageTemplates en Meta
│   ├── migrate_agenda_cols.py         Migración schema AGENDA
│   ├── onboarding_check.py            Valida env vars + Sheets + WABA + Calendars
│   ├── setup_instagram_profile.py     OAuth Business Login (BLOQUEADO por Meta)
│   ├── setup_waba_profile.py          Registra número y nombre del bot
│   ├── salon_config.json              Config real (gitignored)
│   ├── salon_config.example.json      Template
│   └── applied_patches/               Scripts del Lote 3 ya aplicados (auditoría)
├── workflows/                         Exports sanitizados de n8n (8 WFs)
├── tests/
│   ├── unit/                          Smoke tests por rol con stubs
│   ├── integration/                   E2E contra n8n real (Capa 2)
│   ├── conversational/                (vacío - estructura para futuras conversaciones largas)
│   ├── adversarial/                   (vacío - estructura para edge cases)
│   ├── helpers/                       conversation_runner, llm_judge, sheets_inspector...
│   └── fixtures/                      seed CSV: estilistas, clientas, servicios
├── backups/                           Backups locales (gitignored)
└── .github/workflows/                 CI básico (lint workflows JSON)
```

## Workflows operativos (8)

| ID | Nombre | Función |
|---|---|---|
| WF01 | Entrypoint WABA | Webhook GET (verificación Meta) + POST (mensajes), forward a WF02. Ahora con DRY_RUN per-request. |
| WF02 | Router de Roles (Camila) | Carga contexto, clasifica rol, invoca agente OpenAI con tools, ejecuta handler, envía WA. 29 nodos. |
| WF04 | Recordatorios cita | Scheduler cada 30 min. Recordatorio 24h y 2h antes vía templates WABA. Idempotente. |
| WF08 | Publicar Instagram | *Pausado por bloqueo Meta — responde amistoso "no activo en MVP".* Diseño completo en JSON. |
| WF10 | Error Handler | Centralizado. Loguea a `ERRORES_LOG` y notifica a `SOPORTE_TECNICO_WHATSAPP`. |
| WF11 | Vuelve Pronto | Scheduler retención. Configurable vía `VUELVE_PRONTO_ACTIVO`. |
| WF15 | Métricas Diarias | Lee contadores `/tmp/state/metricas_<HOY>.json` y escribe en METRICAS_USO. |
| WF16 | Limpieza /tmp/state | Borra archivos `hist_*` y `metricas_*` con TTL. |

## Estado actual (2026-05-02)

**MVP funcionando** en producción local (Easypanel + n8n VPS). Cliente piloto Elizabeth atendida por Camila desde el chip +56 9 99351493.

- **84 PASS / 0 XFAIL / 20 SKIP** en QA Sprint 1+1.5 (`tests/unit/` + `tests/integration/`).
- Sprint 2 detenido en 1/5 PASS — los 4 fails restantes son bugs de tests (seeds desactualizadas, fechas hardcodeadas), NO bugs del bot.
- **Bloqueo Meta crítico** desde 26-abr-2026: cuenta personal de Adrián restringida por automation abuse (origen: bug DRY_RUN env-only durante QA — 35 envíos WA reales). El gate per-request (this commit) es la mitigación de la causa raíz para que no se repita. Plan de recuperación Meta en `docs/PENDIENTES_META.md`.

## Cómo desplegar workflows al n8n productivo

Ver `docs/RUNBOOK_DEPLOY.md`. Resumen:

1. Login en `https://n8n-salon-ia.80-241-209-32.nip.io` (credenciales en `salon_config.json`).
2. Por cada workflow modificado: Workflows → seleccionar → menú **⋯** → **Import from File** → pegar JSON de `workflows/`.
3. Activar (toggle arriba a la derecha). Verificar con execución manual.
4. Si no responde, revisar logs en Easypanel: `salon-ia` → `n8n` → Logs.

## Licencia

Privado — propiedad de Adrián Quilodrán / OptimIQ AI. Uso autorizado solo para los salones contratantes.
