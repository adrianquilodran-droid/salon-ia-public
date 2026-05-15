# App Review Meta — App "Peluqueria Elizabeth" (`24998928609805052`)

**Estado al 2026-05-12**: la app está en modo Desarrollo. Solo admins y testers pueden interactuar con el bot. Para que clientas externas le escriban hace falta App Review + publicación.

## Checklist previo a someter

| Requisito | Estado | Acción |
|---|---|---|
| URL política de privacidad | ✅ Configurada: `https://optimiqai.com/privacy` | Verificar que vuelve a servir (hoy 404 — sitio caído o cambio de config) |
| URL términos de servicio | ✅ Configurada: `https://optimiqai.com/terms` | Idem |
| URL eliminación de datos | ❌ Vacía en config Meta | Deployar `C:/Pagina_web/data-deletion.html` a `https://optimiqai.com/data-deletion` y agregar URL en app |
| Ícono 1024×1024 | ❌ No subido | Pendiente — Adrián tiene logo OptimIQ AI/Salon, escalar a 1024×1024 PNG |
| Correo de contacto | ✅ `contacto@optimiqai.com` | — |
| Categoría | ✅ Utilidad y productividad | — |
| Verificación dominio (`facebook-domain-verification`) | ✅ Estaba en sitio antes | Confirmar tras restaurar el sitio |
| Business Verification del WABA owner | ⚠️ Owner es portfolio "Club Voleibol Concepcion" (de Adrián). Verificado para voleibol, no para salón | Decisión: someter App Review bajo Voleibol (rápido) o migrar primero WABA a portfolio Estilo y Color (lento, requiere docs legales de Elizabeth) |

## Permisos que solicita la app

| Permiso | Justificación a usar en review |
|---|---|
| `whatsapp_business_messaging` | "La app envía mensajes transaccionales (confirmaciones de cita, recordatorios 24h/2h, alertas de reprogramación) y mantiene conversaciones de sesión con clientas que escribieron primero al número del salón. No se envía marketing fuera de las plantillas aprobadas." |
| `whatsapp_business_management` | "La app consulta plantillas aprobadas y métricas básicas del número del salón para health-check del bot. No modifica plantillas en runtime ni hace operaciones administrativas no consentidas." |
| `business_management` | "Solo se usa para emitir y refrescar tokens de System User permanentes durante el setup inicial y para suscribir el webhook a eventos `messages`. No se gestionan otros assets del Business." |

## Justificación de uso general (texto base para el formulario)

> OptimIQ AI desarrolla **SalónOS**, un asistente virtual en WhatsApp para peluquerías y salones de belleza en Chile. El piloto en producción se llama **"Camila"** y opera el salón **Estilo y Color** (Concepción) sobre el número `+56977792934`. La asistente atiende a tres roles claramente identificados:
>
> - **Dueña / estilistas**: gestionan su agenda, marcan servicios completados, registran caja y reciben avisos operativos.
> - **Clientas registradas**: reservan, modifican y cancelan citas, reciben recordatorios 24h y 2h antes (plantillas aprobadas) y envían comprobantes de pago.
> - **Personas que escriben por primera vez**: reciben un mensaje de bienvenida y se las invita a registrarse para reservar.
>
> El bot funciona **sólo en respuesta a mensajes iniciados por la persona** (conversaciones de sesión 24h) o vía plantillas previamente aprobadas (recordatorios y reprogramaciones). No hay envíos masivos de marketing ni listas de difusión.
>
> La plataforma está construida sobre n8n + PostgreSQL + Google Sheets y se hospeda en un VPS propio (Contabo, Chile-latency-friendly). Los datos personales de clientas se almacenan en la cuenta de Google del propio negocio cliente; OptimIQ AI actúa como encargado del tratamiento. La política de privacidad y el procedimiento de eliminación de datos están publicados en optimiqai.com/privacy y optimiqai.com/data-deletion.
>
> **Caso de uso reproducible para los revisores de Meta**:
> 1. Enviar "hola" al `+56977792934` → la asistente responde presentándose y pidiendo nombre si no estás registrada.
> 2. Pedir "quiero hora para corte el viernes a las 15" → la asistente consulta disponibilidad y propone slot.
> 3. Confirmar → cita queda agendada y se envía confirmación.
>
> Toda la lógica conversacional es operada por DeepSeek v4 (tool calling), y los recordatorios usan exclusivamente las 4 plantillas UTILITY/MARKETING aprobadas: `recordatorio_cita_24h`, `recordatorio_cita_2h`, `vuelve_pronto`, `reprogramacion_cita`.

## Riesgo conocido a declarar (opcional pero recomendado)

La cuenta personal Meta del operador (Adrián Quilodrán) tiene una restricción activa desde 26-abr-2026 (citada como "automation abuse" tras un episodio aislado durante QA en abril: ~35 envíos reales no intencionados por un bug de gate DRY_RUN, ya corregido). Plazo para solicitar revisión: ~22-oct-2026.

Si Meta detecta esto durante el review y rechaza por ese motivo, el plan es:
1. Solicitar revisión del flag personal con la justificación documentada (caso de uso legítimo, bug ya parchado, sin reincidencias).
2. Esperar resolución.
3. Re-someter App Review.

## Orden recomendado de ejecución

1. **Restaurar sitio optimiqai.com** (verificar por qué `/privacy` y `/terms` dan 404 hoy — quizás cambio nginx).
2. **Deployar data-deletion.html** a `/data-deletion` y enlazar en footer del sitio.
3. **Subir ícono 1024×1024** en la configuración básica de la app.
4. **Completar URL eliminación de datos** en la app: `https://optimiqai.com/data-deletion`.
5. **Decidir owner para review**: dejarlo en portfolio Voleibol (más rápido) o migrar antes a Estilo y Color (más limpio, requiere docs Elizabeth).
6. **Someter App Review** con los textos de este documento.
7. Esperar resolución Meta (1-3 días típicamente).
