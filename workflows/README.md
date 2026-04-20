# Workflows n8n — SalónOS

Exports sanitizados de los workflows del sistema. Importables en n8n 1.91+ vía **Workflows → Import from File**.

## Orden de build

| ID | Nombre | Estado | Propósito |
|---|---|---|---|
| WF01 | Entrypoint WABA | ✅ Sesión 2, refactor Sesión 3 | Solo recibe webhook Meta (verify + msg), parsea payload, forwardea a WF02 |
| WF02 | Router de Roles (Camila) | ✅ Sesión 7 | DUEÑA + ESTILISTA + CLIENTA activos (10 tools total). NO_REGISTRADA sigue stub |
| WF04 | Recordatorios de cita | ✅ Sesión 8 | Scheduler 30 min → templates WABA 24h/2h antes |
| WF10 | Error Handler | ✅ Sesión 10 | Error Trigger → ERRORES_LOG + WA a soporte técnico |
| WF11 | Vuelve Pronto (retención) | ✅ Sesión 9 | Diario 10:00, cruza ultima_visita × frecuencia_sugerida_dias |
| WF15 | Métricas diarias | ✅ Sesión 10 | Diario 23:50, snapshot a METRICAS_USO |
| WF08 | Instagram (captions + publish) | ⏳ futuro | Foto estilista → caption IA → publica feed + estado WA |
| WF05 | Verificación de gastos Vision | ⏳ futuro | Foto de boleta → Vision → auto-completar registrar_gasto |
| WF12 | Renovación tokens Meta/IG | ⏳ futuro | Alerta si WABA/IG token < 10 días de expirar |
| WF03 | Agenda (disponibilidad + reservas) | ⏳ | Motor conversacional de reserva |
| WF04 | Recordatorios de cita | ⏳ | Scheduler 24h/2h antes |
| WF05 | Verificación de pago con Vision | ⏳ | Comprobantes de transferencia |
| WF06 | Flujo de caja | ⏳ | Saldo + reportes |
| WF07 | Reprogramación masiva | ⏳ | Estilista cambia su agenda → notifica a clientas |
| WF08 | Publicaciones Instagram | ⏳ | Foto estilista → captions IA → publish |
| WF10 | Error Handler | ⏳ | Schedule 15 min, alerta a SOPORTE_TECNICO_WHATSAPP |
| WF11 | Vuelve Pronto (retención) | ⏳ | Scheduler diario, días desde última visita |
| WF12 | Renovación token Meta | ⏳ | Alerta si token WABA/IG < 10 días |
| WF15 | Métricas diarias | ⏳ | 23:50 — escribe METRICAS_USO |

## Importar WF01 + WF02 en n8n (Sesión 3)

1. Setear todas las env vars del servicio n8n (ver `credenciales.md.example`).
2. Reiniciar el servicio n8n **completo** tras setear envs (gotcha #1).
3. UI n8n: Workflows → Import from File → importar **primero `WF02_router_roles.json`**, después `WF01_entrypoint_waba.json`. Activar ambos.
4. Abrir el nodo "Webhook GET /whatsapp" de WF01 → copiar la Production URL.
5. Meta → App → WhatsApp → Configuration → Webhook: pegar URL + `WABA_VERIFY_TOKEN` → Verify and save.
6. Suscribir el webhook a `messages`.
7. Poblar al menos 1 fila en `ESTILISTAS` (la dueña con `rol=dueña`) y 1 fila en `CLIENTAS` para testear la clasificación.
8. Smoke test:
   - Desde el número de la dueña → Camila debe responder el stub DUEÑA.
   - Desde un número de estilista → stub ESTILISTA.
   - Desde un número registrado como clienta → stub CLIENTA.
   - Desde un número random → stub NO_REGISTRADA con el `MENSAJE_BIENVENIDA` de CONFIGURACION.

## Pre-requisitos para que WF01 funcione

- Env vars seteadas: `WABA_PHONE_NUMBER_ID`, `WABA_ACCESS_TOKEN`, `WABA_VERIFY_TOKEN`, `GOOGLE_SERVICE_ACCOUNT_EMAIL`, `GOOGLE_PRIVATE_KEY`, `GOOGLE_SPREADSHEET_ID`.
- `NODE_FUNCTION_ALLOW_BUILTIN=crypto,fs,path` (gotcha #4).
- Spreadsheet con hoja `CONFIGURACION` poblada (al menos `SALON_NOMBRE` y `ASISTENTE_NOMBRE`).
- Chip WABA registrado y webhook configurado en Meta.

## Troubleshooting

**Meta rechaza la verificación del webhook (403)** → el valor de `WABA_VERIFY_TOKEN` en n8n debe coincidir exactamente con el que pegás en Meta. Sin espacios, sin comillas, case-sensitive.

**El workflow se ejecuta pero no llega respuesta al WhatsApp** → revisar execution de n8n, probablemente el HTTP Request a Graph devolvió 401 (token expirado) o 400 (número no está en formato `56...` sin `+`).

**Code node falla con `Cannot find module 'crypto'`** → falta `NODE_FUNCTION_ALLOW_BUILTIN=crypto,fs,path` en el servicio n8n. Setear y reiniciar el contenedor completo.

**JWT falla con "invalid_grant"** → gotcha #2: la clave privada tiene newlines reales en vez de `\n` literales. Recargar `GOOGLE_PRIVATE_KEY` manteniendo `\n` como 2 caracteres literales en el env.

**Agente CLIENTA responde "tuve un problema conectándome"** → `OPENAI_API_KEY` vacío, inválido, o sin crédito. Ver execution → nodo "Agente CLIENTA (OpenAI)" → output del HTTP Request.

**`consultar_disponibilidad` devuelve "no tengo disponibilidad" siempre** → revisar: (a) hoja AGENDA tiene los headers correctos en A1:S1; (b) el `estilista_id` de SERVICIOS coincide con el `id` de ESTILISTAS; (c) `dias_laborales` de la estilista y `DIAS_OPERACION` de CONFIGURACIÓN coinciden con el día consultado (formato `lu,ma,mi,ju,vi,sa`).

**OpenAI llama una tool inexistente** → ruta `Acción desconocida` del Switch acción. Aparece en execution. Normalmente indica que el modelo alucinó un tool name; revisar que `tools[]` del system prompt esté bien formado.
