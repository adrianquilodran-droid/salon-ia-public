# QA — SalónOS

Framework de tests automatizados para los workflows n8n de SalónOS. Sprint 1 cierra la **Capa 1** (smoke + side-effect assertions, sin LLM real).

## Cómo correr local

```bash
# 1. Crear .env.qa a partir del template y llenar valores reales
cp tests/.env.qa.example tests/.env.qa
# Editar valores. La GOOGLE_PRIVATE_KEY no se pone acá: el helper la lee
# del container n8n via SSH la primera vez que la necesita.

# 2. Setear VPS_PASS en el shell (no en archivo)
# PowerShell:
$env:VPS_PASS = "Root4VpsEu2026!"
# Bash:
export VPS_PASS=...

# 3. Instalar deps y correr smoke
pip install -r tests/requirements-test.txt
cd tests
pytest -m smoke
```

`pytest --collect-only` lista los 97 tests; `-m smoke` selecciona los 17 implementados.

## Decisión arquitectural — bypass `qa_force` en agentes

Los 4 agentes (DUEÑA, ESTILISTA, CLIENTA, NO_REGISTRADA) son Code nodes en n8n que llaman OpenAI. Mockear OpenAI desde tests pytest implicaría refactor invasivo. En lugar de eso, cada agente tiene **2 líneas inyectadas al inicio**:

```js
// === QA bypass: si viene qa_force y QA_MODE=true, saltar OpenAI ===
if (process.env.QA_MODE === 'true' && j.qa_force) {
  return [{ json: { ...j, accion: j.qa_force.accion, args: j.qa_force.args || {} } }];
}
```

- **En producción** (`QA_MODE` ausente o `false`): el if falla y el agente corre normal.
- **En QA** (`QA_MODE=true` en env del container n8n): si el payload trae `qa_force={accion, args}`, salta directo al `Switch acción`. Costo $0, latencia mínima.

El test runner usa `tests/helpers/waba_simulator.py` para POSTear al webhook con `qa_force` en el body.

## Decisión arquitectural — postear directo a WF02 (no a WF01)

El plan original sugería atacar el webhook WF01 (`/webhook/whatsapp`). Al revisar WF01, el Code node "Extraer mensaje" **descarta cualquier campo del body que no sea de la forma WABA canónica** — `qa_force` se perdería entre WF01 y WF02.

Solución elegida: el simulador postea directo a `/webhook/wf02-router` con la forma canónica que produce WF01 (`{de, texto, nombre_perfil, tipo, ...}`) más el campo `qa_force`. Esto evita parchar WF01.

WF01 sigue válido para tests de integración futuros (Sprint 3+) que quieran validar el parseo del payload WABA real.

## Decisión arquitectural — container QA: NO existe todavía

Adrián decidirá si crea un container n8n separado para QA después de Sprint 1. **Mientras tanto**, el bypass está mergeado en `main` pero queda **inactivo** porque ningún env de n8n productivo tiene `QA_MODE=true`.

Caminos para activar Capa 1:

1. **Container QA dedicado (recomendado)**: stack Easypanel separado, mismo código n8n, `QA_MODE=true`. Aislamiento total de prod. Tests corren contra ese container.
2. **Toggle temporal en prod**: setear `QA_MODE=true` en el container productivo para una ventana corta (ej. madrugada). Riesgoso porque cualquier mensaje real con `qa_force` accidental saltaría OpenAI.
3. **Statu quo (default por ahora)**: tests escritos pero ejecutables sólo manualmente, no en CI. Ya sirve como documentación viva de side effects.

El CI workflow `.github/workflows/qa-smoke.yml` queda listo y arranca cuando Adrián configura los secrets.

## Roadmap

| Etapa | Casos | Estado |
|---|---|---|
| Smoke (Capa 1) | 17 implementados | ✅ Sprint 1 |
| Stubs (Capa 1 completo) | 80 con `@skip` | 📋 Sprint 1.5 |
| Conversacionales | TBD (~50) | ⏳ Sprint 2 |
| Adversariales | TBD (~30) | ⏳ Sprint 3 |

Los stubs tienen nombres descriptivos. Para implementar uno: borrar el `@SKIP`, llenar el body siguiendo el patrón de los smoke tests.

## Caveats conocidos

- **Tests escriben a Sheets reales.** El SID actual (`GOOGLE_SPREADSHEET_ID_QA`) apunta a la planilla productiva — el aislamiento se logra con prefijo `qa_*` en todos los IDs y `reset_env` antes de cada test. Si se decide separar, mover a una planilla dedicada.
- **`reset_env.clear_qa_rows()` borra filas vía `values:batchClear`** (deja la fila vacía, no la elimina). Con el tiempo la hoja acumula filas vacías; conviene compactar manualmente cada cierto tiempo.
- **El private key del Service Account se lee del container n8n via SSH** la primera vez. Eso requiere `VPS_PASS` en el shell + acceso SSH al VPS. En CI se pasa como `GOOGLE_PRIVATE_KEY` secret directo.
- **Los smoke tests no validan la respuesta textual del bot** — sólo status 200 + side effect en Sheets. Los mensajes WhatsApp salientes se mockean implícitamente porque los handlers fire-and-forget al graph.facebook.com fallan silencioso si las creds no están seteadas en el container QA.

## Archivos clave

- `helpers/waba_simulator.py` — POST al webhook WF02 con `qa_force`.
- `helpers/sheets_inspector.py` — read/find/append/clear contra Sheets via JWT.
- `helpers/state_inspector.py` — lee `/tmp/state` del container via paramiko.
- `helpers/llm_cache.py` — infra para Sprint 2 (no usado en Sprint 1).
- `helpers/reset_env.py` — borra filas `qa_*` de hojas relevantes.
- `fixtures/seed.py` — siembra CSVs de fixtures.
- `unit/test_smoke_*.py` — 17 smoke tests (mark `smoke`).
- `unit/test_stubs_*.py` — 80 stubs skipped (roadmap Sprint 1.5).
