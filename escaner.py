"""Escáner de EUR/USD (velas de 1 hora) con probabilidades MEDIDAS en datos reales.

Qué hace:
  1. Revisa las últimas velas cerradas de EUR/USD y detecta patrones clásicos.
  2. Para cada patrón, muestra qué pasó HISTÓRICAMENTE (2018-2023, datos de HistData)
     las 4 horas siguientes: % de aciertos, pips promedio después de costo y margen de error.
  3. Solo dice "VENTAJA" si el resultado después de costo es positivo con 95 % de confianza
     Y se mantiene en las dos mitades del periodo (2018-2020 y 2021-2023).

Uso:  python escaner.py          -> escanea una vez
      python escaner.py vivo     -> repite cada hora (Ctrl + C para salir)
Requiere los CSV de HistData en la carpeta datos_forex.
"""
import math
import os
import sys
import time

import numpy as np
import pandas as pd

from forex_backtest import PIP, cargar_histdata, descargar_eurusd

HORIZONTE = 4          # velas (horas) hacia adelante que se miden
COSTO_PIPS = 2.0       # spread + deslizamiento
CACHE = os.path.join("datos_forex", "eurusd_h1_cache.csv")
VELAS_A_MOSTRAR = 3

NOMBRES = {
    "pin_alcista": ("Pin bar alcista", +1), "pin_bajista": ("Pin bar bajista", -1),
    "envolvente_alcista": ("Envolvente alcista", +1), "envolvente_bajista": ("Envolvente bajista", -1),
    "rsi_sobreventa": ("RSI < 30 (sobreventa)", +1), "rsi_sobrecompra": ("RSI > 70 (sobrecompra)", -1),
    "ruptura_max_24h": ("Cierre sobre máximo 24 h", +1), "ruptura_min_24h": ("Cierre bajo mínimo 24 h", -1),
    "tres_alcistas": ("3 velas alcistas seguidas", +1), "tres_bajistas": ("3 velas bajistas seguidas", -1),
}


def detectar_patrones(df: pd.DataFrame) -> pd.DataFrame:
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    cuerpo = (c - o).abs()
    rango = (h - l).replace(0, np.nan)
    mecha_inf = np.minimum(o, c) - l
    mecha_sup = h - np.maximum(o, c)
    p = pd.DataFrame(index=df.index)

    p["pin_alcista"] = (mecha_inf >= 2 * cuerpo) & (mecha_inf >= 0.6 * rango) & (c >= l + 0.66 * rango)
    p["pin_bajista"] = (mecha_sup >= 2 * cuerpo) & (mecha_sup >= 0.6 * rango) & (c <= h - 0.66 * rango)

    o1, c1 = o.shift(1), c.shift(1)
    p["envolvente_alcista"] = (c1 < o1) & (c > o) & (c >= o1) & (o <= c1)
    p["envolvente_bajista"] = (c1 > o1) & (c < o) & (c <= o1) & (o >= c1)

    delta = c.diff()
    sube = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    baja = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + sube / baja.replace(0, np.nan))
    p["rsi_sobreventa"] = rsi < 30
    p["rsi_sobrecompra"] = rsi > 70

    p["ruptura_max_24h"] = c > h.shift(1).rolling(24).max()
    p["ruptura_min_24h"] = c < l.shift(1).rolling(24).min()

    verde, roja = c > o, c < o
    p["tres_alcistas"] = verde & verde.shift(1, fill_value=False) & verde.shift(2, fill_value=False)
    p["tres_bajistas"] = roja & roja.shift(1, fill_value=False) & roja.shift(2, fill_value=False)
    return p.fillna(False).astype(bool)


def movimiento_futuro(df: pd.DataFrame) -> pd.Series:
    """Pips que se movió el precio HORIZONTE velas después del cierre de cada vela."""
    return (df["close"].shift(-HORIZONTE) - df["close"]) / PIP


def wilson(aciertos: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    z, p = 1.96, aciertos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centro - margen, centro + margen


def estadisticas(hist: pd.DataFrame, patrones: pd.DataFrame) -> dict:
    mov = movimiento_futuro(hist)
    mitad = hist.index[len(hist) // 2]
    base_sube = (mov.dropna() > 0).mean()
    tabla = {}
    for clave, (_, direccion) in NOMBRES.items():
        m = (mov[patrones[clave]] * direccion).dropna()
        n = len(m)
        if n < 30:
            tabla[clave] = None
            continue
        neto = m - COSTO_PIPS
        aciertos = int((m > 0).sum())
        lo, hi = wilson(aciertos, n)
        err = 1.96 * neto.std(ddof=1) / math.sqrt(n)
        primera, segunda = neto[neto.index < mitad].mean(), neto[neto.index >= mitad].mean()
        ventaja = (neto.mean() - err > 0) and primera > 0 and segunda > 0
        tabla[clave] = {
            "n": n, "acierto": aciertos / n, "ic": (lo, hi),
            "base": base_sube if direccion > 0 else 1 - base_sube,
            "neto": neto.mean(), "err": err, "mitades": (primera, segunda), "ventaja": ventaja,
        }
    return tabla


def cargar_historia() -> pd.DataFrame:
    if os.path.exists(CACHE):
        df = pd.read_csv(CACHE, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True).tz_convert("Europe/London")
        return df
    print("Primera vez: leyendo HistData (se guarda una copia para que la próxima sea rápida)...")
    df = cargar_histdata()
    df.to_csv(CACHE)
    return df


def imprimir_tabla(tabla: dict) -> None:
    print(f"\nEstadística histórica EUR/USD 1 h (2018-2023) · resultado a {HORIZONTE} h · costo {COSTO_PIPS} pips")
    print(f"{'Patrón':<28}{'Veces':>6}{'Acierto':>9}{'(95%)':>14}{'Azar':>6}{'Pips netos':>15}  Veredicto")
    print("-" * 96)
    for clave, (nombre, _) in NOMBRES.items():
        e = tabla[clave]
        if e is None:
            print(f"{nombre:<28}  muy pocos casos")
            continue
        ic = f"{e['ic'][0]:.0%}-{e['ic'][1]:.0%}"
        pips = f"{e['neto']:+.1f} ±{e['err']:.1f}"
        ver = "VENTAJA" if e["ventaja"] else "sin ventaja"
        print(f"{nombre:<28}{e['n']:>6}{e['acierto']:>9.0%}{ic:>14}{e['base']:>6.0%}{pips:>15}  {ver}")
    print("-" * 96)
    print("'Acierto' = % de veces que el precio fue en la dirección del patrón 4 h después.")
    print("'Azar' = % que se obtiene sin ningún patrón. 'Pips netos' = promedio después del costo,")
    print("con su margen de error. Con 10 patrones, 1 puede parecer bueno solo por casualidad.")


def escanear(tabla: dict) -> None:
    print("\nDescargando velas recientes de EUR/USD...")
    reciente = descargar_eurusd()
    pat = detectar_patrones(reciente)
    ultimas = pat.iloc[-(VELAS_A_MOSTRAR + 1):-1]  # la última puede estar en formación
    print(f"\n==== ESCANEO · últimas {VELAS_A_MOSTRAR} velas cerradas (hora Colombia) ====")
    for t, fila in ultimas.iterrows():
        precio = reciente.loc[t, "close"]
        hora = t.tz_convert("America/Bogota").strftime("%a %d-%b %H:%M")
        activos = [k for k, v in fila.items() if v]
        if not activos:
            print(f"{hora}  {precio:.5f}  sin patrones")
            continue
        for k in activos:
            nombre, d = NOMBRES[k]
            e = tabla.get(k)
            lado = "COMPRA" if d > 0 else "VENTA"
            if e is None:
                print(f"{hora}  {precio:.5f}  {nombre} -> {lado}: sin historia suficiente")
                continue
            ver = "VENTAJA medida" if e["ventaja"] else "SIN ventaja: no operar por esto"
            print(f"{hora}  {precio:.5f}  {nombre} -> {lado} | acierto histórico {e['acierto']:.0%} "
                  f"(azar {e['base']:.0%}) | {e['neto']:+.1f} pips netos | {ver}")
    print("\nNo es asesoría financiera. Es estadística del pasado; el futuro puede ser distinto.")


if __name__ == "__main__":
    hist = cargar_historia()
    tabla = estadisticas(hist, detectar_patrones(hist))
    imprimir_tabla(tabla)
    escanear(tabla)
    if len(sys.argv) > 1 and sys.argv[1] == "vivo":
        while True:
            try:
                time.sleep(3600)
                escanear(tabla)
            except KeyboardInterrupt:
                break
