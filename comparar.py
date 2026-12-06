"""Compara las 3 variantes fijadas de antemano, en el mismo periodo y con los mismos costos.

Uso:  python comparar.py         -> últimos 730 días
      python comparar.py 1095    -> últimos 3 años
"""
import sys
from datetime import datetime, timedelta, timezone

import config
from backtest import simular
from datos import filtrar_horario_regular, obtener_velas

VARIANTES = [
    # nombre, minutos de vela, media rápida, media lenta, solo horario regular
    ("Actual: 15 min 20/50 todo el día", 15, 20, 50, False),
    ("A: 15 min 20/50 horario regular", 15, 20, 50, True),
    ("B: diario 50/200", 1440, 50, 200, False),
]

if __name__ == "__main__":
    dias = int(sys.argv[1]) if len(sys.argv) > 1 else 730
    inicio = datetime.now(timezone.utc) - timedelta(days=dias)
    monto = config.MONTO_POR_OPERACION

    filas = []
    hold = None
    caida_hold = None
    for nombre, minutos, rapida, lenta, regular in VARIANTES:
        print(f"Descargando datos para: {nombre} ...")
        calentamiento = 320 if minutos >= 1440 else 10
        df = obtener_velas(config.SIMBOLO, minutos, inicio - timedelta(days=calentamiento))
        if df.empty:
            sys.exit("No llegaron datos. Revisa tus claves de Alpaca en el archivo .env")
        if regular:
            df = filtrar_horario_regular(df)
        r = simular(df, rapida, lenta, monto, 0.0, config.DESLIZAMIENTO_PCT, inicio=inicio)
        hold = r["rend_comprar_y_mantener"]
        caida_hold = r["caida_max_pct_hold"]
        filas.append((nombre, r))

    print(f"\n{config.SIMBOLO} | últimos {dias} días | {monto:.2f} USD por entrada | sin comisión\n")
    print(f"{'Variante':<34}{'Ops':>5}{'Ganad.':>8}{'Resultado':>11}{'Caída máx':>11}")
    print("-" * 69)
    for nombre, r in filas:
        print(f"{nombre:<34}{r['operaciones']:>5}{r['pct_ganadoras']:>8.0%}"
              f"{r['rend_estrategia']:>+11.2%}{r['caida_max_pct']:>11.1%}")
    print("-" * 69)
    print(f"{'Comprar y mantener ' + config.SIMBOLO:<34}{'1':>5}{'':>8}{hold:>+11.2%}{caida_hold:>11.1%}")
    print("\n'Resultado' = ganancia o pérdida neta sobre el monto por entrada.")
    print("'Caída máx' = lo máximo que llegó a caer desde su punto más alto (vela a vela).")
    print("Una variante solo vale la pena si supera claramente a 'Comprar y mantener'.")
