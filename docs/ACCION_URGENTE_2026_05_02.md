# 🚨 Acción urgente — 2026-05-02 (madrugada)

> Diagnóstico nocturno autónomo. Causa raíz identificada. Bot operará en cuanto regeneres la app Meta (10 min).

---

## TL;DR

**El bot Camila procesa internamente OK. NO está respondiendo a tus mensajes porque la app de Meta `4376993509213102` fue ELIMINADA**. Sin app válida, Meta no reenvía mensajes al webhook ni acepta envíos del bot. El access_token está muerto.

Para que el bot vuelva a responder, **vos necesitás crear una app nueva en Meta y reconectarla al WABA**. Es manual (~10 min). No lo puedo hacer yo (requiere UI de Meta + criterio humano + tu cuenta).

Mientras dormías, dejé **todo lo demás listo**: cuando regeneres el token, el bot funciona en 5 minutos.

---

## Causa raíz (evidencia)

Llamadas a Graph API con el token actual:

```
GET https://graph.facebook.com/v21.0/{phone_number_id}
HTTP 401: "Error validating application. Application has been deleted."

GET https://graph.facebook.com/v21.0/{waba_id}/subscribed_apps  
HTTP 401: "Application has been deleted."

GET /debug_token?input_token=<TOKEN>&access_token=<TOKEN>  
HTTP 400: "Application has been deleted."

POST /oauth/access_token (client_credentials con app_id+app_secret)  
HTTP 400: "Application has been deleted."
```

Confirmado al 100% por Meta: la app está borrada.

**Por qué pasó (probable):** efecto colateral del flag de "automation abuse" del 26-abr en tu cuenta personal — Meta hizo cleanup de apps asociadas. Alternativa: alguien la borró manualmente.

---

## Lo que dejé listo en código (commits + workflows en VPS)

### En git local (`C:\salon_ia`)
- ✅ Commit `d4d5404` — gate DRY_RUN per-request en WF01 + WF02
- ✅ Commit `c3586d3` — `_lote3_fix*.py` archivado en `applied_patches/`
- ✅ Commit `d1d7aac` — README + RUNBOOK_DEPLOY + PENDIENTES_META + ESTADO_FINAL_DIA
- 🆕 Pendiente de commit: cambio `Enviar WA ruidoso` (este script de madrugada)

### En el n8n VPS (importados ya)
- ✅ WF01 actualizado con gate per-request
- ✅ WF02 actualizado con gate per-request **+ Enviar WA ruidoso** (logs y persiste errores en `/tmp/state/wa_send_errors.jsonl` cuando WABA rechaza, antes los silenciaba con un `console.error` invisible — ¡eso es lo que ocultó este problema!)
- ⚠️ WF10 (Error Handler) — intenté activarlo, devolvió HTTP 400. Probablemente requiere config previa (credentials para escribir a la sheet ERRORES_LOG). **No lo necesitás para que el bot funcione**, pero conviene revisarlo después. Sigue **inactivo**.

### Backups
- `backups/pre_optimizacion_20260502_023049/` — snapshot pre-cambios.
- `backups/server_pre_deploy_20260502_031428/` — snapshot del estado del server n8n antes de mi import.

---

## Tu acción mañana — paso a paso

### Paso 1 — crear app nueva en Meta (5-10 min)

1. Abre: <https://developers.facebook.com/apps/>
2. Click **"Create app"** o **"Crear app"**.
3. **Use case:** elige **"Other"** → **"Next"**.
4. **Type:** elige **"Business"** → **"Next"**.
5. **App name:** `SalonOS Camila` (cualquier nombre claro).
6. **Contact email:** tu email.
7. **Business Account:** elige **"Club Voleibol"** (no "Adrián Quilodrán Consultoría" que está restringido).
8. **Click "Create app"** → te lleva al dashboard de la app nueva.

⚠️ Si Meta te bloquea diciendo "Tu cuenta tiene una restricción" → **no puedes crear apps**. En ese caso, salta al **Plan B** abajo.

### Paso 2 — agregar producto WhatsApp a la app

1. En el dashboard de la app, sección **"Add products"**.
2. **WhatsApp** → **"Set up"**.
3. Te pide elegir **Business Account** → elige **Club Voleibol**.
4. Te pide elegir **WABA** → elige **"Salon Estilo y Color"** (id `1511544280367467`).
5. **Continue**.

### Paso 3 — generar access token permanente (system user)

Opción A — **token temporal del developer (60 días)** (rápido):

1. En la app → **WhatsApp** → **API Setup**.
2. Copiar el **"Temporary access token"**. Sirve por 60 días.

Opción B — **token permanente (system user)** (recomendado largo plazo):

1. En **Business Manager** (`business.facebook.com`) → settings → **System users**.
2. Si ya hay uno (probablemente "salon_ia_bot" o similar), seleccionarlo. Si no, crear uno nuevo.
3. **Generate new token** → seleccionar la app nueva → permisos: `whatsapp_business_messaging`, `whatsapp_business_management`.
4. Token permanente. Copiar.

### Paso 4 — configurar webhook

1. En la app → **WhatsApp** → **Configuration** → **Webhooks**.
2. **Callback URL:** `https://n8n-salon-ia.80-241-209-32.nip.io/webhook/whatsapp`
3. **Verify token:** `salon-ia-verify-2026`
4. Click **"Verify and save"** → debería devolver OK (n8n responde el challenge).
5. **Webhook fields** → seleccionar **"messages"** → **Subscribe**.

### Paso 5 — actualizar el bot con el token nuevo

Mandame por Telegram al bot (`@panel_autonomo_adrian_bot`) los 3 valores nuevos:

```
APP_ID=<el numero del app nueva, ejemplo 123456789012345>
APP_SECRET=<la app secret>
ACCESS_TOKEN=<el token largo>
```

O escríbeme acá en Claude Code y yo:
1. Actualizo `salon_config.json` con los valores nuevos
2. Cambio las env vars `WABA_ACCESS_TOKEN`, `WABA_APP_ID`, `WABA_APP_SECRET` en Easypanel del container n8n
3. Stop+start del container (gotcha #1 de Easypanel)
4. Smoke test simulado (`_dry_run:true`) para confirmar end-to-end
5. Te aviso por Telegram → vos pruebas con tu WhatsApp y debería responder

**Tiempo total después del token:** ~5 minutos.

---

## Plan B — si Meta no te deja crear apps

Tu cuenta personal está restringida hasta ~22-oct-2026. Es posible (pero no seguro) que esa restricción te impida crear apps nuevas.

Si ese es el caso:

### Opción B1 — Crear app desde un socio o desde la cuenta de Elizabeth
- **Socio limpio:** alguien sin restricción Meta (pero no te recomiendo si tiene relación corporativa contigo, Meta cruza datos).
- **Cuenta Elizabeth:** **NO RECOMENDADO** — su cuenta está limpia, asociarla a un app que va a manejar el WABA del Business Voleibol bajo tu control puede contagiarle el flag.

### Opción B2 — Migrar a un BSP (360dialog) — el camino limpio
- **Tiempo:** 3-5 días para tener todo migrado.
- **Costo:** ~USD 19/mes plan base + USD 0.005-0.07 por mensaje.
- **Cero dependencia de tu cuenta Meta restringida.**
- **Cero riesgo Meta** (BSPs son canal oficial pre-aprobado).
- **Plan completo** en `docs/PENDIENTES_META.md`, sección "2a) Migrar a un BSP".

---

## Lo técnico que mejoré esta noche

### `Enviar WA` ahora es ruidoso
Antes el código era:
```js
} catch (e) { console.error('[Enviar WA] error:', e.message); }
```
**Esa era la causa real por la que NO TE DISTE CUENTA del problema durante días**. WABA rechazaba el envío y el código se tragaba el error sin tocar n8n UI ni la sheet `ERRORES_LOG`. La ejecución terminaba como SUCCESS aunque nadie recibiera mensaje.

Ahora:
- Loguea con `[Enviar WA] FAIL to=... status=... msg=...`
- Persiste a `/tmp/state/wa_send_errors.jsonl` para auditoría.
- Marca el item con `wa_send_error: true` para que `QA Trace` lo registre.

Cuando regeneres el token, si algo vuelve a fallar te enterás en segundos en vez de en días.

### Gate DRY_RUN per-request
En WF01 + WF02 (ya importado al VPS). Tests futuros del QA pueden inyectar `_dry_run:true` en el body del webhook sin tocar el env del container. **El bug que causó los 35 envíos del 26-abr no puede repetirse.**

---

## Próximos pasos sugeridos (después de tener el bot vivo)

1. Activar WF10 (Error Handler) — verificar que tenga las credentials para escribir a `ERRORES_LOG`.
2. Smoke real: vos escribís al chip → Camila responde → confirmar.
3. Mandar manual a Elizabeth (`Documentos cliente/manual_elizabeth.md`).
4. Solicitar revisión Meta del portfolio "Adrián Quilodrán Consultoría" (texto en `docs/PENDIENTES_META.md`).
5. Sprint 2 QA con DRY_RUN per-request seguro.

---

## Si algo sale mal con el deploy nocturno

Rollback rápido:

```powershell
cd C:\salon_ia
# Re-importar al VPS los WFs del snapshot pre-deploy
python scripts\applied_patches\_lote3_helpers.py  # base helpers
# Usar el contenido de backups\server_pre_deploy_20260502_031428\WF01_server.json y WF02_server.json
```

Pero no debería ser necesario — el cambio `Enviar WA ruidoso` solo agrega visibilidad cuando ya hay un error, no cambia el happy path.

---

**Buenas noches.** Cuando tengas el token nuevo escribime en Claude Code o en el bot, y resolvemos en 5 min.
