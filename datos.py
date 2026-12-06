"""Descarga de velas reales desde Alpaca (feed IEX, gratuito)."""
from datetime import datetime, timedelta, timezone

import pandas as pd
from alpaca.data.enums import DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

import config


def cliente_datos() -> StockHistoricalDataClient:
    return StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)


def obtener_velas(simbolo: str, minutos: int, desde: datetime, hasta: datetime | None = None) -> pd.DataFrame:
    """minutos=1440 (o más) significa velas diarias."""
    marco = TimeFrame.Day if minutos >= 1440 else TimeFrame(minutos, TimeFrameUnit.Minute)
    req = StockBarsRequest(
        symbol_or_symbols=simbolo,
        timeframe=marco,
        start=desde,
        end=hasta,
        feed=DataFeed.IEX,
    )
    df = cliente_datos().get_stock_bars(req).df
    if df.empty:
        return df
    if isinstance(df.index, pd.MultiIndex):
        df = df.xs(simbolo, level="symbol")
    return df.sort_index()


def filtrar_horario_regular(df: pd.DataFrame) -> pd.DataFrame:
    """Deja solo velas de 9:30 a 16:00 hora de Nueva York (quita madrugada y noche)."""
    if df.empty:
        return df
    hora_ny = df.index.tz_convert("America/New_York")
    minutos = hora_ny.hour * 60 + hora_ny.minute
    return df[(minutos >= 9 * 60 + 30) & (minutos < 16 * 60)]


def solo_velas_cerradas(df: pd.DataFrame, minutos: int) -> pd.DataFrame:
    """Quita la última vela si todavía está en formación (evita decidir con datos a medias)."""
    if df.empty:
        return df
    ahora = datetime.now(timezone.utc)
    cierre_ultima = df.index[-1] + timedelta(minutes=minutos)
    return df.iloc[:-1] if cierre_ultima > ahora else df
