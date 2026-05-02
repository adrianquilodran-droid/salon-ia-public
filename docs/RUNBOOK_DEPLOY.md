# RUNBOOK — Despliegue de workflows al n8n productivo

Cómo llevar cambios del repo local (`workflows/*.json`) al n8n del VPS Contabo. Operación rutinaria; toma 2-5 minutos por workflow.

> **Importante:** este runbook NO requiere modificar n8n directamente — todos los cambios estructurales se hacen en el JSON local, se commitean a git, y luego se importan al servidor. Eso garantiza que el código en producción coincide con el repo.

---

## Pre-requisitos

- Acceso a Easypanel: `http://80.241.209.32:3000` (credenciales en `scripts/salon_config.json`).
- Acceso a n8n: `https://n8n-salon-ia.80-241-209-32.nip.io` (mismas credenciales).
- Acceso WhatsApp del bot (+56 9 99351493) o del soporte (+56 9 90921299) para verificar respuesta real.

---

## Flujo estándar — modificar un workflow existente

### 1. Editar el JSON local

```bash
# Asumiendo el repo en C:\salon_ia
cd C:\salon_ia

# Editá workflows/WFXX_*.json con tu editor / con scripts patcher
# Ej: scripts patcher como C:\tmp\patch_dry_run_per_request.py

# Validar JSON
python -c "import json; json.load(open(r'workflows/WF02_router_roles.json', encoding='utf-8')); print('OK')"

# Backup automático (los scripts patcher deberían hacerlo, pero por las dudas)
mkdir -p backups/manual_$(date +%Y%m%d_%H%M%S)
cp workflows/*.json backups/manual_$(date +%Y%m%d_%H%M%S)/
```

### 2. Commit en git

```bash
git add workflows/WF02_router_roles.json docs/RUNBOOK_DEPLOY.md
git commit -m "feat(wf02): descripción corta de qué cambió"
```

### 3. Importar al n8n productivo

**Opción A — UI manual (recomendada para cambios chicos):**

1. Abrir n8n: `https://n8n-salon-ia.80-241-209-32.nip.io`.
2. **Workflows** → buscar el workflow por nombre (ej. `WF02 — Router de Roles (Camila)`).
3. Click en el workflow → menú **⋯** (tres puntos arriba a la derecha) → **Download** primero (snapshot del estado actual del server por si necesitas revertir).
4. Mover ese download a `backups/server_pre_<feature>_$(date).json`.
5. Volver a la UI: menú **⋯** → **Import from File** → seleccionar el JSON local actualizado.
6. n8n preguntará si reemplaza el workflow existente — confirmar **sí**.
7. Verificar el toggle de activación (arriba a la derecha) sigue **ON**. Si quedó OFF, prenderlo manualmente.
8. **Test execution:** click derecho en cualquier nodo → **Execute Workflow** con `inputData = {}` (para webhooks, usar el botón "Listen for test event" + curl/test simulado).

**Opción B — Script automatizado (cuando se patchean varios workflows):**

Reutilizar `scripts/applied_patches/_lote3_helpers.py` que tiene la lógica de:
- `n8n_login_session()` — sesión REST autenticada.
- `n8n_find_workflow_id(opener, "WF02")` — busca por nombre substring.
- `n8n_update_workflow(opener, wf_id, payload)` — PATCH con nodes+connections+settings.

Patrón:
```python
from scripts.applied_patches._lote3_helpers import n8n_login_session, n8n_find_workflow_id, n8n_update_workflow
import json

opener = n8n_login_session()
wf_id, name = n8n_find_workflow_id(opener, "WF02")
payload = json.loads(open(r"C:\salon_ia\workflows\WF02_router_roles.json", encoding="utf-8").read())
res = n8n_update_workflow(opener, wf_id, payload)
print("Updated:", res.get("name"))
```

### 4. Verificar en producción

Tres niveles de verificación, de menos a más invasivo:

**Nivel 1 — Sintaxis (no toca prod):**
```python
python -c "import json; d=json.load(open(r'workflows/WF02_router_roles.json',encoding='utf-8')); print('Nodes:', len(d['nodes']))"
```

**Nivel 2 — Smoke con DRY_RUN per-request (NO envía mensajes reales):**

Desde tu PC, simular un mensaje WABA con `_dry_run: true` en el payload:
```bash
curl -X POST 'https://n8n-salon-ia.80-241-209-32.nip.io/webhook/whatsapp' \
  -H 'Content-Type: application/json' \
  -d '{
    "_dry_run": true,
    "entry": [{"changes": [{"value": {
      "messages": [{"from":"56990921299","type":"text","text":{"body":"hola test"},"id":"smoke_test","timestamp":"1700000000"}],
      "metadata": {"phone_number_id": "1025850680619344"}
    }}]}]
  }'
```

Esperado: status 200, en logs de Easypanel debería aparecer `[DRY_RUN request] Skip WABA send to 56990921299`. **Cero mensajes reales enviados.**

**Nivel 3 — Smoke real con número de soporte:**

Desde el WhatsApp del soporte (+56 9 90921299), mandar al bot (+56 9 99351493) un mensaje real corto: `test`. Camila debería responder.

### 5. Si algo falla — rollback

```bash
# Opción A: re-importar el snapshot pre-cambio (paso 3.4)
# n8n UI → Import from File → backups/server_pre_*.json

# Opción B: revertir commit local + re-import del estado anterior
cd C:\salon_ia
git revert HEAD  # crea commit que deshace el cambio
# luego import del JSON revertido (ahora vuelve a la versión previa)
```

Después del rollback, hacer Nivel 2 + 3 de verificación para confirmar que la versión anterior sigue funcionando.

---

## Casos especiales

### Crear un workflow nuevo desde JSON

1. n8n UI → **Workflows** → **+ Add workflow** → **Import from File** → seleccionar el JSON.
2. Asignar credentials manualmente a los nodos que las requieran (HTTP Request con OAuth, etc.).
3. Activar.
4. Si el workflow expone un webhook nuevo, anotar la URL en `docs/INVENTARIO_WORKFLOWS.md` (si no existe, crear).

### Modificar env vars del container n8n (Easypanel)

Esto NO se hace por workflow — es config global del container.

1. Easypanel → proyecto `salon-ia` → servicio `n8n`.
2. **Environment** → editar variable.
3. **Save**.
4. **CRÍTICO (gotcha #1):** Easypanel PATCH NO recarga n8n. Hay que **stop + start** vía trpc o usando el botón "Restart" del panel.
5. Verificar con execución de prueba que el cambio aplicó.

### Deploy de scripts Python (no workflows)

Los scripts viven solo en el repo local — n8n NO los ejecuta. Si un script `_lote3_*.py` parchea n8n vivo, ejecutarlo desde tu máquina:

```bash
cd C:\salon_ia
python scripts/applied_patches/_lote3_fix31.py
```

Estos scripts usan REST API hacia n8n productivo. Idempotentes — re-ejecutar es seguro.

---

## Checklist pre-deploy

Antes de importar al n8n productivo, marcar todo:

- [ ] JSON valida sintácticamente (`python -c "import json; json.load(...)"`)
- [ ] Backup local del JSON original tomado (`backups/`)
- [ ] Snapshot del workflow actual en producción descargado (paso 3.4)
- [ ] Commit local hecho con mensaje descriptivo
- [ ] Smoke nivel 2 (DRY_RUN) ejecutado y respondió 200
- [ ] Si toca env vars: stop+start del container hecho

Después del deploy:

- [ ] Workflow activo (toggle ON) en n8n
- [ ] Smoke nivel 3 (mensaje real desde soporte) responde correcto
- [ ] Sin errores nuevos en `ERRORES_LOG` (sheet) ni en logs de Easypanel
- [ ] Si tocó WF02: test rápido con la dueña real (pedirle que mande "qué hay hoy")

---

## Contactos

- **Soporte técnico:** Adrián, +56 9 90921299, adrianquilodran@gmail.com.
- **Acceso n8n / Easypanel / VPS:** credenciales completas en `scripts/salon_config.json` (gitignored).
