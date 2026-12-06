# ¿Funcionan los bots de trading que venden en redes? Un análisis con datos reales

Proyecto personal de análisis de datos en **Python**. En redes sociales abundan transmisiones que muestran
"bots" y "escáneres" con 90 % de aciertos. Quise comprobar con datos reales si los patrones y estrategias
más populares tienen alguna ventaja después de costos.

**Resultado:** ninguna de las estrategias ni de los patrones probados superó el costo de operar.
Una estrategia que parecía rentable en 2 años perdía en 5 de 6 años que no había "visto".

![SPY vs comprar y mantener](docs/1_spy_vs_comprar_y_mantener.png)

---

## Qué hice

| Etapa | Detalle |
|---|---|
| **Consumo de APIs REST** | Alpaca (datos de mercado y órdenes en cuenta de práctica), Yahoo Finance (`GET` directo con `requests` y lectura de JSON) y Anthropic (reportes automáticos con IA). Manejo de claves con variables de entorno, errores por código de estado y paginación. |
| **Datos** | Más de 2 millones de velas de 1 minuto de EUR/USD (HistData, 2018-2023) limpiadas y convertidas a 5 min, 15 min y 1 hora. Velas de 15 minutos y diarias de SPY (5 años). |
| **Backtesting** | Simulación sin mirar el futuro (se decide al cierre de una vela y se opera en la siguiente), con costos de transacción y monto fijo por operación. |
| **Validación** | Reglas fijadas **antes** de ver resultados, comparación contra "comprar y mantener", prueba con costos más altos y **validación fuera de la muestra** en años no usados para diseñar. |
| **Estadística** | Tasa de acierto con intervalo de confianza de Wilson al 95 %, comparación contra el azar y prueba de consistencia en dos mitades del periodo. |
| **Herramienta en vivo** | Panel de escritorio (tkinter) que consume datos en tiempo real y muestra, para cada patrón, su probabilidad histórica medida frente al punto de equilibrio. |

## Resultados

### 1. Cruce de medias móviles en SPY (5 años)
Tres variantes (15 min con y sin horario extendido, diario 50/200) contra comprar y mantener el índice.
La mejor variante ganó +39,6 % frente a +61,8 % del índice. Incluso ajustando por riesgo
(ganancia por cada punto de caída máxima) el índice salió mejor. *(Gráfica de arriba.)*

### 2. Ruptura de Londres en EUR/USD: el valor de validar fuera de la muestra
En los últimos 2 años la estrategia mostraba **+0,055 R por operación** (positiva incluso con 2 pips de costo).
Al probarla en 2018-2023, con 1.400 operaciones, perdió en **5 de 6 años** (promedio −0,076 R).

![Ruptura de Londres](docs/2_ruptura_londres_fuera_de_muestra.png)

### 3. Diez patrones técnicos populares
Pin bar, envolventes, RSI, rupturas de 24 h y rachas de velas en EUR/USD de 1 hora (2018-2023).
Ninguno supera el costo de operar. Los de "seguir el movimiento" aciertan **menos** que el azar (47-48 %) y el RSI
apenas 53 %, lejos del 55,6 % que exige una plataforma que paga 80 %.

![Patrones vs azar](docs/3_patrones_vs_azar.png)

## Lo que aprendí
- **Un buen resultado en un periodo no es evidencia.** Sin validación fuera de la muestra habría confiado en una estrategia perdedora.
- **Los costos lo deciden todo.** Con una comisión fija de ~4,4 USD, 85 operaciones de 1 USD habrían costado 748 USD.
- **Hay que fijar las reglas antes de mirar los datos.** Ajustar parámetros hasta que el backtest se vea bien es sobreajuste.
- **Los patrones de corto plazo existen pero son diminutos:** EUR/USD muestra una leve tendencia a devolverse después de movimientos fuertes, más pequeña que el spread.

## Estructura

```
config.py            Parámetros (símbolo, temporalidad, costos, modelo de IA)
datos.py             Descarga de velas desde la API de Alpaca y filtros de horario
estrategia.py        Regla de cruce de medias móviles
backtest.py          Simulación con costos y métricas
comparar.py          Compara variantes en el mismo periodo
bot.py               Bot en cuenta de práctica (paper) que opera solo en horario de mercado
reporte.py           Reporte diario generado con la API de Claude
forex_backtest.py    Ruptura de Londres en EUR/USD (Yahoo Finance o HistData)
escaner.py           Estadística de 10 patrones + escaneo de las últimas velas
panel.py             Panel de escritorio en tiempo real
ejercicio_rest.py    Consumo de la API REST de Alpaca solo con requests (headers, paginación, errores)
docs/graficas.py     Genera las gráficas de este README (requiere matplotlib)
```

## Cómo correrlo
1. Python 3.10 o superior: `pip install -r requirements.txt`
2. Copia `.env.example` como `.env` y agrega tus claves de Alpaca (cuenta **paper**) y de Anthropic.
3. Para forex, descarga EUR/USD M1 en formato ASCII desde [HistData](https://www.histdata.com) en la carpeta `datos_forex/`.
4. Ejemplos: `python comparar.py 1825` · `python forex_backtest.py 69 2 historico` · `python escaner.py` · `python panel.py`

La guía paso a paso para Windows está en [LEEME.md](LEEME.md).

## Tecnologías
Python · pandas · NumPy · requests · alpaca-py · Anthropic API · tkinter · matplotlib

## Limitaciones
- Los datos de Yahoo Finance y del feed IEX son gratuitos y menos precisos que los de un broker; dentro de una vela de 1 hora no se sabe qué precio se tocó primero (el backtest asume lo peor).
- Se probó un número limitado de estrategias y patrones; no demuestra que ninguna estrategia funcione, solo que estas no lo hacen.

---
*Proyecto con fines educativos. No es asesoría financiera. Desarrollado con apoyo de Claude (IA) como asistente de programación.*
