# SalónOS — Asistente virtual de WhatsApp para salones de belleza

Sistema multi-tenant para peluquerías y salones de belleza en Chile. Atiende clientas, estilistas y dueña desde un único número WhatsApp, con agenda conversacional, control de caja y publicaciones en Instagram.

**Piloto:** Salón "Estilo y Color" (Concepción).
**Asistente:** Camila (configurable por salón).

---

## Pilares MVP

1. **Agenda conversacional de citas** — reserva, confirmación, recordatorios 24h/2h antes, cancelación, reprogramación automática cuando la estilista modifica su agenda.
2. **Control de costos y pagos** — gastos con foto de boleta validada por IA, ingresos por cita, saldo de caja en vivo, reportes exportables.
3. **Difusión en Instagram** — estilista sube foto del trabajo, IA genera captions, dueña elige, se publica.

## Funcionalidades adicionales

- Historial completo de clientas (servicios realizados, pagos, preferencias, notas).
- Recordatorio automático "vuelve pronto" según tiempo desde la última atención.
- Verificación de comprobantes de transferencia con GPT-4o Vision.
- Reportes diarios/semanales/mensuales de caja.

## Stack

n8n 1.91 · PostgreSQL 16 · Google Sheets (Service Account) · WABA Cloud API · Instagram Business Login · OpenAI GPT-4o / 4o-mini · Ideogram v3 · Easypanel (Contabo VPS)

## Multi-tenant desde el día 1

Ningún dato del salón está hardcodeado. Adoptar SalónOS en otro salón requiere solo:
1. Duplicar el Spreadsheet template y llenarlo.
2. Setear las env vars del servicio n8n en Easypanel.
3. Registrar el número WABA y templates.

Ver `GUIA_INSTALACION.md` (próximamente) para el procedimiento completo.

## Estructura del repo

```
salon-ia/
├── CLAUDE.md                          Instrucciones para Claude Code
├── TRANSFERENCIA_ARQUITECTURA.md      Referencia técnica (heredada del voleibol)
├── credenciales.md.example            Inventario de env vars
├── sheets_template.md                 Schema de Google Sheets
├── SOLICITUD_DOCUMENTOS_META.md       Docs a pedir a la dueña para Meta
├── scripts/                           Helpers de onboarding y bootstrap
├── workflows/                         Exports sanitizados de n8n
└── backups/                           Backups locales (gitignored)
```

## Estado actual

Sesión 1 — esqueleto del proyecto. **Sin workflows aún.** El primer WF01 ("hola mundo" vía WABA) se construye en Sesión 2.

## Licencia

Privado — propiedad de Adrián Quilodrán. Uso autorizado solo para los salones contratantes.
