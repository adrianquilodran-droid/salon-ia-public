# Feature pendiente — Publicación en Instagram (publicar_instagram)

## Estado actual

- WF08 (`workflows/WF08_publicar_instagram.json`) tiene scaffold con OAuth + Cloudinary signed upload listos.
- En WF02 la rama `Switch acción → publicar_instagram` permanece **conectada** al `Handler publicar_instagram`, pero el handler **devuelve siempre** un mensaje fijo:
  > "La publicación en Instagram aún no está activa en el MVP. Por ahora podés publicar manualmente desde la app."
- El flujo OAuth/upload/captions **NO se ejecuta** desde el handler — el código actual no invoca a WF08.
- La tool `publicar_instagram` sigue declarada en el agente DUEÑA para que Camila reconozca la intención y responda con el mensaje informativo en lugar de "no entiendo".

## Alcance pendiente para activar

1. Recibir imagen del WhatsApp inbound (handler de media en WF01 → pasar `waba_media_id` al router).
2. Generar **3 captions** con IA (LLM con prompt del salón + servicio + nombre clienta).
3. Mostrar las 3 opciones a la dueña por WhatsApp con botones (Camila A / B / C / regenerar / cancelar).
4. Una vez la dueña elige, publicar en paralelo:
   - Instagram Feed (graph.instagram.com `/me/media` + `/me/media_publish`).
   - Facebook Page (cross-post).
   - WhatsApp Status (estado).
   - Instagram Stories.
5. Confirmar a la dueña con el link al post publicado.

## Dependencias

- **OAuth Instagram Business Login** completo (token de larga duración almacenado, refresco automático). Hoy WF08 tiene scaffold pero falta el flujo de re-auth.
- **Cloudinary signed upload** — ya implementado en WF08, reutilizable.
- **Ideogram v3** (opcional) para generar variaciones visuales/composiciones de la foto. Configurable: si la dueña sólo quiere foto real, se omite.
- LLM para captions: `OPENAI_MODEL_DEFAULT` ya disponible.

## Por qué se desactiva ahora

- OAuth IG Business Login bloqueado por **issue Meta** abierto (ver memoria `project_migracion_empresa.md`).
- El piloto QA del MVP cubre **agendamiento + caja**; IG no es bloqueante para esas pruebas.
- Mantener la rama enchufada con respuesta amistosa evita 500s y permite que Camila reconozca la intención.

## Cuándo reactivar

Cuando Meta destrabe el issue de Business Verification y el OAuth de IG Business Login esté operativo end-to-end (`/me?fields=id,username` retornando datos del salón). Reabrir este issue para implementar puntos 1–5.
