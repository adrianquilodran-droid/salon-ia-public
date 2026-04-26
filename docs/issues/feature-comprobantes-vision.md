# Feature pendiente — Verificación de comprobantes con Vision

## Estado actual

- En `PAGOS`, las columnas `comprobante_url` y `comprobante_verificado` **no se rellenan automáticamente** desde el bot.
- `Handler marcar_completada` con `forma_pago='transferencia'` ahora escribe `comprobante_verificado = 'pendiente_manual'` (literal) en `PAGOS`. La dueña verifica a mano y actualiza el flag en la hoja.
- Con `forma_pago='efectivo'` o `forma_pago='transbank'` no se toca el flag (el cobro es presencial, sin comprobante remoto que validar).
- `comprobante_url` queda vacío en todos los casos hasta que se implemente este feature.

## Alcance pendiente

1. WF01 (entrypoint WABA) ya recibe webhooks de mensajes con `type=image`. Falta extender el handler de media para:
   - Descargar la imagen vía `/v17.0/<media_id>` (token WABA).
   - Subirla a Cloudinary (signed upload, ya disponible) o a `/tmp` con TTL corto.
2. Pasar la URL al router (`comprobante_url` en el payload del WF02).
3. Llamar a OpenAI Vision (gpt-4o con `image_url`) con prompt instructivo:
   - Extraer monto, banco emisor, RUT/cuenta destinatario, fecha/hora.
   - Comparar contra los datos esperados de la estilista (`ESTILISTAS.banco`, `numero_cuenta`, `rut_titular`) y el monto de la cita (`precio_final`).
   - Tolerancia de **±100 CLP** en el monto (configurable: `COMPROBANTE_TOLERANCIA_CLP`).
4. Guardar:
   - `comprobante_url` = URL Cloudinary (o ID interno).
   - `comprobante_verificado` = `'true'` si todos los campos cuadran, `'false'` con motivo si no, `'pendiente_manual'` si Vision no pudo leer la imagen.
5. Notificar a la dueña por WhatsApp si `false` (con razón legible) o si Vision retorna baja confianza.

## Dependencias

- Webhook media WABA en WF01 (descarga vía Graph API con bearer token).
- OpenAI Vision: `gpt-4o` con `image_url` parameter — costo ~$0.01 por imagen, aceptable.
- Almacenamiento de la imagen: Cloudinary signed upload (ya implementado para WF08).
- Config `COMPROBANTE_TOLERANCIA_CLP` (default 100) en hoja `CONFIGURACION`.
- Datos bancarios por estilista en `ESTILISTAS` (ya existen).

## Mientras tanto (workaround actual)

- `marcar_completada` con `forma_pago='transferencia'` escribe `comprobante_verificado = 'pendiente_manual'`.
- La dueña recibe el comprobante por WhatsApp (manualmente, fuera del bot) y verifica a ojo.
- Cuando confirma, edita la fila de `PAGOS` y cambia el flag a `'true'` (o lo deja en `'false'` si rechaza).
- Las métricas (WF15) deben filtrar por `comprobante_verificado IN ('true','pendiente_manual')` para no perder ingresos en el reporte diario, y avisar a la dueña cuántos quedan pendientes.

## Cuándo implementar

Después del piloto inicial, cuando el volumen de transferencias justifique automatizar (>5/día). Por ahora la verificación manual es viable y reduce riesgo de falsos positivos del OCR.
