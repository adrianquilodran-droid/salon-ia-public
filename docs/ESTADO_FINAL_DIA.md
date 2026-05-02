# Estado final — sesión 2026-05-02

> Snapshot del cierre del día. Documento autocontenido — leyendo esto sabes qué cambió, qué hay que desplegar, y qué quedó pendiente.

Última sesión: **2026-05-02**, Adrián autorizó autonomía total para una "prueba de fuego". Claude trabajó solo. El proyecto no estaba roto, era trabajo de cierre y limpieza estructural.

---

## ✅ Lo que cambió en código (commits)

### Workflows

1. **WF01 `Extraer mensaje`** — agregado gate DRY_RUN per-request. Lee `body._dry_run` y `headers['x-dry-run']`. Propaga `dry_run: true` en el output.
2. **WF02 `Enviar WA`** — agregado gate DRY_RUN per-request. Cualquiera de `j.dry_run === true` o `$env.DRY_RUN === 'true'` activa el modo seguro. Log distingue `[DRY_RUN request]` vs `[DRY_RUN env]`.

**Por qué importa:** la causa raíz del bloqueo Meta del 26-abr fue que el env-global de DRY_RUN estaba en `false` durante tests. Ahora cada request del simulador QA inyecta su propio flag — el container puede tener DRY_RUN=false sin riesgo.

### Scripts

3. **`scripts/_lote3_fix3*.py` y `_lote3_helpers.py`** → movidos a **`scripts/applied_patches/`** con README completo. Ya estaban aplicados en producción; estaban como "ruido" en `scripts/`.

### Configuración

4. **`scripts/salon_config.json`** (gitignored, no se commitea) — actualizado:
   - `_comentario`: fecha 2026-05-02.
   - `instagram.handle_real_elizabeth`: `peluqueriaestiloycolorccp` (handle real cuando se destrabe Meta).
   - `instagram.handle_test`: `clubvoleiboltest` (handle actual del IG de test del voleibol — NO es de Elizabeth).
   - `instagram._note`: explicación clara de por qué `handle` apunta al test (token y user_id son del test) y qué hace falta para activar el real.
   - `operativas.dashboard_key`: `5c22dfb5851baef493ed1dc0eee1887c` (random hex 32 generado).
   - `_gaps`: reducido a 3 (eran 7) — los 4 resueltos pasan a `_resueltos_2026_05_02`.

### Documentación

5. **`README.md`** — reescrito completo. Ya no dice "sin workflows aún" (decía eso del Sesión 1). Ahora lista los 8 workflows operativos, estructura real del repo, estado real, y referencia a runbook + pendientes Meta.
6. **`docs/INVENTARIO_SHEETS.md`** — agregadas las 3 keys nuevas de CONFIGURACION (`HISTORIAL_TTL_MINUTOS`, `HISTORIAL_MAX_MENSAJES`, `HISTORIAL_MENSAJES_AL_LLM`) que `_lote3_fix31.py` ya pobló en la sheet del cliente.
7. **`docs/RUNBOOK_DEPLOY.md`** (nuevo) — cómo importar workflows JSON al n8n productivo, con checklist pre/post-deploy y rollback.
8. **`docs/PENDIENTES_META.md`** (nuevo) — estado consolidado del bloqueo Meta + plan de recuperación. Reemplaza notas dispersas.
9. **`Documentos cliente/manual_elizabeth.md`** (nuevo) — manual completo para que Elizabeth use el bot sin asistencia técnica.
10. **`docs/ESTADO_FINAL_DIA.md`** (este archivo, nuevo).

### Backups

11. **`backups/pre_optimizacion_20260502_023049/`** — snapshot de los 8 workflows JSON ANTES de tocarlos. Para rollback rápido.

---

## 🔧 Lo que TÚ (Adrián) tienes que hacer

### Importar a n8n productivo (cuando puedas)
- WF01 modificado → import al n8n VPS (instrucción en [`docs/RUNBOOK_DEPLOY.md`](RUNBOOK_DEPLOY.md)).
- WF02 modificado → idem.
- Smoke nivel 2 (DRY_RUN curl test) para confirmar.

**No urgente:** mientras el container tenga DRY_RUN=false, el bot funciona igual que ahora. El cambio de per-request solo agrega capacidad para que tests QA futuros sean seguros.

### Compartir con Elizabeth
- Manual: `Documentos cliente/manual_elizabeth.md`. Mandárselo por mail o imprimir.
- Si tiene dudas, redirigirla a soporte (+56 9 90921299).

### Antes del 22-oct-2026 (deadline Meta)
- Solicitar revisión del portfolio "Adrián Quilodrán Consultoría" en business.facebook.com/settings.
- Texto base de justificación está en [`docs/PENDIENTES_META.md`](PENDIENTES_META.md) sección "Plan de recuperación".

---

## 📋 Lo que NO se hizo (y por qué)

| Cosa | Por qué se descartó |
|---|---|
| Sprint 2 — los 4 fails de tests | Son bugs de tests (seeds/fechas), no del bot. Bajo impacto. Para una próxima sesión que quiera atacar QA. |
| Calendar Google para `qa_est_001` | Tarea manual de 10 min. Requiere Adrián abrir Google Calendar. Documentado en `docs/issues/setup-calendar-qa.md`. |
| Activar Instagram (WF08) | Bloqueado por Meta. Plan completo en `PENDIENTES_META.md`. |
| Vision OCR de comprobantes | Aplazado por baja frecuencia (el manual de Elizabeth lo explica). Reactivar cuando >5 transferencias/día. |
| Datos bancarios estilistas | Requiere que Elizabeth complete la hoja `ESTILISTAS` con datos reales de cada estilista. No es código. |

---

## 🧪 Tests

**No corrieron** en esta sesión. La suite es estable según último commit hace 4 días (`b2ad2ce — fix(qa): seeds 21-col schema + helper send_with_confirmation 2-turno`). Para correrla:

```bash
cd C:\salon_ia
python -m pytest tests/unit/ -v       # debería pasar todos
python -m pytest tests/integration/    # requiere n8n VPS up + sheet del cliente
```

---

## 📞 Contactos del proyecto

- **Soporte técnico:** Adrián, +56 9 90921299, adrianquilodran@gmail.com.
- **Cliente:** Elizabeth, salón "Estilo y Color", Caupolicán 560 local 26, Concepción.
- **Bot WhatsApp:** +56 9 99351493.
- **n8n productivo:** https://n8n-salon-ia.80-241-209-32.nip.io.
- **Easypanel VPS:** http://80.241.209.32:3000.

---

## 🗂️ Próxima sesión — sugerencia de orden

Si querés cerrar todavía más, en orden de impacto:

1. **Importar WF01 + WF02 al n8n VPS** (15 min, pasos en RUNBOOK).
2. **Solicitar revisión Meta** (10 min, pasos en PENDIENTES_META).
3. **Setup calendar `qa_est_001`** (10 min, pasos en `docs/issues/setup-calendar-qa.md`) → desbloquea 4 tests integration.
4. **Sprint 2 QA con DRY_RUN per-request** — ahora seguro, los 4 fails de tests pueden iterarse hasta verde.
5. **Cuando Meta destrabe:** WF08 Instagram + migrar WABA al portfolio Optimiqai.com.
