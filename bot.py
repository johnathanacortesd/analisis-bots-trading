"""Bot de trading en PAPER (dinero simulado, precios reales) con Alpaca.

Uso:  python bot.py
Déjalo corriendo. Opera solo con el mercado de EE. UU. abierto
(8:30 a.m. - 3:00 p.m. hora Colombia, lunes a viernes).
Para detenerlo: Ctrl + C
"""
import csv
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

import config
from datos import filtrar_horario_regular, obtener_velas, solo_velas_cerradas
from estrategia import senal_actual

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(config.ARCHIVO_EVENTOS, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("bot")

# paper=True está fijo a propósito: este bot NO opera dinero real.
trading = TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True)


def registrar_operacion(accion: str, detalle: str, precio: float) -> None:
    nuevo = not os.path.exists(config.ARCHIVO_OPERACIONES)
    with open(config.ARCHIVO_OPERACIONES, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha_hora", "simbolo", "accion", "precio_ref", "detalle"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), config.SIMBOLO, accion, f"{precio:.2f}", detalle])


def tengo_posicion() -> bool:
    try:
        return float(trading.get_open_position(config.SIMBOLO).qty) > 0
    except Exception:
        return False


def ciclo() -> None:
    dias = 320 if config.MINUTOS_VELA >= 1440 else 10
    desde = datetime.now(timezone.utc) - timedelta(days=dias)
    df = obtener_velas(config.SIMBOLO, config.MINUTOS_VELA, desde)
    if config.SOLO_HORARIO_REGULAR and config.MINUTOS_VELA < 1440:
        df = filtrar_horario_regular(df)
    df = solo_velas_cerradas(df, config.MINUTOS_VELA)
    if df.empty:
        log.warning("Sin datos de velas.")
        return
    senal = senal_actual(df, config.SMA_RAPIDA, config.SMA_LENTA)
    precio = float(df["close"].iloc[-1])
    posicion = tengo_posicion()
    log.info(f"Precio {precio:.2f} | señal {senal} | posición abierta: {posicion}")

    if senal == "COMPRADO" and not posicion:
        orden = trading.submit_order(MarketOrderRequest(
            symbol=config.SIMBOLO, notional=config.MONTO_POR_OPERACION,
            side=OrderSide.BUY, time_in_force=TimeInForce.DAY))
        log.info(f"COMPRA enviada: {config.MONTO_POR_OPERACION} USD (orden {orden.id})")
        registrar_operacion("COMPRA", f"{config.MONTO_POR_OPERACION} USD", precio)
    elif senal == "FUERA" and posicion:
        trading.close_position(config.SIMBOLO)
        log.info("VENTA enviada: se cierra la posición.")
        registrar_operacion("VENTA", "cierre total", precio)


def segundos_hasta_proxima_vela() -> float:
    ahora = datetime.now(timezone.utc)
    m = min(config.MINUTOS_VELA, 15)  # con velas diarias revisa cada 15 min
    proxima = ahora.replace(second=0, microsecond=0) + timedelta(minutes=m - ahora.minute % m)
    return (proxima - ahora).total_seconds() + 15  # 15 s de margen para que la vela cierre


def main() -> None:
    log.info(f"Bot iniciado (PAPER) | {config.SIMBOLO} | velas {config.MINUTOS_VELA} min | "
             f"SMA {config.SMA_RAPIDA}/{config.SMA_LENTA} | {config.MONTO_POR_OPERACION} USD por entrada")
    ultimo_reporte = None
    while True:
        try:
            reloj = trading.get_clock()
            if reloj.is_open:
                ciclo()
                time.sleep(segundos_hasta_proxima_vela())
                continue

            # Mercado cerrado: reporte del día (una vez) y esperar
            hoy = date.today().isoformat()
            if ultimo_reporte != hoy and os.path.exists(config.ARCHIVO_EVENTOS) and config.ANTHROPIC_API_KEY:
                if any(l.startswith(hoy) for l in open(config.ARCHIVO_EVENTOS, encoding="utf-8")):
                    from reporte import generar_reporte
                    patrimonio = trading.get_account().equity
                    log.info(f"Reporte guardado: {generar_reporte(hoy, f'{patrimonio} USD')}")
                ultimo_reporte = hoy
            espera = (reloj.next_open - reloj.timestamp).total_seconds()
            log.info(f"Mercado cerrado. Abre {reloj.next_open:%Y-%m-%d %H:%M} (hora NY).")
            time.sleep(max(60, min(espera, 3600)))
        except KeyboardInterrupt:
            log.info("Bot detenido por el usuario.")
            break
        except Exception as e:
            log.error(f"Error: {e}. Reintento en 60 s.")
            time.sleep(60)


if __name__ == "__main__":
    main()
