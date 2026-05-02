# Pendientes Meta — Estado consolidado

> Documento único con todo lo bloqueado por Meta + plan de recuperación. Reemplaza notas dispersas.

Última actualización: **2026-05-02**.

---

## TL;DR

La cuenta personal Meta de Adrián Quilodrán está **restringida desde 26-abr-2026** por *automation abuse* (ver "Causa raíz" abajo). Todo asset que Adrián cree (Business Manager, WABA, Page) hereda el flag. **Tiempo restante para solicitar revisión: ~178 días** (deadline aproximado: **22-oct-2026**).

Mientras tanto, el bot productivo de Elizabeth **funciona** (los 2 pilares operativos del MVP: agenda + caja). Lo único que NO se puede hacer es:
- Publicar en Instagram automáticamente (WF08 está pausado, responde amistoso).
- Crear Business Verification para llevar el WABA a un portfolio limpio.
- Migrar el WABA del Business Voleibol al portfolio Optimiqai.com.

**Plan resumido:** esperar la ventana de revisión, mantener el bot operando con DRY_RUN per-request (gate ya implementado para no repetir el incidente), y documentar bien para que cuando se destrabe Meta, la migración sea limpia.

---

## Causa raíz

**Portfolio "Adrián Quilodrán Consultoría" → flag automation abuse el 26-abr-2026.**

Razón citada literal por Meta:
> "Parece que esta cuenta se creó o usó con una automatización que no cumple nuestras reglas. Esto infringe nuestras Normas de publicidad sobre integridad de la cuenta."

**Origen real (asumido por el equipo):** durante el QA Sprint 1+1.5+Sprint 2 corrida 1 (24-27 abril 2026), un bug introducido en los workflows hizo que el flag `DRY_RUN` no funcionara en el nodo `Enviar WA` (estaba como env-only, pero el container tenía DRY_RUN=false porque era producción). Resultado: ~35 mensajes WA reales se enviaron al chip durante los tests automatizados en 48 horas. Meta detectó el patrón como bot abuse y restringió la cuenta personal de Adrián el día 26.

**Fix definitivo aplicado el 2026-05-02:** gate DRY_RUN per-request en WF01 + WF02 (ver commit "feat(wf01,wf02): DRY_RUN per-request"). Ahora cada request de test inyecta su propio flag `_dry_run: true` en el body; el container puede tener DRY_RUN=false sin riesgo. El env-global sigue funcionando como kill-switch global. **El error que causó el bloqueo no puede repetirse.**

---

## Estado de assets Meta

### ✅ OPERATIVOS (a nombre de Elizabeth)

Creados el 28-abr-2026 cuando Elizabeth abrió sus propias cuentas:

| Asset | ID / nombre | Estado | Admins |
|---|---|---|---|
| FB Page | "Estilo y Color" | ✅ activo | Elizabeth + Adrián |
| IG Business | `peluqueriaestiloycolorccp` | ✅ activo | Elizabeth + Adrián |
| Business Manager | "Estilo y Color" | ⚠️ creado pero RESTRICTED (heredó flag) | Elizabeth + Adrián |

### ⚠️ EN LIMBO

| Asset | Estado | Riesgo |
|---|---|---|
| Chip `+56 9 99351493` | Conectado al WABA "Salon Estilo y Color" del Business Voleibol (instalación previa). Funciona. | Si se desconecta y pasan más de 24h sin re-agregarlo, Meta puede liberarlo definitivamente. **No tocar mientras dure el bloqueo.** |
| WABA `1511544280367467` "Salon Estilo y Color" | Bajo Business Voleibol. Operativo (Camila atiende desde acá). | Eventualmente se migrará al portfolio Optimiqai.com (cuando ese portfolio se destrabe). |
| WABA `951167784457799` (creado 28-abr bajo Business "Estilo y Color") | Restricted, heredó flag. | **Eliminar cuando se retome trabajo en Meta** — fue creado bajo el supuesto erróneo que "Business nuevo no hereda flag". |

### ❌ BLOQUEADOS

| Asset | Estado | Para destrabar |
|---|---|---|
| Portfolio "Adrián Quilodrán Consultoría" | RESTRICTED | Solicitar revisión vía botón en `business.facebook.com/settings`. Texto justificación ya redactado. **Deadline aproximado: 22-oct-2026.** |
| Portfolio "Optimiqai.com" | RESTRICTED (mismo flag, hereda) | Mismo proceso del de Adrián — primero que pase el flag personal. |
| Instagram Business Login OAuth | No funciona (cuenta personal restringida) | Requiere portfolio destrabado + Business Verification. |

---

## Plan de recuperación (en orden)

### Esta semana — **NADA QUE HACER en Meta** (regla de oro)
- ❌ NO crear más Business Managers.
- ❌ NO solicitar más permisos.
- ❌ NO hacer QA con LLM real con DRY_RUN=false.
- ✅ El bot productivo funciona. Dejarlo correr.

### Antes del deadline (22-oct-2026)
1. Solicitar revisión del portfolio "Adrián Quilodrán Consultoría" en `business.facebook.com/settings`. Texto base sugerido:

   > Asunto: solicitud de revisión por restricción 26-abr-2026
   >
   > Operamos OptimIQ AI (optimiqai.com), proveedor de asistentes virtuales WABA Cloud API para PYMEs en Chile. Durante un QA interno del 24-27 abril 2026 detectamos un bug en nuestro flag de testeo que produjo aproximadamente 35 envíos automatizados al chip de pruebas. Identificamos la causa raíz, corregimos el código (gate per-request implementado el 02-05-2026, repositorio interno disponible para inspección), y solo enviamos mensajes con consentimiento explícito de las clientas pilotos. Sitio web verificado: optimiqai.com (incluye /privacy y /terms conformes Ley 19.628 Chile). App ID Meta vinculada: 4376993509213102. Solicitamos restitución del portfolio para continuar operando comercialmente.

### Después de la revisión destrabada
1. **Eliminar Business "Estilo y Color"** y su WABA `951167784457799` (eran ruido — el plan correcto es WABAs de clientes bajo Optimiqai.com, no portfolios por cliente).
2. **Solicitar Business Verification** del portfolio "Optimiqai.com" (presentar optimiqai.com como dominio verificado; ya tiene `facebook-domain-verification` y `fb:app_id` correctos).
3. **Migrar WABA "Salon Estilo y Color"** desde Business Voleibol → Optimiqai.com (transferencia formal entre portfolios, requiere Business Verification del destino).
4. **Conectar IG `peluqueriaestiloycolorccp` y FB Page Estilo y Color** al portfolio Optimiqai.com como assets de cliente.
5. **OAuth Business Login con IG real** → obtener nuevo `access_token` y `user_id` para Elizabeth.
6. **Actualizar `salon_config.json`**:
   - `instagram.handle` = `peluqueriaestiloycolorccp`
   - `instagram.access_token` = nuevo de Elizabeth
   - `instagram.user_id` = nuevo de Elizabeth
7. **Activar WF08** (publicar Instagram) — quitar el "responde amistoso" y hacer el flow real de captions+publish.
8. **Sprint 2 con LLM real** — ahora con gate DRY_RUN per-request es seguro hacer tests masivos sin tocar el chip productivo (los tests inyectan `_dry_run:true`).

---

## Salvaguardas implementadas el 2026-05-02 (post-incidente)

1. **Gate DRY_RUN per-request en WF01 + WF02 Enviar WA** — el flag puede venir en el body del webhook (`_dry_run: true`) o en header `X-Dry-Run: true`. El bot lee CUALQUIERA de los dos OR el env-global. Tests del QA pueden activar modo seguro sin tocar el container.
2. **Documentación clara del incidente** — este archivo + memoria persistente `project_estado_20260428_meta_bloqueo.md` detallan causa raíz para que ningún Claude futuro repita el patrón.
3. **Antes de ejecutar QA con WABA real:** chequear que el simulator (`tests/helpers/waba_simulator.py`) inyecte `_dry_run: true` en cada payload. Verificar en logs de Easypanel `[DRY_RUN request]` (no `[DRY_RUN env]`) durante el run.

---

## Reportar avance

Cuando se destrabe la revisión Meta o haya novedad:
1. Actualizar este archivo con la fecha y el cambio.
2. Actualizar memoria persistente: `~/.claude/projects/c--salon-ia/memory/project_estado_<fecha>.md`.
3. Notificar a Elizabeth si su IG/FB se ven afectados (en principio no, son de ella, no de Adrián).
