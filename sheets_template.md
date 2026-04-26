# Schema del Google Spreadsheet — SalónOS

Estructura de la planilla única que el salón usa como source of truth. Pensada para que **todo dato del negocio viva acá** y ningún valor específico quede en el código.

## Cómo crear la planilla para un salón nuevo

1. Google Drive → Nuevo → Google Sheets → nombre sugerido: `SalónOS — <nombre del salón>`.
2. Crear las 10 hojas listadas abajo, **exactamente con estos nombres** (mayúsculas, sin tildes).
3. Fila 1 de cada hoja = encabezados exactos listados abajo.
4. Compartir la planilla con el email del Service Account (`*.iam.gserviceaccount.com`) como **Editor**.
5. Copiar el ID de la planilla (parte de la URL entre `/d/` y `/edit`) a la env var `GOOGLE_SPREADSHEET_ID`.

**Nombres de hojas (sin tildes, mayúsculas):**
`CONFIGURACION`, `CLIENTAS`, `ESTILISTAS`, `SERVICIOS`, `AGENDA`, `GASTOS`, `PAGOS`, `INSCRIPCIONES`, `METRICAS_USO`, `ERRORES_LOG`.

---

## 1. CONFIGURACION — pares clave/valor

La hoja más importante. **Toda parametrización del salón vive aquí.** Si un valor está en el código, es un bug.

| Columna | Tipo | Descripción |
|---|---|---|
| `parametro` | string | Nombre del parámetro (MAYÚSCULAS, snake_case) |
| `valor` | string | Valor |
| `descripcion` | string | Para qué sirve (opcional, ayuda a la dueña) |

Filas mínimas a poblar en el piloto:

| parametro | valor (piloto) |
|---|---|
| `SALON_NOMBRE` | Estilo y Color |
| `ASISTENTE_NOMBRE` | Camila |
| `SALON_DIRECCION` | (por confirmar) |
| `SALON_TELEFONO` | (chip WABA) |
| `DIAS_OPERACION` | `lu,ma,mi,ju,vi,sa` |
| `HORARIO_APERTURA` | `09:00` |
| `HORARIO_CIERRE` | `18:00` |
| `SLOT_MINUTOS` | `30` |
| `RESERVA_ANTICIPACION_MIN_DIAS` | `2` |
| `RESERVA_VENTANA_MAX_DIAS` | `28` |
| `RECORDATORIOS_ACTIVOS` | `true` |
| `RECORDATORIO_CITA_HORAS_PREVIAS` | `24,2` |
| `VUELVE_PRONTO_ACTIVO` | `true` |
| `INSTAGRAM_HANDLE` | (por confirmar) |
| `DIRECTORIO_WHATSAPP` | (igual a SALON_TELEFONO o derivado) |
| `MENSAJE_BIENVENIDA` | Copy que Camila usa con clientas no registradas |
| `TEXTO_DESPEDIDA` | Firma de cierre estándar |

---

## 2. CLIENTAS

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | string (uuid corto) | ID interno |
| `nombre` | string | Nombre completo |
| `telefono` | string | Formato internacional `56912345678` |
| `email` | string | Opcional |
| `fecha_registro` | date `YYYY-MM-DD` | Cuando se creó la ficha |
| `ultima_visita` | date `YYYY-MM-DD` | Actualiza al marcar cita completada |
| `ultima_estilista_id` | string | FK a ESTILISTAS — para sugerir estilista habitual |
| `preferencias` | string | Texto libre (color, tipo corte, productos, alergias) |
| `notas` | string | Texto libre (uso interno) |
| `tags` | string | CSV — `vip,nueva,mensual` |
| `vuelve_pronto_ultimo_envio` | date | Para no spammear recordatorios de retención |

---

## 3. ESTILISTAS

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | string | ID interno |
| `nombre` | string | Nombre |
| `telefono` | string | Para notificaciones al staff |
| `rol` | string | `peluquera` / `masajista` / `manicurista` (libre) |
| `especialidades` | string | CSV — `corte,color,mechas` |
| `comision_porcentaje` | number | % sobre cada servicio completado |
| `horario_apertura` | time `HH:MM` | Override del horario del salón si aplica (opcional) |
| `horario_cierre` | time `HH:MM` | Override (opcional) |
| `dias_laborales` | string | CSV `lu,ma,mi,ju,vi,sa` — override del salón si aplica |
| `banco` | string | Nombre del banco (ej: `Banco Estado`, `Santander`) |
| `tipo_cuenta` | string | `vista` / `corriente` / `ahorro` / `rut` |
| `numero_cuenta` | string | Número de cuenta |
| `rut_titular` | string | RUT con guión (`12345678-9`) |
| `nombre_titular` | string | Nombre completo del titular de la cuenta |
| `activo` | bool | `true`/`false` — para pausar sin borrar |
| `calendar_id` | string | **Obligatorio.** ID del Google Calendar de la estilista, formato `xxxxx@group.calendar.google.com`. Obtener desde Configuración del calendario → Integrar calendario → ID del calendario. **Sin esta columna llena, la estilista queda invisible para el sistema de agenda** (consultar_disponibilidad y reservar_cita la filtran fuera). El SA debe tener permiso de escritura sobre el calendario. |

**Datos bancarios por estilista:** cada estilista cobra directo en su cuenta, no existe cuenta "del salón". Carla (dueña) usa su cuenta personal como estilista más. El bot **debe forzar la elección de estilista antes de mostrar datos de pago** — nunca hay un fallback a "cuenta genérica del salón".

**Piloto:** 4 filas (3 peluqueras + 1 masajista/manicurista). Nombres, teléfonos y datos bancarios por confirmar con la dueña.

---

## 4. SERVICIOS

Una sola hoja. Cada servicio está atado a una estilista (por eso `estilista_id`). Una misma clase de servicio ("corte mujer") puede existir con distinta duración/precio para distintas estilistas.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | string | ID interno |
| `nombre` | string | Ej: `Corte mujer`, `Tintura pelo largo`, `Manicure completo` |
| `estilista_id` | string | FK a ESTILISTAS — quién lo ofrece |
| `duracion_min` | number | Múltiplo de `SLOT_MINUTOS` (30) — ej: 30, 60, 90, 180 |
| `precio` | number | CLP |
| `frecuencia_sugerida_dias` | number | Para recordatorio "vuelve pronto" — ej: corte=45, tintura=30 |
| `categoria` | string | `pelo` / `uñas` / `masaje` — para agrupar en reportes |
| `activo` | bool | `true`/`false` |

---

## 5. AGENDA

La hoja con más escrituras. Cada fila = una cita. Es también el **histórico completo de trabajos** por clienta (filtrando por `clienta_id` + `estado=completada`).

**Schema real vigente (18 columnas A–R, escrito por `Handler reservar_cita` y `Handler bloquear_horario`):**

| Col | Header (fila 1) | Tipo | Descripción |
|---|---|---|---|
| A | `id` | string | ID interno |
| B | `fecha` | date `YYYY-MM-DD` | Día de la cita |
| C | `hora_inicio` | time `HH:MM` | Alineada a slot |
| D | `hora_fin` | time `HH:MM` | Calculada = inicio + duración_servicio |
| E | `clienta_id` | string | FK CLIENTAS (o `BLOQUEO`) |
| F | `servicio_id` | string | FK SERVICIOS (vacío en bloqueos) |
| G | `estilista_id` | string | FK ESTILISTAS |
| H | `estado` | enum | `reservada` / `confirmada` / `completada` / `cancelada` / `no_show` / `reprogramacion_pendiente` / `bloqueo` |
| I | `precio_final` | number | Puede diferir del precio del servicio |
| J | `forma_pago` | enum | `transferencia` / `efectivo` / `pendiente` |
| K | `comprobante_url` | string | Si fue transferencia |
| L | `recordatorio_24h_enviado` | bool | Para idempotencia del scheduler |
| M | `created_at` | datetime | Timestamp del agendamiento |
| N | `canal_reserva` | enum | `whatsapp` / `dueña_manual` / `estilista_manual` |
| O | `notas` | string | Texto libre. **Hasta Fix 1.2 esta col se sobreescribía con `bundle_id` o `motivo`; tras Fix 1.2 vuelve a ser libre.** |
| P | `recordatorio_2h_enviado` | bool | |
| Q | `no_show` | bool | |
| R | `gcal_event_id` | string | ID del evento en Google Calendar (necesario para borrar al cancelar). |

**Tras Fix 1.2 se agregan dos columnas adicionales (rango efectivo A–U):**

| Col | Header | Descripción |
|---|---|---|
| S | (libre) | Reservado para uso futuro. |
| T | `bundle_id` | Sufijo de 5 chars cuando una reserva incluye combo multi-servicio. Vacío en citas simples. |
| U | `motivo_bloqueo` | Texto libre del motivo cuando `estado=bloqueo`. |

Nota: las lecturas de WF02 usan los headers de fila 1 para indexar (no posiciones fijas), así que renombrar un header rompe handlers. Cualquier expansión futura debe **agregar al final**, no insertar en medio.

**Bloqueos de agenda** (la estilista marca un día/rango como no disponible) también van en esta hoja con `clienta_id=BLOQUEO` y `estado=bloqueo`. Simplifica el motor de disponibilidad.

---

## 6. GASTOS

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | string | ID interno |
| `fecha` | date | |
| `categoria` | string | `insumos` / `servicios_básicos` / `arriendo` / `otros` |
| `monto` | number | CLP |
| `descripcion` | string | Ej: "Tintura Wella rubio 7" |
| `comprobante_url` | string | Foto de la boleta (Drive) |
| `comprobante_ocr` | string | Texto extraído por Vision |
| `registrado_por` | string | ID de estilista o DUEÑA |
| `registrado_en` | datetime | Timestamp |

---

## 7. PAGOS

Ingresos, con trazabilidad por cita. Alimenta el saldo de caja junto con GASTOS.

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | string | ID interno |
| `fecha` | date | Día del cobro |
| `cita_id` | string | FK AGENDA (nullable si es pago suelto) |
| `clienta_id` | string | FK CLIENTAS |
| `estilista_id` | string | FK ESTILISTAS |
| `monto` | number | CLP |
| `forma_pago` | enum | `transferencia` / `efectivo` |
| `comprobante_url` | string | Si transferencia |
| `comprobante_verificado` | bool | |
| `comision_calculada` | number | `monto * comision_porcentaje / 100` |
| `registrado_en` | datetime | |

---

## 8. INSCRIPCIONES

Clientas nuevas que escriben por primera vez y todavía no están en CLIENTAS. Queda como buffer para que la dueña confirme antes de migrar a la ficha definitiva.

| Columna | Tipo | Descripción |
|---|---|---|
| `telefono` | string | |
| `nombre` | string | Lo que declara en el primer mensaje |
| `fecha_primer_contacto` | datetime | |
| `servicio_interes` | string | Lo que pidió |
| `estado` | enum | `pendiente_confirmar` / `aceptada` / `rechazada` |
| `notas` | string | |

---

## 9. METRICAS_USO

Tracking interno. Se escribe desde WF15 (schedule nocturno).

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | date | |
| `ejecuciones_n8n` | number | |
| `mensajes_wa_entrantes` | number | |
| `mensajes_wa_salientes` | number | |
| `reservas_creadas` | number | |
| `reservas_canceladas` | number | |
| `citas_completadas` | number | |
| `ingresos_dia` | number | |
| `gastos_dia` | number | |
| `tokens_openai` | number | |
| `llamadas_ideogram` | number | |
| `posts_instagram` | number | |
| `costo_estimado_usd` | number | |

---

## 10. ERRORES_LOG

Alimentada por WF10 (Error Handler, schedule cada 15 min).

| Columna | Tipo | Descripción |
|---|---|---|
| `timestamp` | datetime | |
| `workflow_id` | string | |
| `workflow_name` | string | |
| `node_name` | string | Dónde falló |
| `mensaje_error` | string | |
| `ejecucion_url` | string | Link al execution en n8n |
| `notificado_a_soporte` | bool | |

---

## Reglas de integridad

- **Todos los IDs** son generados server-side (uuid corto) antes de escribir, nunca autoincrement confiando en Sheets.
- **Las fechas** siempre en formato ISO `YYYY-MM-DD`, las horas `HH:MM`, los datetime `YYYY-MM-DD HH:MM:SS`.
- **Los booleanos** como strings `true` / `false` en minúsculas (Sheets no tiene tipo bool real).
- **Los montos** en CLP enteros, sin separadores ni decimales.
- **Soft delete:** nada se borra físicamente. Si una clienta pide "borrarme", flag en `notas` + `tags=eliminada` y filtrado desde las queries.
