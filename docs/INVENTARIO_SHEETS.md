# INVENTARIO_SHEETS — SalónOS

Inventario real de hojas Sheets referenciadas en los workflows. Cada hoja se compara contra el schema teórico de `sheets_template.md`. Las posiciones de columna son las que el código asume al construir filas (`const fila = [...]`) y/o al leer rangos (`AGENDA!A1:R`, etc.).

---

## CONFIGURACION

**Lee:** WF02 `Cargar contexto (Sheets)` (`!A2:B`), WF04 `Procesar recordatorios` (`!A2:B`), WF11 `Procesar retención` (`!A2:B`).
**Escribe:** ningún workflow. Edición manual por la dueña.

**Estructura usada por el código:** key/value, lee solo cols A y B (parametro / valor). Ignora `descripcion` (col C del schema).

**Keys efectivamente leídas:**
`SALON_NOMBRE`, `ASISTENTE_NOMBRE`, `SALON_DIRECCION`, `HORARIO_APERTURA`, `HORARIO_CIERRE`, `DIAS_OPERACION`, `SLOT_MINUTOS`, `RESERVA_ANTICIPACION_MIN_DIAS`, `RESERVA_VENTANA_MAX_DIAS`, `RECORDATORIOS_ACTIVOS`, `RECORDATORIO_CITA_HORAS_PREVIAS`, `VUELVE_PRONTO_ACTIVO`, `INSTAGRAM_HANDLE`, `DIRECTORIO_WHATSAPP`, `HISTORIAL_TTL_MINUTOS`, `HISTORIAL_MAX_MENSAJES`, `HISTORIAL_MENSAJES_AL_LLM`.

**Defaults defensivos en código (si la key falta en la sheet):**
- `HISTORIAL_TTL_MINUTOS` → `30`
- `HISTORIAL_MAX_MENSAJES` → `40`
- `HISTORIAL_MENSAJES_AL_LLM` → `15`

Las 3 últimas keys fueron agregadas a la hoja por `scripts/applied_patches/_lote3_fix31.py` (idempotente, ya aplicado el 2026-04-28). Si la sheet de un nuevo salón no las tiene, el código sigue funcionando con los defaults — pero la regla DURA #1 (cero hardcode) exige tenerlas como filas en la hoja para customizar por salón.

---

## CLIENTAS

**Rango leído:** `!A1:K` (11 columnas) en WF02, WF04, WF11.

**Schema teórico (sheets_template.md):**
| pos | col |
|---|---|
| A | id |
| B | nombre |
| C | telefono |
| D | email |
| E | fecha_registro |
| F | ultima_visita |
| G | ultima_estilista_id |
| H | preferencias |
| I | notas |
| J | tags |
| K | vuelve_pronto_ultimo_envio |

**Estructura asumida por código de escritura (`Handler reservar_cita`):**
```js
[newId, args.clienta_nombre, telRaw, '', hoyISO_now, '', '', '', '', '', '']
```
→ Coincide con el schema (id, nombre, telefono, email, fecha_registro, vacíos).

**Escrituras encontradas:**
- WF02 `Handler reservar_cita` → append en `!A1` (cuando la clienta es nueva).
- WF02 `Handler marcar_completada` → batchUpdate de `ultima_visita` y `ultima_estilista_id` por id.
- WF11 `Procesar retención` → batchUpdate de `vuelve_pronto_ultimo_envio` por id.

**Lecturas:** WF02 (todos los handlers que reciben contexto), WF04, WF11.

**Restricciones inferidas:**
- `telefono` se compara siempre normalizado: `String(x).replace(/\D/g, '')`.
- `id` formato `cli{8 chars random base36}` cuando lo crea el bot; otros pueden venir manuales.
- `tags` se busca substring `'eliminada'` para soft-delete.

---

## ESTILISTAS

**Rango leído:** `!A1:Z` en WF02 (full row, sin asumir columnas fijas — usa `rowsToObjects`).

**Schema teórico:** `id, nombre, telefono, rol, especialidades, comision_porcentaje, horario_apertura, horario_cierre, dias_laborales, banco, tipo_cuenta, numero_cuenta, rut_titular, nombre_titular, activo`.

**Columnas adicionales detectadas en código real (no en schema):**
- **`calendar_id`** — usado en WF02 (`consultar_disponibilidad`, `reservar_cita`, `ver_agenda_hoy`, `bloquear_horario`, `cancelar_ultima_cita`, agente NO_REGISTRADA filter `e.calendar_id`). Crítica: estilistas sin `calendar_id` no se consideran activas para el motor de agenda.

**Restricciones inferidas:**
- Match por teléfono: `t.endsWith(de) || de.endsWith(t)` (sufijo bidireccional).
- `activo === 'false'` excluye (string literal, no bool).
- Match por nombre: case-insensitive trim, intenta exact, primera palabra, includes.
- `comision_porcentaje` se lee como float, default 0.
- `rol` clasificado como DUEÑA si contiene `dueñ` o == `duena`; sino ESTILISTA.

**Escrituras:** ningún workflow escribe ESTILISTAS. Es read-only desde n8n.

---

## SERVICIOS

**Rango leído:** `!A1:I` (9 cols) en WF02, WF04, WF11.

**Schema teórico:** `id, nombre, estilista_id, duracion_min, precio, frecuencia_sugerida_dias, categoria, activo` (8 cols → schema cubre A-H).

**Diferencia:** código lee A:I (9 cols) → puede haber una columna extra en la hoja real (no documentada en sheets_template) o simplemente sobre-rango.

**Restricciones inferidas:**
- `activo` filtrado con `String(x.activo).toLowerCase() !== 'false'`.
- `id` formato `s{N}` (regex `/^s\d+/` en `_resolveServicio`).
- Match por nombre similar a estilistas.

**Escrituras:** ninguna. Read-only.

---

## AGENDA

**Rangos leídos:**
- `!A1:R` (18 cols) en WF02 (`reservar_cita` para conflicto futuro, `cancelar_ultima_cita`, `bloquear_horario`, `Handler ver_mis`, agente CLIENTA inline próxima cita).
- `!A1:S` (19 cols) en WF02 `marcar_completada`, WF15, `reporte_dia`, `resumen_semanal`.
- `!A2:R` en WF02 agente CLIENTA inline.

**Schema teórico (sheets_template.md, 17 columnas):**
| pos | col |
|---|---|
| A | id |
| B | fecha |
| C | hora_inicio |
| D | hora_fin |
| E | clienta_id |
| F | servicio_id |
| G | estilista_id |
| H | estado |
| I | precio_final |
| J | forma_pago |
| K | comprobante_url |
| L | comprobante_verificado |
| M | reservado_en |
| N | canal_reserva |
| O | notas |
| P | recordatorio_24h_enviado |
| Q | recordatorio_2h_enviado |

**Estructura real escrita por `Handler reservar_cita` (18 columnas):**
```js
[cita_id, fecha, desde, hasta, clienta_id_final, s.id, est_id, 'reservada',
 s.precio || '', 'pendiente', '', 'false', nowIso, 'whatsapp', bundleSuffix,
 'false', 'false', gcal_event_id]
```
| pos | col real |
|---|---|
| A | id |
| B | fecha |
| C | hora_inicio |
| D | hora_fin |
| E | clienta_id |
| F | servicio_id |
| G | estilista_id |
| H | estado |
| I | precio_final |
| J | forma_pago |
| K | comprobante_url |
| L | comprobante_verificado |
| M | reservado_en |
| N | canal_reserva |
| O | **bundleSuffix** (no `notas`) |
| P | recordatorio_24h_enviado |
| Q | recordatorio_2h_enviado |
| R | **gcal_event_id** (no documentado en schema) |

**Estructura real escrita por `Handler bloquear_horario` (BLOQUEO row, 18 cols):**
```js
['b...{id}', fecha, hora_inicio, hora_fin, 'BLOQUEO', '', est_id, 'bloqueo',
 '', '', '', 'false', nowIso, 'whatsapp', motivo, 'false', 'false', created.id || '']
```
Mismo orden, `clienta_id='BLOQUEO'`, `estado='bloqueo'`, col O = motivo en lugar de bundleSuffix.

**Escrituras:**
- WF02 `Handler reservar_cita` → append A1 (1..N filas según combo).
- WF02 `Handler bloquear_horario` → append A1 (1 fila BLOQUEO) + PUT col `estado` (`reprogramacion_pendiente`) por _rowIndex en citas afectadas.
- WF02 `Handler cancelar_ultima_cita` → PUT col `estado=cancelada`.
- WF02 `Handler marcar_completada` → batchUpdate cols `estado/forma_pago/precio_final`.
- WF04 `Procesar recordatorios` → batchUpdate cols `recordatorio_24h_enviado` / `recordatorio_2h_enviado` = `'true'`.

**Lecturas:** WF02 (varios), WF04, WF11, WF15.

**Restricciones inferidas:**
- Enum `estado`: `'reservada' | 'confirmada' | 'completada' | 'cancelada' | 'no_show' | 'reprogramacion_pendiente' | 'bloqueo'` — el código usa case-insensitive (`String(x).toLowerCase()`).
- Enum `forma_pago`: `'transferencia' | 'efectivo' | 'pendiente'`.
- Enum `canal_reserva`: el bot siempre escribe `'whatsapp'`. El schema permite también `'dueña_manual'` y `'estilista_manual'`.
- `fecha` formato `YYYY-MM-DD`.
- `hora_inicio`/`hora_fin` formato `HH:MM` (24h, alineadas a `SLOT_MINUTOS`).
- Booleanos como strings literal `'true'` / `'false'`.
- `id` formato `c{rand}{ts}` (cita) o `b{rand}{ts}` (bloqueo).
- `clienta_id='BLOQUEO'` y `estado='bloqueo'` para filas de bloqueo.
- `precio_final` int CLP sin decimales.

---

## GASTOS

**Rango leído:** `!A1:I` (9 cols) en WF02 `ver_caja`, `reporte_dia`, `resumen_semanal`, WF15.

**Schema teórico:** `id, fecha, categoria, monto, descripcion, comprobante_url, comprobante_ocr, registrado_por, registrado_en` (9 cols, OK).

**Estructura escrita por `Handler registrar_gasto`:**
```js
[shortId(), fecha, categoria, String(monto), descripcion, '', '', usuario.id || 'DUENA', nowIso]
```
Coincide con schema.

**Escrituras:** WF02 `Handler registrar_gasto`. **Lecturas:** WF02 (caja/reporte), WF15.

**Restricciones inferidas:**
- `monto` int CLP > 0 (validado).
- `id` formato `g{rand}{ts}`.
- `registrado_por` = `usuario.id` o literal `'DUENA'`.
- `categoria` libre, sugeridos `insumos/servicios_básicos/arriendo/otros` (en system prompt, no validado en handler).

---

## PAGOS

**Rango leído:** `!A1:K` (11 cols).

**Schema teórico:** `id, fecha, cita_id, clienta_id, estilista_id, monto, forma_pago, comprobante_url, comprobante_verificado, comision_calculada, registrado_en` (11 cols).

**Estructura escrita por `Handler marcar_completada`:**
```js
[shortId(), cita.fecha, cita_id, cita.clienta_id, cita.estilista_id,
 String(precio), forma_pago, cita.comprobante_url || '',
 String(cita.comprobante_verificado || 'false'), String(comision), nowIso]
```
Coincide con schema.

**Escrituras:** WF02 `Handler marcar_completada`. **Lecturas:** WF02 (caja, reporte_dia, resumen_semanal), WF15.

**Restricciones inferidas:**
- `id` formato `p{rand}{ts}`.
- `comision` = `round(precio * comision_porcentaje / 100)`.
- Booleanos como string `'true'/'false'`.

---

## INSCRIPCIONES

**Rango leído:** `!A1:F` (6 cols) en WF02 agente NO_REGISTRADA.

**Schema teórico:** `telefono, nombre, fecha_primer_contacto, servicio_interes, estado, notas` (6 cols).

**Estructura escrita por `agente-nuevo`:**
```js
[telefono, nombre_detectado, now, texto, 'pendiente_confirmar', '']
```
Coincide.

**Escrituras:** solo agente NO_REGISTRADA (idempotente por telefono). **Lecturas:** mismo agente para chequear duplicado.

**Restricciones inferidas:**
- Enum `estado`: `'pendiente_confirmar' | 'aceptada' | 'rechazada'` (solo se escribe `pendiente_confirmar`).
- `telefono` se busca con normalización (`replace(/\D/g, '')`).
- `fecha_primer_contacto` formato `YYYY-MM-DD HH:MM:SS` (datetime).

---

## METRICAS_USO

**Rango leído:** ninguno (write-only desde WF15).

**Schema teórico (13 cols):** `fecha, ejecuciones_n8n, mensajes_wa_entrantes, mensajes_wa_salientes, reservas_creadas, reservas_canceladas, citas_completadas, ingresos_dia, gastos_dia, tokens_openai, llamadas_ideogram, posts_instagram, costo_estimado_usd`.

**Escritura WF15:** 13 valores en orden. Cols 2-4 (ejecuciones_n8n, msg_in, msg_out) y 10-13 (tokens, ideogram, posts, costo) siempre `'0'` (no instrumentadas).

**Escrituras:** solo WF15 daily 23:50 append.

---

## ERRORES_LOG

**Schema teórico (7 cols):** `timestamp, workflow_id, workflow_name, node_name, mensaje_error, ejecucion_url, notificado_a_soporte`.

**Escritura WF10:** 7 valores en orden, `notificado_a_soporte = 'true'` siempre.

**Escrituras:** solo WF10 (Error Trigger).
**Lecturas:** ningún workflow.

---

## Inconsistencias detectadas

1. **AGENDA col O (`notas`) sobreescrita con datos no documentados:** `reservar_cita` escribe `bundleSuffix` (id corto del combo) y `bloquear_horario` escribe `motivo`. Ningún handler las trata como `notas` libre. Si la dueña escribe notas manualmente en el sheet, se confunden con bundle/motivo.
2. **AGENDA col R (`gcal_event_id`) no está en sheets_template.md.** El schema documenta 17 columnas; el código escribe 18. Si la dueña creó la hoja con el schema teórico, las cancelaciones via `_gcalDelete` fallarán silenciosamente porque `cita.gcal_event_id` será `undefined`.
3. **AGENDA leída con rangos inconsistentes:** unos handlers usan `!A1:R` (18 cols), otros `!A1:S` (19 cols). Si hubiera una col 19 (`gcal_event_id` documentado tras agregarlo), `cancelar_ultima_cita` y `bloquear_horario` la perderían.
4. **ESTILISTAS columna `calendar_id`** no está en sheets_template.md, pero el código la requiere para todo el motor de agenda. Estilistas sin esa columna llenada quedan invisibles para `consultar_disponibilidad`, `reservar_cita`, etc.
5. **SERVICIOS leídas con `!A1:I` (9 cols)** mientras el schema solo lista 8. Posible col extra no documentada o sobre-rango benigno.
6. **CLIENTAS columna `email` (D)** se escribe siempre vacía por el bot. La columna se mantiene por el schema pero ningún flujo la pobla.
7. **PAGOS hereda `comprobante_url` y `comprobante_verificado` desde la cita** — si el flujo de comprobantes nunca los setea en AGENDA (no encontrado en código), ambos quedarán siempre vacío/false en PAGOS. El flujo de comprobantes (Vision OCR) **no está implementado en los workflows actuales**.
8. **CONFIGURACION col C `descripcion`** es ignorada por todos los workflows.
9. **METRICAS_USO 8 de 13 cols quedan en `'0'`** — métricas operativas no instrumentadas (tokens, mensajes, posts).
10. **canal_reserva nunca toma valores `'dueña_manual'` o `'estilista_manual'`** — todo lo que pase por el bot va con `'whatsapp'`, aunque sea agendado por la dueña vía Camila. La distinción del schema queda muerta a menos que se edite la hoja a mano.
11. **AGENDA estado `'bloqueo'`** existe en el código pero el schema teórico lista `'reservada/confirmada/completada/cancelada/no_show/reprogramacion_pendiente'` (sin `bloqueo`).
