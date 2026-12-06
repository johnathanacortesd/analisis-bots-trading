"""Ejercicio: consumir la API REST de Alpaca SIN librerías especiales, solo con `requests`.

Muestra los conceptos que suelen preguntar en entrevistas:
  - método HTTP (GET), URL base y endpoint
  - autenticación por encabezados (headers)
  - parámetros de consulta (query params)
  - códigos de estado (200, 401, 403, 422, 429) y manejo de errores
  - lectura de JSON y paginación con next_page_token
  - conversión del resultado a un DataFrame de pandas

Uso:  python ejercicio_rest.py
"""
import sys

import pandas as pd
import requests

import config

URL_CUENTA = "https://paper-api.alpaca.markets"     # API de trading (cuenta paper)
URL_DATOS = "https://data.alpaca.markets"           # API de datos de mercado
ENCABEZADOS = {
    "APCA-API-KEY-ID": config.ALPACA_API_KEY,
    "APCA-API-SECRET-KEY": config.ALPACA_SECRET_KEY,
    "Accept": "application/json",
}

MENSAJES = {
    401: "401 No autorizado: las claves están mal o faltan.",
    403: "403 Prohibido: las claves no tienen permiso (¿son de Live y no de Paper?).",
    422: "422 Parámetros inválidos: revisa fechas o símbolo.",
    429: "429 Demasiadas peticiones: superaste el límite, espera un momento.",
}


def get(url: str, params: dict | None = None) -> dict:
    """Hace un GET y devuelve el JSON, o explica el error según el código de estado."""
    r = requests.get(url, headers=ENCABEZADOS, params=params, timeout=20)
    print(f"GET {r.url}\n -> estado {r.status_code}")
    if r.status_code != 200:
        sys.exit(MENSAJES.get(r.status_code, f"Error {r.status_code}: {r.text[:200]}"))
    return r.json()


def ver_cuenta() -> None:
    cuenta = get(f"{URL_CUENTA}/v2/account")
    print(f"   Estado: {cuenta['status']} | Patrimonio: {cuenta['equity']} USD | "
          f"Poder de compra: {cuenta['buying_power']} USD\n")


def velas_diarias(simbolo: str, desde: str) -> pd.DataFrame:
    """Descarga velas diarias pidiendo de a 100 para practicar la paginación."""
    filas, token, pagina = [], None, 0
    while True:
        params = {"timeframe": "1Day", "start": desde, "feed": "iex", "limit": 100}
        if token:
            params["page_token"] = token
        datos = get(f"{URL_DATOS}/v2/stocks/{simbolo}/bars", params)
        pagina += 1
        filas += datos.get("bars") or []
        token = datos.get("next_page_token")
        print(f"   página {pagina}: {len(datos.get('bars') or [])} velas")
        if not token:
            break
    df = pd.DataFrame(filas).rename(columns={"t": "fecha", "o": "apertura", "h": "maximo",
                                             "l": "minimo", "c": "cierre", "v": "volumen"})
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df.set_index("fecha")[["apertura", "maximo", "minimo", "cierre", "volumen"]]


if __name__ == "__main__":
    print("== 1. Datos de la cuenta paper ==")
    ver_cuenta()
    print("== 2. Velas diarias de SPY con paginación ==")
    df = velas_diarias("SPY", "2025-01-01")
    print(f"\nTotal: {len(df)} velas\n")
    print(df.tail())
    print(f"\nRendimiento en el periodo: {df['cierre'].iloc[-1] / df['cierre'].iloc[0] - 1:+.2%}")
