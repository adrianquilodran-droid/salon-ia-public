"""Lector / escritor mínimo de Sheets para tests."""
from __future__ import annotations

import os
from typing import Callable, List, Optional

import requests

from . import _jwt


def _sid() -> str:
    sid = os.environ.get("GOOGLE_SPREADSHEET_ID_QA")
    if not sid:
        raise RuntimeError("GOOGLE_SPREADSHEET_ID_QA no configurado")
    return sid


def _api(path: str) -> str:
    return f"https://sheets.googleapis.com/v4/spreadsheets/{_sid()}/{path}"


def _retry_get(url: str, headers: dict, timeout: int = 30):
    """GET con retry exponencial para Sheets 429 (quota por minuto)."""
    import time as _time

    backoffs = [2, 5, 12, 25]
    for attempt, delay in enumerate([0] + backoffs):
        if delay:
            _time.sleep(delay)
        r = requests.get(url, headers=headers, timeout=timeout)
        if r.status_code != 429:
            return r
    return r  # último, dejar que raise_for_status falle


def read_sheet(sheet_name: str, range_suffix: str = "!A1:ZZ") -> List[dict]:
    """Devuelve lista de dicts usando fila 1 como headers."""
    tok = _jwt.get_access_token()
    r = _retry_get(
        _api(f"values/{sheet_name}{range_suffix}"),
        headers={"Authorization": f"Bearer {tok}"},
        timeout=30,
    )
    r.raise_for_status()
    rows = r.json().get("values") or []
    if not rows:
        return []
    headers = rows[0]
    out = []
    for row in rows[1:]:
        d = {h: (row[i] if i < len(row) else "") for i, h in enumerate(headers)}
        out.append(d)
    return out


def find_row(
    sheet_name: str, predicate: Callable[[dict], bool], range_suffix: str = "!A1:ZZ"
) -> Optional[dict]:
    for row in read_sheet(sheet_name, range_suffix):
        if predicate(row):
            return row
    return None


def find_rows(
    sheet_name: str, predicate: Callable[[dict], bool], range_suffix: str = "!A1:ZZ"
) -> List[dict]:
    return [r for r in read_sheet(sheet_name, range_suffix) if predicate(r)]


def read_sheet_raw(sheet_name: str, col_count: int = 26) -> List[List[str]]:
    """Devuelve filas como listas de strings (sin mapeo a dict).

    A diferencia de ``read_sheet``, no usa la fila 1 como header — devuelve
    el grid crudo. Útil cuando handlers escriben columnas más allá del
    header existente (ej. col T `bundle_id`, col U `motivo_bloqueo`) y
    queremos validar lectura raw por índice.

    El rango se calcula como A2:<col_letra><col_count*1000> para que
    devuelva todas las filas de datos (sin headers) hasta col_count.
    """
    if col_count < 1 or col_count > 26 * 26:
        raise ValueError("col_count fuera de rango")
    # Calcular letra de columna (A..Z, AA..ZZ).
    if col_count <= 26:
        last_col = chr(ord("A") + col_count - 1)
    else:
        first = chr(ord("A") + (col_count - 1) // 26 - 1)
        second = chr(ord("A") + (col_count - 1) % 26)
        last_col = f"{first}{second}"
    range_suffix = f"!A2:{last_col}"
    tok = _jwt.get_access_token()
    r = _retry_get(
        _api(f"values/{sheet_name}{range_suffix}"),
        headers={"Authorization": f"Bearer {tok}"},
        timeout=30,
    )
    r.raise_for_status()
    rows = r.json().get("values") or []
    # Padding a col_count para que predicates puedan indexar sin IndexError.
    out = []
    for row in rows:
        if len(row) < col_count:
            row = list(row) + [""] * (col_count - len(row))
        out.append(row)
    return out


def find_row_raw(
    sheet_name: str,
    predicate: Callable[[List[str]], bool],
    col_count: int = 26,
) -> Optional[List[str]]:
    """Busca la primera fila (lista de strings) que cumpla predicate.

    El predicate recibe la fila completa como lista, padded a ``col_count``,
    permitiendo chequear cualquier columna por índice (T=19, U=20, etc.).

    Devuelve la fila como lista o None si no encuentra.
    """
    for row in read_sheet_raw(sheet_name, col_count):
        if predicate(row):
            return row
    return None


def find_rows_raw(
    sheet_name: str,
    predicate: Callable[[List[str]], bool],
    col_count: int = 26,
) -> List[List[str]]:
    """Variante de find_row_raw que devuelve todas las matches."""
    return [r for r in read_sheet_raw(sheet_name, col_count) if predicate(r)]


def count_rows(
    sheet_name: str,
    predicate: Optional[Callable[[dict], bool]] = None,
    range_suffix: str = "!A1:ZZ",
) -> int:
    rows = read_sheet(sheet_name, range_suffix)
    if predicate is None:
        return len(rows)
    return sum(1 for r in rows if predicate(r))


def append_rows(sheet_name: str, values: List[List[str]]) -> dict:
    tok = _jwt.get_access_token()
    r = requests.post(
        _api(f"values/{sheet_name}!A1:append"),
        params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
        headers={
            "Authorization": f"Bearer {tok}",
            "Content-Type": "application/json",
        },
        json={"values": values},
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def clear_rows_matching(
    sheet_name: str, predicate: Callable[[dict], bool], id_col: str = "id"
) -> int:
    """Elimina filas (en realidad las "blanquea" via batchUpdate clear) que
    matchean predicate. Devuelve cuántas filas se afectaron.

    Estrategia: leer todo, identificar índices de filas (offset +2 por
    headers), llamar values:batchClear con los rangos por fila.
    """
    tok = _jwt.get_access_token()
    r = _retry_get(
        _api(f"values/{sheet_name}!A1:ZZ"),
        headers={"Authorization": f"Bearer {tok}"},
        timeout=30,
    )
    r.raise_for_status()
    rows = r.json().get("values") or []
    if len(rows) < 2:
        return 0
    headers = rows[0]
    ranges = []
    for i, row in enumerate(rows[1:], start=2):
        d = {h: (row[j] if j < len(row) else "") for j, h in enumerate(headers)}
        if predicate(d):
            ranges.append(f"{sheet_name}!A{i}:ZZ{i}")
    if not ranges:
        return 0
    rr = requests.post(
        _api("values:batchClear"),
        headers={
            "Authorization": f"Bearer {tok}",
            "Content-Type": "application/json",
        },
        json={"ranges": ranges},
        timeout=30,
    )
    rr.raise_for_status()
    return len(ranges)
