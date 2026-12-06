"""Prueba la estrategia contra datos históricos reales.

Uso:
    python backtest.py              -> últimos 365 días
    python backtest.py 730          -> últimos 730 días
    python backtest.py 365 4.4      -> con comisión de 4.4 USD por operación (tipo trii)
"""
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

import config
from estrategia import posicion_deseada


def simular(df: pd.DataFrame, rapida: int, lenta: int, monto: float,
            comision_usd: float, deslizamiento_pct: float, inicio=None) -> dict:
    """inicio: fecha desde la que se evalúa (los datos anteriores solo calientan las medias)."""
    pos = posicion_deseada(df, rapida, lenta).fillna(0)
    # Se decide al cierre de una vela y se opera en la siguiente (sin mirar el futuro)
    pos_ejecutada = pos.shift(1).fillna(0)
    rend = df["close"].pct_change().fillna(0)
    if inicio is not None:
        mascara = df.index >= inicio
        df, pos_ejecutada, rend = df[mascara], pos_ejecutada[mascara], rend[mascara]
        rend.iloc[0] = 0.0

    # Caída máxima real (vela a vela, incluyendo pérdidas aún no cerradas)
    cambios = pos_ejecutada.diff().abs().fillna(pos_ejecutada.iloc[0])
    costo_pct = cambios * (deslizamiento_pct + comision_usd / monto)
    curva = (1 + (pos_ejecutada * rend - costo_pct).clip(lower=-1)).cumprod()
    curva_hold = (1 + rend).cumprod()
    caida_estrategia = float((curva / curva.cummax() - 1).min())
    caida_hold = float((curva_hold / curva_hold.cummax() - 1).min())

    # Cada operación invierte un monto fijo en USD (entrada + salida = 2 comisiones)
    entradas = (pos_ejecutada.diff() == 1) | ((pos_ejecutada == 1) & (pos_ejecutada.index == pos_ejecutada.index[0]))
    id_op = entradas.cumsum().where(pos_ejecutada == 1)
    rend_bruto = rend.groupby(id_op).apply(lambda r: (1 + r).prod() - 1)
    costo_por_op = 2 * comision_usd + 2 * deslizamiento_pct * monto
    pnl = monto * rend_bruto - costo_por_op  # USD por operación

    acumulado = pnl.cumsum()
    caida_max_usd = float((acumulado - acumulado.cummax().clip(lower=0)).min()) if len(pnl) else 0.0
    n_ops = len(pnl)
    total = float(pnl.sum())

    return {
        "velas": len(df),
        "desde": df.index[0], "hasta": df.index[-1],
        "rend_estrategia": total / monto,
        "rend_comprar_y_mantener": float((1 + rend).prod() - 1),
        "caida_maxima_usd": min(caida_max_usd, 0.0),
        "caida_max_pct": caida_estrategia,
        "caida_max_pct_hold": caida_hold,
        "operaciones": n_ops,
        "pct_ganadoras": float((pnl > 0).mean()) if n_ops else 0.0,
        "ganancia_usd_con_monto": total,
        "costos_totales_usd": costo_por_op * n_ops,
    }


def imprimir(r: dict, monto: float, comision: float) -> None:
    print("\n========= RESULTADO DEL BACKTEST =========")
    print(f"Periodo:            {r['desde']:%Y-%m-%d} -> {r['hasta']:%Y-%m-%d} ({r['velas']} velas)")
    print(f"Monto por entrada:  {monto:.2f} USD   Comisión: {comision:.2f} USD/operación")
    print(f"Operaciones:        {r['operaciones']}   Ganadoras: {r['pct_ganadoras']:.0%}")
    print(f"Estrategia:         {r['rend_estrategia']:+.2%} sobre el monto por entrada")
    print(f"Comprar y mantener: {r['rend_comprar_y_mantener']:+.2%}")
    print(f"Ganancia neta:      {r['ganancia_usd_con_monto']:+.2f} USD")
    print(f"Peor racha:         {r['caida_maxima_usd']:.2f} USD")
    print(f"Costos pagados:     {r['costos_totales_usd']:.2f} USD (comisión + deslizamiento)")
    print("==========================================")
    if r["rend_estrategia"] < r["rend_comprar_y_mantener"]:
        print("La estrategia NO le gana a simplemente comprar y mantener el índice.")
    else:
        print("Le gana a comprar y mantener en este periodo. Ojo: el pasado no garantiza el futuro.")


if __name__ == "__main__":
    dias = int(sys.argv[1]) if len(sys.argv) > 1 else 365
    comision = float(sys.argv[2]) if len(sys.argv) > 2 else config.COMISION_FIJA_USD

    from datos import filtrar_horario_regular, obtener_velas
    inicio = datetime.now(timezone.utc) - timedelta(days=dias)
    calentamiento = 320 if config.MINUTOS_VELA >= 1440 else 10  # días extra para las medias
    print(f"Descargando {dias} días de velas de {config.MINUTOS_VELA} min de {config.SIMBOLO}...")
    df = obtener_velas(config.SIMBOLO, config.MINUTOS_VELA, inicio - timedelta(days=calentamiento))
    if df.empty:
        sys.exit("No llegaron datos. Revisa tus claves de Alpaca en el archivo .env")
    if config.SOLO_HORARIO_REGULAR and config.MINUTOS_VELA < 1440:
        df = filtrar_horario_regular(df)

    r = simular(df, config.SMA_RAPIDA, config.SMA_LENTA, config.MONTO_POR_OPERACION,
                comision, config.DESLIZAMIENTO_PCT, inicio=inicio)
    imprimir(r, config.MONTO_POR_OPERACION, comision)
