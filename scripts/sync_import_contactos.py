"""Sync IMPORT_CONTACTOS → CLIENTAS.

Lee la pestaña IMPORT_CONTACTOS, filtra es_clienta='sí', y los inserta en CLIENTAS
con tag 'import_gmail_<fecha>'. Idempotente: marca col F (_importado) = 'sí' al
procesar para no duplicar en runs sucesivos.

Uso: python scripts/sync_import_contactos.py [--dry-run]
"""
import json, sys, csv, random, string
from datetime import date
from google.oauth2 import service_account
from googleapiclient.discovery import build

DRY = '--dry-run' in sys.argv
TAG = f"import_gmail_{date.today().strftime('%Y%m%d')}"

cfg = json.load(open('C:/salon_ia/scripts/salon_config.json', encoding='utf-8'))
g = cfg['google']
SID = g['spreadsheet_id']

creds = service_account.Credentials.from_service_account_info({
    "type": "service_account",
    "client_email": g['service_account_email'],
    "private_key": g['private_key'].replace('\\n','\n'),
    "token_uri": "https://oauth2.googleapis.com/token",
}, scopes=["https://www.googleapis.com/auth/spreadsheets"])
svc = build('sheets','v4',credentials=creds).spreadsheets()

def gen_cli_id():
    return 'cli' + ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))

# 1) Leer IMPORT_CONTACTOS (datos desde fila 3)
imp = svc.values().get(spreadsheetId=SID, range='IMPORT_CONTACTOS!A3:F').execute()
rows = imp.get('values', [])

# 2) Leer CLIENTAS actual para dedup por teléfono
cli = svc.values().get(spreadsheetId=SID, range='CLIENTAS!A1:K').execute()
cli_rows = cli.get('values', [])
cli_hdr = cli_rows[0]
phone_idx = cli_hdr.index('telefono')
existing_phones = {str(r[phone_idx]).replace(' ','') for r in cli_rows[1:] if len(r) > phone_idx and r[phone_idx]}

# 3) Filtrar candidatos
nuevos = []
filas_a_marcar = []  # row index (1-based sheet) que se procesaron OK
today = date.today().strftime('%Y-%m-%d')

for i, r in enumerate(rows):
    sheet_row = i + 3  # filas en sheet (datos desde A3)
    nombre = (r[0] if len(r) > 0 else '').strip()
    tel = (r[1] if len(r) > 1 else '').strip()
    es_clienta = (r[2] if len(r) > 2 else '').strip().lower()
    notas = (r[3] if len(r) > 3 else '').strip()
    importado = (r[5] if len(r) > 5 else '').strip().lower()

    if importado == 'sí' or importado == 'si':
        continue  # ya procesado
    if es_clienta not in ('sí', 'si'):
        continue
    if not tel:
        continue
    if tel in existing_phones:
        # ya existe en CLIENTAS → solo marcar como importado
        filas_a_marcar.append(sheet_row)
        continue

    nuevo = [
        gen_cli_id(),    # id
        nombre,
        tel,
        '',              # email
        today,           # fecha_registro
        '',              # ultima_visita
        '',              # ultima_estilista_id
        '',              # preferencias
        notas,           # notas
        TAG,             # tags
        '',              # vuelve_pronto_ultimo_envio
    ]
    nuevos.append(nuevo)
    filas_a_marcar.append(sheet_row)

print(f"Candidatos nuevos: {len(nuevos)}")
print(f"Ya existían en CLIENTAS (se marcan como importado): {len(filas_a_marcar) - len(nuevos)}")
print(f"Total a procesar: {len(filas_a_marcar)}")

if DRY:
    print("\n[DRY-RUN] No se escribe nada. Muestra primeros 5 nuevos:")
    for n in nuevos[:5]:
        print(" ", n)
    sys.exit(0)

# 4) Append a CLIENTAS
if nuevos:
    svc.values().append(
        spreadsheetId=SID,
        range='CLIENTAS!A:K',
        valueInputOption='USER_ENTERED',
        insertDataOption='INSERT_ROWS',
        body={'values': nuevos},
    ).execute()
    print(f"✅ {len(nuevos)} clientas agregadas a CLIENTAS con tag {TAG}")

# 5) Marcar _importado=sí en IMPORT_CONTACTOS
if filas_a_marcar:
    data = [{'range': f'IMPORT_CONTACTOS!F{row}', 'values': [['sí']]} for row in filas_a_marcar]
    svc.values().batchUpdate(
        spreadsheetId=SID,
        body={'valueInputOption': 'USER_ENTERED', 'data': data}
    ).execute()
    print(f"✅ {len(filas_a_marcar)} filas marcadas como _importado=sí")

print("\nSync completo.")
