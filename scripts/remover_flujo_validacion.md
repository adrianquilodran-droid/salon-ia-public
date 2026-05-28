# Remover flujo conversacional de validación de contactos

Este flujo (commit que agrega `Handler validar_contacto`) es **one-off** para validar el import de Gmail de Elizabeth de mayo-2026. Cuando ya no se necesite, seguir estos pasos para desmontar:

## Pasos

1. **Confirmar que Elizabeth terminó**: `IMPORT_CONTACTOS` no tiene filas vacías en columna C, o tiene todas marcadas con `_importado=sí`.

2. **Correr sync final** (si aún no se hizo):
   ```
   python scripts/sync_import_contactos.py
   ```

3. **Editar `workflows/WF02_router_roles.json`**:
   - Eliminar nodo `Handler validar_contacto` (id `handler-validar-contacto`).
   - En `Ruteo temprano`: eliminar el bloque `else { ... validación contactos ... }` y el `require('fs'), require('path')` agregados.
   - En `Switch ruteo temprano`: eliminar la regla con `outputKey: 'validar_contacto'`.
   - En `connections['Switch ruteo temprano']['main']`: eliminar el slot que apunta a `Handler validar_contacto`.
   - Eliminar `connections['Handler validar_contacto']`.

4. **Deploy al VPS** vía script `C:/tmp/deploy_wf02.py` (o equivalente):
   ```
   python C:/tmp/deploy_wf02.py
   ```

5. **Restart container**:
   ```
   ssh root@80.241.209.32 'docker service update --force salon-ia_n8n'
   ```

6. **Limpiar state files en VPS** (opcional pero limpio):
   ```
   ssh root@80.241.209.32 'rm -f /tmp/state/validacion_contactos_*.json'
   ```

7. **(Opcional) Borrar pestaña `IMPORT_CONTACTOS`** del Sheet si ya no se necesita histórico.

8. **Commit**: `chore: remover flujo one-off de validación de contactos`.

## Tag para identificar el commit original

El feat se introduce con el commit que incluye `Handler validar_contacto`. Buscar con:
```
git log --oneline --grep "validar_contacto"
```
