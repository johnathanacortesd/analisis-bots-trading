# Bot de trading en paper (Alpaca + Claude)

Opera **SPY** (el ETF del S&P 500) con precios reales pero **dinero simulado**.
Usa una estrategia de cruce de medias móviles (20/50) en velas de 15 minutos.
Claude **no decide** las operaciones: al cierre de cada día lee lo que hizo el bot y te escribe un reporte.

> No es asesoría financiera. El bot está fijado en modo paper y no puede tocar dinero real.

---

## Paso 1: Crear la cuenta de Alpaca (gratis, 5 min)
1. Entra a **https://alpaca.markets** → *Sign up* → regístrate con tu correo.
2. En el dashboard, arriba a la izquierda, selecciona la cuenta **Paper**.
3. A la derecha, en *API Keys*, haz clic en **Generate New Keys**.
4. Copia la **Key** y el **Secret** (el Secret se muestra solo una vez).

## Paso 2: Instalar Python (una sola vez)
1. Descarga Python 3.12 desde **https://www.python.org/downloads/**.
2. Al instalar, **marca la casilla "Add python.exe to PATH"** antes de darle a *Install Now*.

## Paso 3: Preparar el proyecto
1. Descomprime esta carpeta, por ejemplo en `C:\bot-trading`.
2. Abre la carpeta, escribe `cmd` en la barra de direcciones del Explorador y presiona Enter.
3. En la ventana negra, ejecuta una línea a la vez:
   ```
   py -m venv venv
   venv\Scripts\activate.bat
   pip install -r requirements.txt
   ```
4. Copia `.env.example`, renombra la copia a `.env` y ábrela con el Bloc de notas.
   Pega tus claves de Alpaca y la de Anthropic y guarda.
   (Si Windows oculta las extensiones, verifica que el archivo se llame `.env` y no `.env.txt`).

Cada vez que abras una ventana nueva para usar el bot, ejecuta primero `venv\Scripts\activate.bat`.

## Paso 4: Backtest (hazlo ANTES de correr el bot)
```
python backtest.py              (último año, sin comisión, como en Alpaca)
python backtest.py 730          (últimos 2 años)
python backtest.py 365 4.4      (con comisión tipo trii: mira cómo te destruye)
```
Lo más importante: **¿le gana la estrategia a "Comprar y mantener"?** Si no le gana, en la práctica
es mejor comprar el índice y olvidarse.

## Paso 5: Correr el bot
```
python bot.py
```
- Opera de lunes a viernes, de **8:30 a.m. a 3:00 p.m. hora Colombia**. Fuera de ese horario, espera.
- El PC debe quedar encendido y sin suspenderse durante ese horario.
- Para detenerlo: **Ctrl + C**.
- Lo que hace queda guardado en `operaciones.csv` y `eventos.log`.
- Al cierre del mercado, Claude escribe el reporte del día en la carpeta `reportes/`.
  Para generarlo a mano: `python reporte.py`.

## Costo de Claude
Un reporte diario con Haiku cuesta centavos. Tus 50 USD de créditos alcanzan para muchos meses.

## Reglas para pasar a dinero real (decídelas ahora, no después)
Mantén el bot en paper **al menos 2 o 3 meses** y pasa a dinero real solo si cumple TODO esto:
- [ ] Más de 50 operaciones cerradas.
- [ ] Ganancia neta positiva después de costos.
- [ ] Le gana a comprar y mantener SPY en el mismo periodo.
- [ ] Ninguna caída que no estarías dispuesto a aguantar con plata real.

Si no los cumple, se ajusta **una** cosa (por ejemplo las medias en `config.py`), se vuelve a hacer el backtest
y se repite el periodo en paper. Cuidado con ajustar números hasta que el backtest se vea perfecto:
eso se llama *sobreajuste* y en vivo casi nunca funciona.

## Qué puedes cambiar en `config.py`
| Variable | Qué hace |
|---|---|
| `SIMBOLO` | Activo a operar (SPY, QQQ…) |
| `MINUTOS_VELA` | Tamaño de vela (15, 30, 60) |
| `SMA_RAPIDA` / `SMA_LENTA` | Parámetros de la estrategia |
| `MONTO_POR_OPERACION` | USD por entrada (mínimo 1) |
| `COMISION_FIJA_USD` | Comisión para el backtest |

## Problemas comunes
- **`'python' no se reconoce`** → reinstala Python marcando "Add to PATH", o usa `py` en vez de `python`.
- **`forbidden` / `unauthorized`** → claves mal copiadas en `.env`, o claves de cuenta Live en vez de Paper.
- **`No llegaron datos`** → revisa las claves y tu conexión a internet.
