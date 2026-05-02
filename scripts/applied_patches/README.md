# Applied Patches — Lote 3

Scripts one-shot que parchean WF02 / WF16 en n8n live. **Ya están aplicados en producción** (n8n del VPS `salon-ia`). Se conservan para:
- Auditar qué cambió y cuándo.
- Re-aplicar idempotentemente si se restaura un backup viejo del workflow.
- Servir de plantilla para futuros parches similares.

## Contexto

Ejecutados entre 2026-04-26 y 2026-04-28 (Lote 3 del refactor). Usan `_lote3_helpers.py` para:
- Sesión REST autenticada con n8n del VPS.
- Helpers de Sheets (Service Account JWT, append idempotente).

Credenciales del n8n VPS hardcodeadas en `_lote3_helpers.py` (`N8N_USER`, `N8N_PASS`). **Si cambian, editar el helper antes de re-ejecutar.**

## Scripts

| Script | Qué hizo | Idempotencia |
|---|---|---|
| `_lote3_fix31.py` | Agrega 3 keys a la hoja `CONFIGURACION` (`HISTORIAL_TTL_MINUTOS=30`, `HISTORIAL_MAX_MENSAJES=40`, `HISTORIAL_MENSAJES_AL_LLM=15`). Elimina los hardcodes equivalentes en WF02 — ahora se leen de la hoja con fallback al default. | ✅ idempotente (chequea claves existentes antes de append). |
| `_lote3_fix32.py` | Inyecta helper `_bumpMetrica(tipo)` en WF01 `Extraer mensaje` y WF02 `Guardar historial` — escribe contadores `wa_in`/`wa_out` en `/tmp/state/metricas_<YYYY-MM-DD>.json` para que WF15 los consuma. | ✅ idempotente (chequea por marcador `Lote 3 fix 3.2` antes de inyectar). |
| `_lote3_fix33.py` | Crea WF16 (`Limpieza /tmp/state`) en n8n. Borra archivos `hist_*.json` y `metricas_*.json` con TTL configurado. | ✅ idempotente (no crea duplicado si ya existe). |
| `_lote3_fix34.py` | Migra historial de `/tmp/state/hist_*.json` a `/tmp/state/historial/hist_*.json`. Mantiene fallback de lectura del path legacy para no perder conversaciones en flight durante el deploy. | ✅ idempotente (no crashea si la subcarpeta ya existe). |
| `_lote3_helpers.py` | Librería compartida — sesión n8n REST, Sheets read/append, JWT. **No es parche, es dependencia.** | N/A |

## Cómo re-ejecutar (si fuera necesario)

Desde `C:\salon_ia\scripts\applied_patches\`:

```bash
cd C:\salon_ia
python scripts\applied_patches\_lote3_fix31.py
python scripts\applied_patches\_lote3_fix32.py
python scripts\applied_patches\_lote3_fix33.py
python scripts\applied_patches\_lote3_fix34.py
```

Cada uno reporta lo que cambió. Si todo ya está aplicado, salen como no-op.

**Pre-requisito:** `salon_config.json` debe existir y tener `google.spreadsheet_id` y `google.private_key` válidos. Las credenciales del n8n VPS están en `_lote3_helpers.py`.

## Riesgo

Estos scripts **modifican workflows en n8n productivo del VPS**. No tocan código local. Re-ejecutarlos cuando ya están aplicados es seguro (idempotente), pero implica:
- Una llamada de login al n8n.
- Una llamada de read del sheet.
- Si la versión productiva del WF02 fue editada manualmente desde el último apply, ese cambio puede perderse. **Recomendación:** antes de re-ejecutar, exportar el WF actual desde n8n y commitearlo en `workflows/` para tener baseline.
