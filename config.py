"""Configuración del bot. Cambia los valores aquí, no en el resto del código."""
import os
from dotenv import load_dotenv

load_dotenv()

# --- Claves (se leen del archivo .env, nunca las escribas aquí) ---
ALPACA_API_KEY = os.getenv("ALPACA_API_KEY", "")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# --- Qué opera ---
SIMBOLO = "SPY"            # ETF del S&P 500: muy líquido, ideal para aprender
MINUTOS_VELA = 15          # tamaño de cada vela (1440 = velas diarias)
SOLO_HORARIO_REGULAR = False  # True = ignora velas de madrugada/noche (no aplica a diarias)
MONTO_POR_OPERACION = 1.0  # USD por entrada (Alpaca permite fracciones desde 1 USD)

# --- Estrategia: cruce de medias móviles (solo compra, sin apalancamiento) ---
SMA_RAPIDA = 20
SMA_LENTA = 50

# --- Costos para el backtest (para ver el efecto real de las comisiones) ---
# Alpaca: 0 comisión. trii: ~17.700 COP con IVA ≈ 4.4 USD por operación.
COMISION_FIJA_USD = 0.0
DESLIZAMIENTO_PCT = 0.0005  # 0,05 % por operación (diferencia entre precio esperado y real)

# --- Claude (solo escribe el reporte diario; NO decide operaciones) ---
MODELO_CLAUDE = "claude-haiku-5-5"

# --- Archivos ---
ARCHIVO_OPERACIONES = "operaciones.csv"
ARCHIVO_EVENTOS = "eventos.log"
CARPETA_REPORTES = "reportes"
