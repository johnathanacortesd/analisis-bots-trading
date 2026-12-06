"""Backtest de la "ruptura de Londres" en EUR/USD, con reglas fijadas ANTES de ver resultados.

Reglas (hora de Londres, se ajusta sola al horario de verano):
  1. Rango asiático: máximo y mínimo de las velas de 00:00 a 07:59.
  2. De 08:00 a 11:59 se busca la ruptura: si el precio supera el máximo -> compra;
     si rompe el mínimo -> venta. Una sola operación por día.
  3. Stop loss: el otro extremo del rango.  Objetivo: misma distancia (1 a 1).
  4. Si a las 16:00 no tocó ni stop ni objetivo, se cierra a precio de mercado.
  5. Tamaño: se arriesga un % fijo de la cuenta. Si ni el lote mínimo (0,01)
     cabe dentro de ese riesgo, la operación NO se hace (regla de gestión de riesgo).

Datos: velas de 1 hora de Yahoo Finance (últimos ~2 años, gratis, sin librerías extra).
Uso:   python forex_backtest.py                  -> últimos 2 años (Yahoo), cuenta 69 USD, riesgo 1 %
       python forex_backtest.py 69 2             -> cuenta 69 USD, riesgo 2 %
       python forex_backtest.py 69 1 historico   -> usa los CSV de HistData de la carpeta datos_forex
"""
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

PIP = 0.0001
USD_POR_PIP_LOTE = 10.0      # 1 lote estándar de EUR/USD = 10 USD por pip
LOTE_MINIMO = 0.01           # micro lote
COSTO_PIPS = 2.0             # spread + deslizamiento por operación (ida y vuelta)
ZONA = "Europe/London"


def descargar_eurusd() -> pd.DataFrame:
    """Descarga velas de 1 h directamente de Yahoo Finance (sin librerías extra)."""
    import requests
    fin = datetime.now(timezone.utc)
    inicio = fin - timedelta(days=725)
    url = "https://query1.finance.yahoo.com/v8/finance/chart/EURUSD=X"
    params = {"interval": "1h", "period1": int(inicio.timestamp()), "period2": int(fin.timestamp())}
    try:
        r = requests.get(url, params=params, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")},
                          index=pd.to_datetime(res["timestamp"], unit="s", utc=True))
    except Exception as e:
        sys.exit(f"No llegaron datos de Yahoo ({e}). Revisa tu internet e inténtalo en unos minutos.")
    df = df.dropna()
    if df.empty:
        sys.exit("Yahoo respondió sin datos. Inténtalo de nuevo en unos minutos.")
    return df.tz_convert(ZONA).sort_index()


def cargar_histdata(carpeta: str = "datos_forex") -> pd.DataFrame:
    """Lee los CSV de HistData (velas de 1 min, hora EST fija) y arma velas de 1 hora."""
    import glob
    import os
    archivos = sorted(glob.glob(os.path.join(carpeta, "**", "DAT_ASCII_EURUSD_M1_*.csv"), recursive=True))
    if not archivos:
        sys.exit(f"No encontré archivos DAT_ASCII_EURUSD_M1_*.csv dentro de la carpeta '{carpeta}'.")
    partes = []
    for a in archivos:
        print(f"  leyendo {os.path.basename(a)} ...")
        d = pd.read_csv(a, sep=";", header=None, names=["t", "open", "high", "low", "close", "vol"])
        d.index = pd.to_datetime(d["t"], format="%Y%m%d %H%M%S").dt.tz_localize("Etc/GMT+5")
        partes.append(d[["open", "high", "low", "close"]])
    m1 = pd.concat(partes).sort_index()
    m1 = m1[~m1.index.duplicated()]
    h1 = m1.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return h1.tz_convert(ZONA)


def operaciones_del_periodo(df: pd.DataFrame) -> pd.DataFrame:
    """Aplica las reglas día por día. Resultado en 'R' (1R = lo que se arriesga)."""
    filas = []
    for dia, velas in df.groupby(df.index.date):
        if velas.index[0].weekday() >= 5:
            continue
        h = velas.index.hour
        asia = velas[h < 8]
        if len(asia) < 6:
            continue
        maximo, minimo = asia["high"].max(), asia["low"].min()
        rango_pips = (maximo - minimo) / PIP
        if rango_pips < 5:
            continue

        busqueda = velas[(h >= 8) & (h < 12)]
        lado, entrada, inicio_op = None, None, None
        for t, v in busqueda.iterrows():
            rompe_arriba, rompe_abajo = v["high"] > maximo, v["low"] < minimo
            if rompe_arriba and rompe_abajo:
                break                      # vela ambigua: no se opera ese día
            if rompe_arriba:
                lado, entrada, inicio_op = "COMPRA", maximo, t
                break
            if rompe_abajo:
                lado, entrada, inicio_op = "VENTA", minimo, t
                break
        if lado is None:
            continue

        stop = minimo if lado == "COMPRA" else maximo
        riesgo = abs(entrada - stop)
        objetivo = entrada + riesgo if lado == "COMPRA" else entrada - riesgo

        resto = velas[(velas.index >= inicio_op) & (velas.index.hour < 16)]
        salida, motivo = None, "cierre 16:00"
        for t, v in resto.iterrows():
            toca_stop = v["low"] <= stop if lado == "COMPRA" else v["high"] >= stop
            toca_obj = v["high"] >= objetivo if lado == "COMPRA" else v["low"] <= objetivo
            if toca_stop:                  # si toca ambos en la misma vela, se asume lo peor
                salida, motivo = stop, "stop"
                break
            if toca_obj:
                salida, motivo = objetivo, "objetivo"
                break
        if salida is None:
            salida = resto["close"].iloc[-1] if not resto.empty else entrada

        movimiento = (salida - entrada) if lado == "COMPRA" else (entrada - salida)
        pips_netos = movimiento / PIP - COSTO_PIPS
        stop_pips = riesgo / PIP
        filas.append({"fecha": dia, "lado": lado, "stop_pips": stop_pips,
                      "pips_netos": pips_netos, "R": pips_netos / stop_pips, "salida": motivo})
    return pd.DataFrame(filas)


def simular_cuenta(ops: pd.DataFrame, capital: float, riesgo_pct: float) -> dict:
    saldo, pico, peor_caida = capital, capital, 0.0
    hechas = omitidas = 0
    for _, op in ops.iterrows():
        riesgo_usd = saldo * riesgo_pct / 100
        lotes = int(riesgo_usd / (op["stop_pips"] * USD_POR_PIP_LOTE) / LOTE_MINIMO) * LOTE_MINIMO
        if lotes < LOTE_MINIMO:
            omitidas += 1
            continue
        saldo += op["pips_netos"] * USD_POR_PIP_LOTE * lotes
        hechas += 1
        pico = max(pico, saldo)
        peor_caida = min(peor_caida, saldo / pico - 1)
    return {"saldo": saldo, "hechas": hechas, "omitidas": omitidas, "caida": peor_caida}


if __name__ == "__main__":
    capital = float(sys.argv[1]) if len(sys.argv) > 1 else 69.0
    riesgo_pct = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0

    if len(sys.argv) > 3 and sys.argv[3].lower().startswith("hist"):
        print("Leyendo datos históricos de HistData...")
        df = cargar_histdata()
    else:
        print("Descargando velas de 1 hora de EUR/USD (≈2 años)...")
        df = descargar_eurusd()
    ops = operaciones_del_periodo(df)
    if ops.empty:
        sys.exit("No se generaron operaciones con estos datos.")

    n = len(ops)
    ganadas = (ops["R"] > 0).mean()
    esperanza = ops["R"].mean()
    curva_r = ops["R"].cumsum()
    peor_racha_r = (curva_r - curva_r.cummax()).min()
    stop_tipico = ops["stop_pips"].median()
    stop_max_permitido = capital * riesgo_pct / 100 / (USD_POR_PIP_LOTE * LOTE_MINIMO)
    cuenta = simular_cuenta(ops, capital, riesgo_pct)

    print("\n========= RUPTURA DE LONDRES · EUR/USD =========")
    print(f"Periodo:              {ops['fecha'].iloc[0]} -> {ops['fecha'].iloc[-1]}")
    print(f"Costo por operación:  {COSTO_PIPS} pips (spread + deslizamiento)")
    print("\n-- ¿La estrategia tiene ventaja? (sin importar el capital) --")
    print(f"Señales:              {n}")
    print(f"Ganadoras:            {ganadas:.0%}")
    print(f"Resultado promedio:   {esperanza:+.3f} R por operación")
    print(f"Total acumulado:      {ops['R'].sum():+.1f} R")
    print(f"Peor racha:           {peor_racha_r:.1f} R")
    print(f"Salidas:              " + ", ".join(f"{k} {v}" for k, v in ops['salida'].value_counts().items()))
    por_anio = ops.groupby(pd.to_datetime(ops["fecha"]).dt.year)["R"].agg(["count", "mean", "sum"])
    print("\n   Año   Ops   Promedio R   Total R")
    for anio, f in por_anio.iterrows():
        print(f"   {anio}  {int(f['count']):>4}   {f['mean']:>+9.3f}   {f['sum']:>+7.1f}")
    print(f"\n-- Con tu cuenta: {capital:.0f} USD, riesgo {riesgo_pct:g}% --")
    print(f"Stop típico (mediana): {stop_tipico:.0f} pips")
    print(f"Stop máximo que te permite el riesgo con 0,01 lotes: {stop_max_permitido:.1f} pips")
    print(f"Operaciones posibles: {cuenta['hechas']}   Omitidas por capital: {cuenta['omitidas']}")
    print(f"Saldo final:          {cuenta['saldo']:.2f} USD ({cuenta['saldo'] / capital - 1:+.1%})")
    print(f"Caída máxima:         {cuenta['caida']:.1%}")
    print("================================================")
    if esperanza <= 0:
        print("Resultado promedio negativo o cero: la estrategia NO tiene ventaja después de costos.")
    else:
        print("Resultado promedio positivo en este periodo. Antes de creerle: ¿son suficientes")
        print("operaciones? ¿se mantiene en todos los años? Pruébalo en demo.")
