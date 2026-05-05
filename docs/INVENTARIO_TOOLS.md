# INVENTARIO_TOOLS — SalónOS

Inventario real de tools por agente, leído desde `workflows/WF02_router_roles.json`. Cada agente es un Code node con array `tools[]` que se pasa al LLM con `tool_choice: 'auto'`. La acción devuelta entra al `Switch acción` y enruta a un handler específico (`Handler {nombre_tool}`).

**Migración mayo 2026: OpenAI → DeepSeek (chat).** Endpoint OpenAI-compatible `https://api.deepseek.com/v1/chat/completions`. Tool calling soportado idéntico. Vision sigue en OpenAI (WF08).

Modelo DeepSeek por agente (env vars con fallback `DEEPSEEK_MODEL_DEFAULT`, default literal `deepseek-v4-pro` o `deepseek-v4-flash`):
- DUEÑA → `DEEPSEEK_MODEL_DUENA` (default `deepseek-v4-pro`), temp 0.3
- ESTILISTA → `DEEPSEEK_MODEL_ESTILISTA` (default `deepseek-v4-flash`), temp 0.3
- CLIENTA → `DEEPSEEK_MODEL_CLIENTA` (default `deepseek-v4-flash`), temp 0.4
- NO_REGISTRADA → `DEEPSEEK_MODEL_NUEVA` (default `deepseek-v4-flash`), temp 0.4

---

## DUEÑA — agente `agente-duena`

10 tools.

| Tool | Parámetros | Handler / Side effects | Estado |
|---|---|---|---|
| `ver_caja` | `periodo` (enum `hoy/ayer/semana/mes/fecha`, **req**), `fecha` (str YYYY-MM-DD, opc) | `Handler ver_caja`. Lee Sheets `PAGOS!A1:K`, `GASTOS!A1:I` (batchGet). API: oauth2.googleapis.com, sheets.googleapis.com. | implementada |
| `registrar_gasto` | `monto` (num **req**), `descripcion` (str **req**), `categoria` (str opc) | `Handler registrar_gasto`. Append a `GASTOS!A1`. Valida `monto>0`, requiere categoría/monto/descripción. `registrado_por=usuario.id || 'DUENA'`. | implementada |
| `reporte_dia` | `fecha` (str opc, default hoy) | `Handler reporte_dia`. batchGet `AGENDA!A1:S`, `PAGOS!A1:K`, `GASTOS!A1:I`. Calcula completadas/canceladas/no_show + ingresos + top servicios + ranking estilistas. | implementada |
| `resumen_semanal` | (sin args) | `Handler resumen_semanal`. batchGet AGENDA + PAGOS + GASTOS. Ventana últimos 7 días. Devuelve totales, mejor día, top estilista. | implementada |
| `consultar_disponibilidad` | `fecha` (str **req**), `estilista_id` (str opc), `servicio_id` (str opc) | `Handler consultar_disponibilidad`. Lee **Google Calendar** (`calendar.googleapis.com`) por `estilista.calendar_id`. Validaciones: `RESERVA_ANTICIPACION_MIN_DIAS`, `RESERVA_VENTANA_MAX_DIAS`, `DIAS_OPERACION` (rechaza días no listados), single-stylist default. | implementada |
| `reservar_cita` | `clienta_telefono` (**req**), `clienta_nombre`, `servicio_nombre` (**req**), `estilista_nombre` (**req**), `fecha` (**req**), `hora` (**req**) | `Handler reservar_cita`. Crea evento en Calendar + append a `AGENDA!A1`. Si la clienta no existe → append a `CLIENTAS!A1` con id nuevo. Valida ventana, día operación, slot alineado, fin dentro de horario, busy via Calendar, conflicto por clienta (ya tiene cita futura en otra fecha). Soporta combo (`servicios_ids` array). | implementada |
| `ver_agenda_hoy` | `fecha` (opc default hoy), `estilista_id` (opc) | `Handler ver_agenda_hoy`. Lee Calendar de la(s) estilista(s). DUEÑA = todas; otros = la propia. | implementada |
| `bloquear_horario` | `estilista_id`, `estilista_nombre`, `fecha` (**req**), `hora_inicio` (**req**), `hora_fin` (**req**), `motivo`, `confirmar` (bool) | `Handler bloquear_horario`. Lee `AGENDA!A1:R`, detecta citas afectadas, **flujo two-step** (sin `confirmar=true` solo lista; con `confirmar=true` cancela). Side effects: borra eventos Calendar, marca AGENDA `estado=reprogramacion_pendiente`, envía WA texto a cada clienta vía graph.facebook.com, crea evento BLOQUEO en Calendar, append a AGENDA con `clienta_id=BLOQUEO`/`estado=bloqueo`. | implementada |
| `marcar_completada` | `cita_id`, `clienta_telefono`, `monto` (**req**), `forma_pago` (enum `efectivo/transferencia` **req**) | `Handler marcar_completada`. Resuelve nombre→tel/id si LLM pasó nombre. Lee `AGENDA!A1:S`. batchUpdate AGENDA (`estado=completada`, `forma_pago`, `precio_final`). Append a `PAGOS!A1` con comisión calculada. batchUpdate `CLIENTAS` (`ultima_visita`, `ultima_estilista_id`). Validaciones: forma_pago whitelist, no completar cita ya completada/cancelada, autoriza solo si `cita.estilista_id===usuario.id` o rol DUEÑA. | implementada |
| `cancelar_ultima_cita` | `clienta_telefono` (**req**) | `Handler cancelar_ultima_cita`. Lee `AGENDA!A1:R`. Filtra activas (`reservada/confirmada`) de la clienta target, ordena, cancela la más próxima. Borra evento Calendar (`gcal_event_id`). PUT a AGENDA `estado=cancelada`. | implementada |

> El system prompt declara también `publicar_instagram` como “función no programada”. La tool real `publicar_instagram` no figura en `tools[]` del agente DUEÑA — el switch sí tiene la rama (alimentada por imagen entrante con caption), ver más abajo.

---

## ESTILISTA — agente `agente-estilista`

3 tools (gestión propia de agenda).

| Tool | Parámetros | Handler / Side effects | Estado |
|---|---|---|---|
| `ver_agenda_hoy` | (sin args) | `Handler ver_agenda_hoy`. Default a la estilista propia (no DUEÑA → solo su calendar). | implementada |
| `bloquear_horario` | `fecha` (**req**), `hora_inicio` (**req**), `hora_fin` (**req**), `motivo` (opc) | `Handler bloquear_horario`. Si no se pasa estilista, asume `usuario.id`. Mismo flujo two-step (`confirmar=true`). | implementada |
| `marcar_completada` | `cita_id` (**req**), `forma_pago` (enum, **req**), `precio_final` (num opc) | `Handler marcar_completada`. Mismo handler que DUEÑA. Solo permite si `cita.estilista_id === usuario.id`. | implementada |

---

## CLIENTA — agente `agente-clienta`

5 tools.

| Tool | Parámetros | Handler / Side effects | Estado |
|---|---|---|---|
| `consultar_disponibilidad` | `fecha` (**req**), `servicio_interes` (str opc, descriptivo) | `Handler consultar_disponibilidad`. (mismo handler que DUEÑA) | implementada |
| `reservar_cita` | `fecha` (**req**), `hora` (**req**), `servicio_id` (opc), `estilista_id` (**req**) | `Handler reservar_cita`. (mismo handler) | implementada |
| `cancelar_ultima_cita` | (sin args) | `Handler cancelar_ultima_cita`. Si rol=CLIENTA y no se pasa target, cancela la propia (`usuario.id`). | implementada |
| `ver_mi_proxima_cita` | (sin args) | `Handler ver_mis` (rama por `accion`). Lee `AGENDA!A1:R`, filtra `clienta_id===usuario.id` con estado `reservada/confirmada`, devuelve la próxima. | implementada |
| `ver_mi_historial` | (sin args) | `Handler ver_mis`. Lee `AGENDA!A1:R`, devuelve últimas 5 con `estado=completada`. | implementada |

> Nota: el agente CLIENTA computa además **inline en el prompt** (no como tool) la "próxima cita" cargándola server-side desde AGENDA via JWT, antes de pasar al LLM. Esto es código en el agente, no una tool del LLM.

---

## NO_REGISTRADA — agente `agente-nuevo`

2 tools.

| Tool | Parámetros | Handler / Side effects | Estado |
|---|---|---|---|
| `consultar_disponibilidad` | `fecha` (**req**), `servicio_interes` (opc) | `Handler consultar_disponibilidad`. | implementada |
| `reservar_cita` | `fecha` (**req**), `hora` (**req**), `estilista_id` (**req**), `clienta_telefono` (**req**), `clienta_nombre` (**req**), `servicio_id` (opc), `servicios_ids` (array opc) | `Handler reservar_cita`. Auto-promueve a CLIENTA via append en CLIENTAS. | implementada |

> Side effect adicional **del agente** (antes de invocar tools, no como tool): en cada turno escribe a `INSCRIPCIONES!A1` (idempotente por teléfono) y notifica a `DIRECTORIO_WHATSAPP` por WA. Esto NO es una tool ni un handler — es lógica del Code node `agente-nuevo`.

---

## Tools centralizadas (router-level)

| Tool | Quién la dispara | Handler |
|---|---|---|
| `publicar_instagram` | LLM debería emitirla con `args.waba_media_id`. **No declarada en `tools[]` de ningún agente** — solo está como rama del `Switch acción`. El handler revisa `args.waba_media_id || j.imagen_id`. | `Handler publicar_instagram` → POST a `webhook/wf08-publicar-ig` (WF08). Fire-and-forget. | implementada sin probar (alcanzable solo si LLM la inventa o si imagen entrante usa otro flujo) |
| `responder_texto` (default) | Cualquier agente cuando no hay tool_calls. | `Guardar historial` → `Enviar WA`. | implementada |
| (acción desconocida) | Fallback `Switch acción`. | `Acción desconocida` → texto fijo "Esa función todavía no la tengo implementada". | implementada |

---

## Resumen tools por agente

| Tool | DUEÑA | ESTILISTA | CLIENTA | NO_REGISTRADA |
|---|:-:|:-:|:-:|:-:|
| ver_caja | ✓ | | | |
| registrar_gasto | ✓ | | | |
| reporte_dia | ✓ | | | |
| resumen_semanal | ✓ | | | |
| consultar_disponibilidad | ✓ | | ✓ | ✓ |
| reservar_cita | ✓ | | ✓ | ✓ |
| ver_agenda_hoy | ✓ | ✓ | | |
| bloquear_horario | ✓ | ✓ | | |
| marcar_completada | ✓ | ✓ | | |
| cancelar_ultima_cita | ✓ | | ✓ | |
| ver_mi_proxima_cita | | | ✓ | |
| ver_mi_historial | | | ✓ | |
| publicar_instagram (router) | (vía router, sin declararse) | | | |

---

## Validaciones implementadas (transversales)

- **DIAS_OPERACION** — `consultar_disponibilidad` y `reservar_cita` rechazan días no listados.
- **Ventana de reserva** — `RESERVA_ANTICIPACION_MIN_DIAS` y `RESERVA_VENTANA_MAX_DIAS` en `consultar_disponibilidad` y `reservar_cita`.
- **Slot alineado** — `reservar_cita` rechaza horas no múltiplo de `SLOT_MINUTOS`.
- **Bloque dentro del horario** — fin del combo ≤ `HORARIO_CIERRE`.
- **Conflicto agenda** — `reservar_cita` consulta busy via Calendar y rechaza si algún slot del bloque está ocupado.
- **Clienta única cita futura** — `reservar_cita` bloquea reservar en otra fecha si hay cita activa futura (mismo día sí permite combo).
- **Single-stylist default** — `consultar_disponibilidad` y `reservar_cita` autoasignan si solo hay 1 activa con `calendar_id`.
- **Anti-impersonación** — system prompt CLIENTA y NO_REGISTRADA rechazan auto-elevación de rol.
- **Idempotencia inscripción** — agente NO_REGISTRADA chequea telefono en INSCRIPCIONES antes de append.
- **Forma de pago whitelist** — `marcar_completada` exige enum `efectivo/transferencia`.
- **Autorización por estilista** — `marcar_completada` solo cierra cita propia (excepto rol DUEÑA).
- **No completar cita ya completada/cancelada** — `marcar_completada`.
- **Reset histórico** — palabras clave `reiniciar/cancelar/reset/menu/empezar de nuevo` borran `hist_{telefono}.json`.
- **Post-filter chilenizar** — cada agente aplica regex sobre el output del LLM antes de devolver `respuesta_texto` (defensa anti voseo argentino).

---

## Inconsistencias detectadas

1. **DUEÑA no declara `publicar_instagram` en tools[]**, pero el `Switch acción` tiene la rama y el system prompt menciona "publicar en Instagram" como NO programado. El handler existe y reenvía a WF08. → la única forma de invocarlo hoy parece ser por imagen entrante con caption, pero ningún agente actualmente clasifica imágenes a `accion=publicar_instagram`. Memoria persistente menciona "WF08 IG scaffold pendiente OAuth" — probablemente quedó truncada la tool.
2. **DUEÑA prompt menciona como tool `cancelar_ultima_cita` con param `clienta_telefono`** y la tool existe, pero el listado de reglas dice "cancelar la última cita reservada de una clienta" — sin embargo el handler también permite cancelar la propia si la rol es CLIENTA. Comportamiento doble que conviene testear explícitamente.
3. **`reservar_cita` desde CLIENTA tiene `servicio_id` opcional** (required: `fecha,hora,estilista_id`). Si el LLM no pasa servicio, el handler responde "necesito fecha, hora, servicio(s) y estilista". Inconsistencia entre schema del tool y validación del handler.
4. **`marcar_completada` schema DUEÑA pide `monto` pero el handler usa `precio_final` o `monto_arg` según provea el LLM** — `monto` está como required en el schema pero se usa como fallback de precio. La tool del agente ESTILISTA pide `precio_final` no `monto`. Misma acción, schemas distintos por agente.
5. **`ver_mi_historial` y `ver_mi_proxima_cita`** ambos se conectan al **mismo handler** `Handler ver_mis` desde `Switch acción` (dos ramas distintas con la misma destino), con la decisión interna por `j.accion`. El JSON de connections de hecho lista la rama dos veces. Funciona pero es frágil.
6. **`registrar_gasto` schema** declara `monto` y `descripcion` como required, pero el handler también valida `categoria` como obligatoria — el LLM puede no pasarla.
7. **El system prompt CLIENTA dice "Si la clienta dice 'cancelá mi cita' cancela la próxima"** pero el tool no recibe args de cuál cancelar — usa `usuario.id`. Si CLIENTA tiene >1 cita futura, no hay desambiguación implementada (el prompt promete pedir aclaración pero la tool ya cancela la primera).
8. **handler `reservar_cita` lee AGENDA hasta `R` (col 18 = `recordatorio_24h_enviado`)** mientras que `marcar_completada` lee hasta `S` (col 19 = `recordatorio_2h_enviado`). Inconsistencia leve.
9. **`bloquear_horario` y `cancelar_ultima_cita` leen `AGENDA!A1:R`** pero `reservar_cita` escribe 18 columnas (incluyendo `gcal_event_id` en col 18 = `R`), por lo que pierden la última columna en `cancelar_ultima_cita` al construir el objeto cita — `gcal_event_id` puede salir vacío y romper el delete del evento. Verificar qué columna real ocupa `gcal_event_id` en el sheet vs schema teórico.
