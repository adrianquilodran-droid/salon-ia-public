# INVENTARIO_DRAFTS — SalónOS

State machines / drafts persistidos a disco en el container n8n. Búsqueda exhaustiva en `workflows/*.json` por `/tmp/state/`, `fs.readFileSync`, `fs.writeFileSync`.

## Hallazgos

Solo se encontró **una** familia de archivos persistidos: `hist_{telefono}.json`. **No existen state machines de drafts** (multi-step) tipo "draft de reserva pendiente de confirmar" o "comprobante en revisión". El único state machine real es el historial conversacional, y el flujo de reserva/cancelación se resuelve en un solo turno (los datos parciales viven solo en el historial que se pasa al LLM).

---

## 1. `hist_{telefono}.json` — historial conversacional

**Path:** `/tmp/state/hist_{telefono_normalizado}.json` (telefono = `j.de.replace(/\D/g, '')`).

**Workflows que lo tocan:**
- WF02 nodo `code-hist-leer` ("Leer historial") — `fs.readFileSync` al inicio del flujo.
- WF02 nodo `code-hist-guardar` ("Guardar historial") — `fs.writeFileSync` al final, antes de `Enviar WA`.

**Agentes que lo usan:** los 4 (DUEÑA, ESTILISTA, CLIENTA, NO_REGISTRADA) reciben `j.historial` ya cargado.

**Schema del archivo:**
```json
{
  "actualizado": <ms epoch>,
  "mensajes": [
    {"t": <ms>, "de": "user", "texto": "..."},
    {"t": <ms>, "de": "assistant", "texto": "..."}
  ]
}
```
Tope 40 mensajes (`slice(-40)`). El agente toma los últimos 30 (`historial.slice(-30)`).

**Formato alternativo aceptado al leer:** `{role: 'user'|'assistant'|'system'|'tool', content: string}` (DUEÑA y NO_REGISTRADA soportan ambos formatos al construir messages, CLIENTA/ESTILISTA solo el formato `{de, texto}`).

**Estados intermedios:** ninguno explícito — es solo append-only de turnos.

**Trigger de creación:** primer mensaje entrante del teléfono (mkdir + writeFileSync con array nuevo).

**Trigger de cierre exitoso:** no hay. El archivo persiste indefinidamente, se trunca por sliding window (40).

**Trigger de cancelación / reset manual:** mensaje del usuario que matchee `/^(reiniciar|cancelar|reset|menu|empezar de nuevo)$/i` (en `code-hist-leer`). Vacía `mensajes` y borra el archivo (`fs.unlinkSync`).

**Timeout (TTL):** 30 minutos. Si `(ahora - prev.actualizado) > 30*60*1000`, en el read se descarta el contenido y se arranca con `mensajes=[]` (el archivo se sobreescribe en el siguiente write). El archivo NO se borra automáticamente; solo se ignora.

**Comportamiento ante mensajes off-topic mid-draft:** N/A — no hay drafts. Cada turno es independiente; el LLM ve los últimos 30 mensajes y decide. Si el usuario cambia de tema, el system prompt + tools le permiten al LLM "soltar" la propuesta anterior (no hay estado server-side que retener para forzar continuar el flujo previo).

**Limitaciones a tener en cuenta para QA:**
- TTL silencioso: tests que dejen 30+ min entre mensajes verán historial reseteado sin notificación.
- Reset por keyword es idempotente: enviar "menu" en cualquier momento limpia el historial.
- El archivo se sobreescribe entero en cada turno → no concurrency-safe (si llegan 2 mensajes del mismo número en paralelo, último write gana).
- No hay borrado automático de archivos huérfanos en `/tmp/state/`. Crece con el número total de teléfonos que escribieron alguna vez.

---

## 2. (No existe) — drafts de reserva / pago / inscripción

Buscado y NO encontrado:
- `draft_reserva_{telefono}.json` — el bot propone fecha/hora/servicio y espera "sí, confirma". Hoy ese estado vive solo en el historial conversacional; el LLM lo reconstruye cada turno desde los últimos 30 mensajes.
- `draft_comprobante_{telefono}.json` — recepción de comprobantes de transferencia con verificación Vision asíncrona. No implementado.
- `draft_inscripcion_{telefono}.json` — la inscripción en `INSCRIPCIONES!A1` se hace de un solo write idempotente desde `agente-nuevo`, no hay archivo intermedio.
- `bloqueo_pendiente_{estilista}.json` — `bloquear_horario` usa flujo two-step pero el "estado pendiente" se implementa pasándole `args.confirmar=true` al LLM en el siguiente turno (vía historial). No hay archivo.

**Implicación para QA:** confirmaciones two-step ("¿sí cancelá?" → "sí cancelá") son frágiles, dependen 100% del LLM recordando el contexto vía historial. Si el TTL expira entre la propuesta y la confirmación, se pierde la intención.

---

## Inconsistencias detectadas

1. **TTL implícito vs documentado**: el TTL de 30 min está hardcodeado en `code-hist-leer` (`TTL_MS = 30 * 60 * 1000`) — debería estar en CONFIGURACION según la regla DURA #1 ("cero hardcode"). No hay env ni hoja para parametrizarlo.
2. **Tope 40 mensajes hardcodeado** en `code-hist-guardar` (`prev.mensajes.slice(-40)`). Misma regla violada.
3. **`hist_{telefono}.json` se mezcla con cualquier otro archivo en `/tmp/state/`** — no hay subcarpetas. Si en el futuro se agregan drafts, conviene `state/historial/`, `state/drafts/`.
4. **No hay limpieza** de archivos viejos (>30 min sin uso). Acumulación lenta pero monótona.
5. **El agente `Agente fallback` (rol no clasificado)** también pasa por `Guardar historial`, así que crea `hist_{telefono}.json` aún para mensajes que el sistema no supo procesar — útil para debug, pero genera ruido.
