# Datos del piloto "Estilo y Color" — listos para pegar en el Sheet

Contenido ficticio generado para desarrollo. Cuando el salón real entre en producción, reemplazar por datos reales editando directamente las hojas.

**Teléfono real del implementador: +56990921299** → asignado a la DUEÑA (Carla) por default. Cuando quieras testear los roles ESTILISTA o CLIENTA, edita la celda `telefono` correspondiente reemplazando el placeholder por tu número real, y restaurá el placeholder cuando termines.

---

## Hoja CONFIGURACION

Headers (fila 1): `parametro | valor | descripcion`

Pegá estas filas desde A2:

```
SALON_NOMBRE	Estilo y Color	Nombre comercial
ASISTENTE_NOMBRE	Camila	Nombre del bot
SALON_DIRECCION	Av. O'Higgins 1234, local 5, Concepción	Dirección física
SALON_TELEFONO	+56999351493	Teléfono público del salón (chip WABA)
DIAS_OPERACION	lu,ma,mi,ju,vi,sa	Días que opera el salón
HORARIO_APERTURA	09:00	Horario apertura salón
HORARIO_CIERRE	18:00	Horario cierre salón
SLOT_MINUTOS	30	Granularidad de slots de agenda
RESERVA_ANTICIPACION_MIN_DIAS	2	Reserva mínima con N días de anticipación
RESERVA_VENTANA_MAX_DIAS	28	Reserva máxima hasta N días adelante
RECORDATORIOS_ACTIVOS	true	Kill-switch maestro de recordatorios
RECORDATORIO_CITA_HORAS_PREVIAS	24,2	Horas antes a enviar recordatorio
VUELVE_PRONTO_ACTIVO	true	Kill-switch de retención
INSTAGRAM_HANDLE	peluqueriaestiloycolor	Handle IG (sin @)
DIRECTORIO_WHATSAPP	+56999351493	Teléfono público del bot
SOPORTE_TECNICO_WHATSAPP	+56990921299	Alertas de error (implementador)
MENSAJE_BIENVENIDA	¡Hola! Soy Camila, la asistente virtual de Estilo y Color. Todavía no te tengo registrada. Contame tu nombre completo y qué servicio te gustaría reservar para armarte tu ficha.	Mensaje para clientas no registradas
```

---

## Hoja ESTILISTAS

Headers (fila 1): `id | nombre | telefono | rol | especialidades | comision_porcentaje | horario_apertura | horario_cierre | dias_laborales | banco | tipo_cuenta | numero_cuenta | rut_titular | nombre_titular | activo`

```
e001	Carla Ramírez	+56990921299	dueña	corte,color,mechas,tratamiento	0	09:00	18:00	lu,ma,mi,ju,vi,sa					true
e002	Valentina Muñoz	+56912345002	peluquera	corte,color,peinado	45	09:00	18:00	lu,ma,mi,ju,vi,sa					true
e003	Javiera Torres	+56912345003	peluquera	corte,peinado	40	10:00	18:00	ma,mi,ju,vi,sa					true
e004	Daniela Contreras	+56912345004	masajista	masajes,manicure,pedicure	50	09:00	17:00	lu,ma,mi,ju,vi					true
```

Notas:
- **Carla es dueña**. Se le deja `comision_porcentaje=0` porque al ser la dueña todos los ingresos de sus servicios le quedan al salón (ella misma). El cálculo de comisión en `marcar_completada` = 0 para ella.
- **Javiera empieza 10am** y no trabaja lunes → horario/días override.
- **Daniela** no trabaja sábado y cierra 17:00.
- **Datos bancarios por estilista** (columnas `banco`, `tipo_cuenta`, `numero_cuenta`, `rut_titular`, `nombre_titular`): cada una cobra directo en su cuenta. No existe cuenta "del salón". La dueña Carla también cobra con su cuenta personal cuando atiende. Valores vacíos en el seed — los completa Carla antes del go-live.

---

## Hoja SERVICIOS

Headers (fila 1): `id | nombre | estilista_id | duracion_min | precio | frecuencia_sugerida_dias | categoria | activo`

```
s001	Corte mujer	e001	60	15000	45	pelo	true
s002	Corte hombre	e001	30	8000	30	pelo	true
s003	Tintura pelo corto	e001	90	25000	45	pelo	true
s004	Tintura pelo largo	e001	180	40000	45	pelo	true
s005	Mechas	e001	150	45000	60	pelo	true
s006	Peinado evento	e001	60	12000	90	pelo	true
s007	Tratamiento capilar	e001	90	20000	30	pelo	true
s008	Corte mujer	e002	60	15000	45	pelo	true
s009	Corte hombre	e002	30	8000	30	pelo	true
s010	Tintura pelo corto	e002	90	25000	45	pelo	true
s011	Peinado evento	e002	60	12000	90	pelo	true
s012	Corte mujer	e003	60	13000	45	pelo	true
s013	Corte hombre	e003	30	7000	30	pelo	true
s014	Peinado evento	e003	60	10000	90	pelo	true
s015	Manicure	e004	45	10000	21	unas	true
s016	Pedicure	e004	60	12000	30	unas	true
s017	Masaje descontracturante	e004	60	25000	21	masaje	true
s018	Masaje facial	e004	45	18000	30	masaje	true
```

Notas:
- Precios típicos salón Concepción 2026 (ajustables).
- Javiera (junior) cobra un poquito menos que Carla/Valentina.
- Frecuencias sugeridas alimentan el workflow WF11 "vuelve pronto".

---

## Hoja CLIENTAS

Headers (fila 1): `id | nombre | telefono | email | fecha_registro | ultima_visita | ultima_estilista_id | preferencias | notas | tags | vuelve_pronto_ultimo_envio`

Fila de ejemplo para arrancar (opcional — podés dejarla vacía y las primeras clientas se registran vía el agente NO_REGISTRADA):

```
c001	María Paz González	+56987654321	mariapaz@example.cl	2026-04-20	2026-03-15	e001	Color rubio ceniza, sin queratina	Clienta habitual desde 2024	vip	
```

---

## Hojas que quedan vacías con solo los headers al arrancar

**AGENDA** (fila 1): `id | fecha | hora_inicio | hora_fin | clienta_id | servicio_id | estilista_id | estado | precio_final | forma_pago | comprobante_url | comprobante_verificado | reservado_en | canal_reserva | notas | recordatorio_24h_enviado | recordatorio_2h_enviado`

**GASTOS** (fila 1): `id | fecha | categoria | monto | descripcion | comprobante_url | comprobante_ocr | registrado_por | registrado_en`

**PAGOS** (fila 1): `id | fecha | cita_id | clienta_id | estilista_id | monto | forma_pago | comprobante_url | comprobante_verificado | comision_calculada | registrado_en`

**INSCRIPCIONES** (fila 1): `telefono | nombre | fecha_primer_contacto | servicio_interes | estado | notas`

**METRICAS_USO** (fila 1): `fecha | ejecuciones_n8n | mensajes_wa_entrantes | mensajes_wa_salientes | reservas_creadas | reservas_canceladas | citas_completadas | ingresos_dia | gastos_dia | tokens_openai | llamadas_ideogram | posts_instagram | costo_estimado_usd`

**ERRORES_LOG** (fila 1): `timestamp | workflow_id | workflow_name | node_name | mensaje_error | ejecucion_url | notificado_a_soporte`

---

## Resumen del bootstrap

- ✅ CONFIGURACION: 22 parámetros.
- ✅ ESTILISTAS: 4 perfiles (1 dueña, 2 peluqueras, 1 masajista).
- ✅ SERVICIOS: 18 servicios distribuidos entre las 4.
- ⚠️ CLIENTAS: 1 fila demo opcional.
- 🆕 AGENDA/GASTOS/PAGOS/INSCRIPCIONES/METRICAS_USO/ERRORES_LOG: vacías, solo headers.
