# Setup — Calendar QA para estilista secundaria (qa_est_001)

## Estado actual

`qa_est_001` (estilista QA #1) en `tests/fixtures/seed_estilistas.csv` no tiene `calendar_id` real. Esto provoca que **4 tests** queden SKIP-IF condicionales:

| Test | Archivo |
|---|---|
| `test_estilista_bloquear_sin_solapamiento_crea` | `unit/test_stubs_estilista.py` |
| `test_estilista_bloquear_persiste_motivo` | `unit/test_stubs_estilista.py` |
| `test_estilista_marcar_completada_propia_ok` | `unit/test_stubs_estilista.py` |
| `test_estilista_marcar_completada_ya_completada_rechaza` | `unit/test_stubs_estilista.py` |

Estos tests requieren un Google Calendar real al cual el Service Account `estilo-y-color-bot@optimiqai-salon.iam.gserviceaccount.com` pueda escribir (crear/cancelar eventos).

## Tarea — 10 min de browser + 1 min CSV

1. Iniciar sesión en Google Calendar con la cuenta personal de Adrián (no la de OptimIQ AI).
2. **Crear un calendar nuevo**:
   - Sidebar → "+" junto a "Otros calendarios" → "Crear calendario nuevo".
   - Nombre: `QA Estilista Test`.
   - Zona horaria: `America/Santiago`.
3. **Compartir con el Service Account**:
   - En la lista de calendarios → hover sobre `QA Estilista Test` → tres puntos → "Configuración y uso compartido".
   - Sección "Compartir con personas y grupos específicos" → "Agregar personas".
   - Email: `estilo-y-color-bot@optimiqai-salon.iam.gserviceaccount.com`
   - Permiso: **"Hacer cambios en eventos"**.
   - Enviar.
4. **Copiar el calendar_id**:
   - Misma página de configuración → bajar a "Integrar calendario" → copiar **"ID del calendario"** (formato `xxxxxxx@group.calendar.google.com`).
5. **Pegar en CSV**:
   - Abrir `tests/fixtures/seed_estilistas.csv`.
   - En la fila `qa_est_001`, completar la columna `calendar_id` con el valor copiado.
   - Commit: `chore(qa): calendar real para qa_est_001 — destraba 4 tests`.
6. **Re-correr tests**:
   ```bash
   cd tests && VPS_PASS='Root4VpsEu2026!' pytest unit/test_stubs_estilista.py -v
   ```

## Resultado esperado

Tras setup:
- `qa_estilista_has_calendar()` (en `conftest.py`) devuelve `True`.
- Los 4 tests SKIP-IF dejan de skipearse y deben pasar (PASS).
- Cobertura real de bloqueo y marcar_completada por una estilista no-piloto.

## Nota de aislamiento

El calendar es de la cuenta personal de Adrián, NO de OptimIQ AI. Esto está bien porque es de uso QA exclusivo: nada productivo escribe ahí. Una vez asignado a una estilista en Sheets, los handlers del bot escribirán eventos como si fuese una estilista real — lo cual es exactamente lo que queremos validar.
