"""La estrategia, separada del resto para poder probarla y cambiarla fácil.

Regla: si la media móvil rápida está por encima de la lenta -> estar comprado.
        si está por debajo -> estar fuera (en efectivo).
Es una estrategia de tendencia clásica. NO está garantizado que gane;
para eso existe el backtest y la fase de paper trading.
"""
import pandas as pd


def calcular_indicadores(df: pd.DataFrame, rapida: int, lenta: int) -> pd.DataFrame:
    df = df.copy()
    df["sma_rapida"] = df["close"].rolling(rapida).mean()
    df["sma_lenta"] = df["close"].rolling(lenta).mean()
    return df


def posicion_deseada(df: pd.DataFrame, rapida: int, lenta: int) -> pd.Series:
    """1 = comprado, 0 = fuera, para cada vela (NaN mientras no hay datos suficientes)."""
    df = calcular_indicadores(df, rapida, lenta)
    pos = (df["sma_rapida"] > df["sma_lenta"]).astype(float)
    pos[df["sma_lenta"].isna()] = float("nan")
    return pos


def senal_actual(df: pd.DataFrame, rapida: int, lenta: int) -> str:
    """Devuelve 'COMPRADO', 'FUERA' o 'SIN_DATOS' según la última vela cerrada."""
    pos = posicion_deseada(df, rapida, lenta).dropna()
    if pos.empty:
        return "SIN_DATOS"
    return "COMPRADO" if pos.iloc[-1] == 1 else "FUERA"
