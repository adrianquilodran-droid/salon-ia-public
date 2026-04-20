#!/usr/bin/env python3
"""
bootstrap_sheet.py — Crea las 10 hojas del schema SalónOS en el Spreadsheet
especificado y las puebla con los datos del piloto.

Uso:
    python scripts/bootstrap_sheet.py --config scripts/salon_config.json

Idempotente: si una hoja ya existe con ese nombre, saltea su creación pero
actualiza los headers. Si tiene filas de datos, NO las sobreescribe (salvo
que pases --force).
"""

from __future__ import annotations

import argparse
import json
import sys

sys.path.insert(0, "scripts")
from onboarding_check import cargar_config, token_google_sheets, http_json  # noqa: E402


HOJAS = [
    ("CONFIGURACION", ["parametro", "valor", "descripcion"]),
    ("CLIENTAS", ["id", "nombre", "telefono", "email", "fecha_registro", "ultima_visita", "ultima_estilista_id", "preferencias", "notas", "tags", "vuelve_pronto_ultimo_envio"]),
    ("ESTILISTAS", ["id", "nombre", "telefono", "rol", "especialidades", "comision_porcentaje", "horario_apertura", "horario_cierre", "dias_laborales", "activo"]),
    ("SERVICIOS", ["id", "nombre", "estilista_id", "duracion_min", "precio", "frecuencia_sugerida_dias", "categoria", "activo"]),
    ("AGENDA", ["id", "fecha", "hora_inicio", "hora_fin", "clienta_id", "servicio_id", "estilista_id", "estado", "precio_final", "forma_pago", "comprobante_url", "comprobante_verificado", "reservado_en", "canal_reserva", "notas", "recordatorio_24h_enviado", "recordatorio_2h_enviado"]),
    ("GASTOS", ["id", "fecha", "categoria", "monto", "descripcion", "comprobante_url", "comprobante_ocr", "registrado_por", "registrado_en"]),
    ("PAGOS", ["id", "fecha", "cita_id", "clienta_id", "estilista_id", "monto", "forma_pago", "comprobante_url", "comprobante_verificado", "comision_calculada", "registrado_en"]),
    ("INSCRIPCIONES", ["telefono", "nombre", "fecha_primer_contacto", "servicio_interes", "estado", "notas"]),
    ("METRICAS_USO", ["fecha", "ejecuciones_n8n", "mensajes_wa_entrantes", "mensajes_wa_salientes", "reservas_creadas", "reservas_canceladas", "citas_completadas", "ingresos_dia", "gastos_dia", "tokens_openai", "llamadas_ideogram", "posts_instagram", "costo_estimado_usd"]),
    ("ERRORES_LOG", ["timestamp", "workflow_id", "workflow_name", "node_name", "mensaje_error", "ejecucion_url", "notificado_a_soporte"]),
]

CONFIGURACION_ROWS = [
    ("SALON_NOMBRE", "Estilo y Color", "Nombre comercial"),
    ("ASISTENTE_NOMBRE", "Camila", "Nombre del bot"),
    ("SALON_DIRECCION", "Av. O'Higgins 1234, local 5, Concepción", "Dirección física"),
    ("SALON_TELEFONO", "+56999351493", "Teléfono público del salón (chip WABA)"),
    ("DIAS_OPERACION", "lu,ma,mi,ju,vi,sa", "Días que opera el salón"),
    ("HORARIO_APERTURA", "09:00", "Horario apertura salón"),
    ("HORARIO_CIERRE", "18:00", "Horario cierre salón"),
    ("SLOT_MINUTOS", "30", "Granularidad de slots de agenda"),
    ("RESERVA_ANTICIPACION_MIN_DIAS", "2", "Reserva mínima con N días de anticipación"),
    ("RESERVA_VENTANA_MAX_DIAS", "28", "Reserva máxima hasta N días adelante"),
    ("RECORDATORIOS_ACTIVOS", "true", "Kill-switch maestro de recordatorios"),
    ("RECORDATORIO_CITA_HORAS_PREVIAS", "24,2", "Horas antes a enviar recordatorio"),
    ("VUELVE_PRONTO_ACTIVO", "true", "Kill-switch de retención"),
    ("SALON_BANCO", "BancoEstado", "Banco de la cuenta para transferencias"),
    ("SALON_CUENTA", "12345678901", "Número de cuenta"),
    ("SALON_TIPO_CUENTA", "Cuenta Vista", "Tipo de cuenta"),
    ("SALON_RUT", "13.456.789-K", "RUT titular"),
    ("SALON_TITULAR", "Carla Andrea Ramírez Soto", "Titular de la cuenta"),
    ("INSTAGRAM_HANDLE", "peluqueriaestiloycolor", "Handle IG (sin @)"),
    ("DIRECTORIO_WHATSAPP", "+56999351493", "Teléfono público del bot"),
    ("SOPORTE_TECNICO_WHATSAPP", "+56990921299", "Alertas de error (implementador)"),
    ("MENSAJE_BIENVENIDA", "¡Hola! Soy Camila, la asistente virtual de Estilo y Color. Todavía no te tengo registrada. Contame tu nombre completo y qué servicio te gustaría reservar para armarte tu ficha.", "Mensaje para clientas no registradas"),
]

ESTILISTAS_ROWS = [
    ("e001", "Carla Ramírez", "+56990921299", "dueña", "corte,color,mechas,tratamiento", "0", "09:00", "18:00", "lu,ma,mi,ju,vi,sa", "true"),
    ("e002", "Valentina Muñoz", "+56912345002", "peluquera", "corte,color,peinado", "45", "09:00", "18:00", "lu,ma,mi,ju,vi,sa", "true"),
    ("e003", "Javiera Torres", "+56912345003", "peluquera", "corte,peinado", "40", "10:00", "18:00", "ma,mi,ju,vi,sa", "true"),
    ("e004", "Daniela Contreras", "+56912345004", "masajista", "masajes,manicure,pedicure", "50", "09:00", "17:00", "lu,ma,mi,ju,vi", "true"),
]

SERVICIOS_ROWS = [
    ("s001", "Corte mujer", "e001", "60", "15000", "45", "pelo", "true"),
    ("s002", "Corte hombre", "e001", "30", "8000", "30", "pelo", "true"),
    ("s003", "Tintura pelo corto", "e001", "90", "25000", "45", "pelo", "true"),
    ("s004", "Tintura pelo largo", "e001", "180", "40000", "45", "pelo", "true"),
    ("s005", "Mechas", "e001", "150", "45000", "60", "pelo", "true"),
    ("s006", "Peinado evento", "e001", "60", "12000", "90", "pelo", "true"),
    ("s007", "Tratamiento capilar", "e001", "90", "20000", "30", "pelo", "true"),
    ("s008", "Corte mujer", "e002", "60", "15000", "45", "pelo", "true"),
    ("s009", "Corte hombre", "e002", "30", "8000", "30", "pelo", "true"),
    ("s010", "Tintura pelo corto", "e002", "90", "25000", "45", "pelo", "true"),
    ("s011", "Peinado evento", "e002", "60", "12000", "90", "pelo", "true"),
    ("s012", "Corte mujer", "e003", "60", "13000", "45", "pelo", "true"),
    ("s013", "Corte hombre", "e003", "30", "7000", "30", "pelo", "true"),
    ("s014", "Peinado evento", "e003", "60", "10000", "90", "pelo", "true"),
    ("s015", "Manicure", "e004", "45", "10000", "21", "unas", "true"),
    ("s016", "Pedicure", "e004", "60", "12000", "30", "unas", "true"),
    ("s017", "Masaje descontracturante", "e004", "60", "25000", "21", "masaje", "true"),
    ("s018", "Masaje facial", "e004", "45", "18000", "30", "masaje", "true"),
]


def get_existing_sheets(sid: str, token: str) -> dict[str, int]:
    st, d = http_json(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}?fields=sheets.properties",
        headers={"Authorization": f"Bearer {token}"},
    )
    if st != 200:
        raise RuntimeError(f"GET failed: {st} {d}")
    return {s["properties"]["title"]: s["properties"]["sheetId"] for s in d.get("sheets", [])}


def batch_update(sid: str, token: str, requests: list[dict]) -> None:
    body = json.dumps({"requests": requests}).encode()
    st, d = http_json(
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}:batchUpdate",
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        data=body,
    )
    if st != 200:
        raise RuntimeError(f"batchUpdate failed: {st} {d}")


def update_values(sid: str, token: str, range_: str, values: list[list[str]]) -> None:
    body = json.dumps({"values": values}).encode()
    from urllib.parse import quote
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{quote(range_)}"
        "?valueInputOption=USER_ENTERED"
    )
    st, d = http_json(url, method="PUT", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, data=body)
    if st != 200:
        raise RuntimeError(f"PUT values failed: {st} {d}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--force", action="store_true", help="Sobrescribe datos existentes en las hojas con contenido")
    args = ap.parse_args()

    cfg = cargar_config(args.config)
    g = cfg["google"]
    sid = g["spreadsheet_id"]
    token = token_google_sheets(g["service_account_email"], g["private_key"])
    if not token:
        print("ERROR: no se pudo obtener access_token de Google", file=sys.stderr)
        return 1
    print(f"Spreadsheet: {sid}")

    existing = get_existing_sheets(sid, token)
    print(f"Hojas existentes: {list(existing.keys())}")

    # 1) Crear las hojas que falten
    add_requests = []
    for nombre, _ in HOJAS:
        if nombre not in existing:
            add_requests.append({"addSheet": {"properties": {"title": nombre}}})
    if add_requests:
        print(f"Creando {len(add_requests)} hojas...")
        batch_update(sid, token, add_requests)
        existing = get_existing_sheets(sid, token)

    # 2) Borrar "Hoja 1" / "Sheet1" si existe Y ya hay las 10 requeridas
    cleanup = []
    for default_name in ("Hoja 1", "Sheet1", "Hoja1"):
        if default_name in existing and all(h[0] in existing for h in HOJAS):
            cleanup.append({"deleteSheet": {"sheetId": existing[default_name]}})
    if cleanup:
        print(f"Eliminando pestaña default...")
        batch_update(sid, token, cleanup)

    # 3) Escribir headers (siempre — idempotente, overwrites fila 1)
    print("Escribiendo headers en las 10 hojas...")
    for nombre, headers in HOJAS:
        update_values(sid, token, f"{nombre}!A1", [headers])

    # 4) Poblar datos iniciales en CONFIGURACION, ESTILISTAS, SERVICIOS si están vacías
    # Chequeamos si hay datos más allá del header antes de escribir
    def poblar_si_vacia(nombre: str, start_cell: str, rows: list[tuple]) -> None:
        # Lee fila 2 para ver si hay datos
        st, d = http_json(
            f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{nombre}!A2:A2",
            headers={"Authorization": f"Bearer {token}"},
        )
        ya_hay = bool(d.get("values") and d["values"][0])
        if ya_hay and not args.force:
            print(f"  {nombre}: ya tiene datos — skip (usá --force para sobrescribir)")
            return
        update_values(sid, token, f"{nombre}!{start_cell}", [list(r) for r in rows])
        print(f"  {nombre}: {len(rows)} filas pobladas")

    poblar_si_vacia("CONFIGURACION", "A2", CONFIGURACION_ROWS)
    poblar_si_vacia("ESTILISTAS", "A2", ESTILISTAS_ROWS)
    poblar_si_vacia("SERVICIOS", "A2", SERVICIOS_ROWS)

    print("\nBootstrap completo. Corré onboarding_check para validar:")
    print("  python scripts/onboarding_check.py --config scripts/salon_config.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
