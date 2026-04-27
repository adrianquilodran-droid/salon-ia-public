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

## Sprint 2 — Capa 2 conversacional (no ejecutable aún)

Sprint 2 entrega framework + 5 tests integration + 20 stubs. **NO usa el bypass `qa_force`** — postea texto natural y deja que el LLM real (gpt-4.1 para DUEÑA, gpt-4o-mini para resto) decida la `accion`. Validamos status + side effects en Sheets + opcional `bot_response` capturada via trace.

### Cómo correr (cuando QA env esté listo)

```bash
# Ya con .env.qa configurado y container n8n con QA_MODE=true:
pytest -m regression                       # los 22 tests Capa 2 + smoke Capa 1
pytest tests/integration/test_capa2_duena_registra_gasto_natural.py -v
```

Costo estimado por corrida completa de los 5 tests: **~$1.10 USD** (5 calls a gpt-4.1 + opcional judge en gpt-4o-mini, sin cache). En re-corridas con cache hit baja a ~$0.10. El hook de cost tracking del `conftest` imprime totales al final de la session.

### Pre-requisitos de infra

1. `.env.qa` con `OPENAI_API_KEY`, `QA_DUENA_PHONE`, `QA_ESTILISTA_PHONE`, `QA_CLIENTA_PHONE`, `QA_NUEVA_PHONE`.
2. Container n8n con WF02 desplegado y env vars QA correspondientes (DUENAS, ESTILISTAS_TELEFONOS, etc.) reconociendo los teléfonos QA.
3. **Pendiente Sprint 2.5**: instrumentación en WF02 para escribir `/tmp/state/qa_trace/<wa_message_id>.json` con `{exec_id, accion, args, bot_response}` — sin esto el runner devuelve `bot_response=None` y los checks del trace quedan como "no verificable" (los tests aún validan side effects en Sheets, que es la verdad de los hechos).
4. Decisión pendiente: container QA dedicado vs toggle temporal (ver sección "Decisión arquitectural — container QA"). Mientras no se resuelva, tests Capa 2 corren manualmente o en una ventana específica.

### Helpers nuevos Sprint 2

- `helpers/conversation_runner.py` — `run_conversation(phone, turns, delay_s, trace_timeout_s)` para multi-turno con asserts declarativos por turno.
- `helpers/llm_judge.py` — `judge(criteria, actual_response)` para validar tono/naturalidad cuando substring no alcanza. Cachea via `llm_cache`.
- `helpers/html_reporter.py` — stub para post-procesar `pytest --json-report` (Sprint 4 lo enriquece).
- `state_inspector.read_qa_trace(wa_message_id)` y `get_last_outbound_text(phone)` — contratos de instrumentación a futuro.

### Cost tracking

Cualquier test marcado `@pytest.mark.llm` tiene un hook autouse que cuenta llamadas a `api.openai.com`, lee `usage` y suma costo. Al final del run pytest imprime resumen por modelo. Pricing configurable por env `QA_PRICING_GPT_4_1=2.50,10.00`.

## Roadmap

| Etapa | Casos | Estado |
|---|---|---|
| Smoke (Capa 1) | 17 implementados | ✅ Sprint 1 (`qa-sprint1`) |
| Stubs (Capa 1 completo) | 80 con `@skip` | 📋 Sprint 1.5 |
| Conversacional (Capa 2) | 5 implementados + 20 stubs | ✅ Sprint 2 (`qa-sprint2`, no ejecutable) |
| Conversacional completa | ~25 stubs → tests | ⏳ Sprint 2.5 (depende infra QA) |
| Adversariales | TBD (~30) | ⏳ Sprint 3 |
| Reporte HTML enriquecido | columnas custom | ⏳ Sprint 4 |

Los stubs tienen nombres descriptivos. Para implementar uno: borrar el `@SKIP`, llenar el body siguiendo el patrón de los smoke tests.

## Convención XFAIL vs SKIP

> **XFAIL se usa SOLO para bugs conocidos que vamos a arreglar en una versión futura concreta. Cada XFAIL debe tener un comentario con el issue/ticket asociado.**
>
> **SKIP con `pytest.mark.skipif(condicion)` se usa para tests que no aplican en la configuración actual pero se activarán automáticamente cuando la condición cambie.**
>
> **Nunca dejar XFAIL "huérfanos" sin justificación trazable.**

Reglas operativas:

- `@pytest.mark.xfail(reason="…", strict=False)` — exclusivo para **bugs conocidos**. La razón debe nombrar el issue/ticket (`docs/issues/<slug>.md` o link a GH issue) y la versión donde se va a arreglar. Ejemplo aceptable: `xfail(reason="bug WF02 #42: hora_fin antes de hora_inicio se persiste; fix planeado v1.6")`.
- `@pytest.mark.skipif(<expr>, reason="…")` — preferido para **incompatibilidades de configuración**. La condición debe ser verificable (env var, contenido de seed CSV, capacidad del runtime). El test se activa automáticamente cuando la condición invierte. Ejemplo: `skipif(is_single_stylist_mode(), reason="requiere ≥2 estilistas activas con calendar")`.
- `@pytest.mark.skip(reason="…")` simple (incondicional) — **evitar**. Si no hay condición clara para activarlo, probablemente sea un bug y debe ser xfail con ticket, o un test mal pensado que conviene borrar.

Variables de control de skipif vigentes:

| Variable | Default | Activa qué |
|---|---|---|
| `QA_BYPASS_MODE` | `true` | Cuando `false` (Capa 2/3 con LLM real), activa tests que validan lógica del Agente (no del handler), ej. INSCRIPCIONES idempotente. |
| `QA_INSTRUMENTATION_DEEP` | `false` | Cuando `true`, activa tests que requieren mocking profundo de Calendar API (timeout, calendar_id vacío, etc). |
| Seed CSV `qa_est_001.calendar_id` | vacío | Cuando se llena (ver `docs/issues/setup-calendar-qa.md`), `qa_estilista_has_calendar()` devuelve `true` y se activan los tests de bloqueo/cierre por estilista. |
| Seed CSV `seed_estilistas.csv` activas | 1 (single-stylist) | Cuando hay ≥2 activas, `is_single_stylist_mode()` devuelve `false` y se activan tests de "ranking", "múltiples futuras", "cita ajena". |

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
