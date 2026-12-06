"""Reporte diario escrito por Claude a partir del registro del bot.

Uso:  python reporte.py            -> reporte de hoy
      python reporte.py 2026-12-01 -> reporte de esa fecha
"""
import os
import sys
from datetime import date

import anthropic
import pandas as pd

import config


def leer_dia(fecha: str) -> tuple[str, str]:
    ops = "Sin operaciones."
    if os.path.exists(config.ARCHIVO_OPERACIONES):
        df = pd.read_csv(config.ARCHIVO_OPERACIONES)
        df = df[df["fecha_hora"].str.startswith(fecha)]
        if not df.empty:
            ops = df.to_csv(index=False)
    eventos = ""
    if os.path.exists(config.ARCHIVO_EVENTOS):
        with open(config.ARCHIVO_EVENTOS, encoding="utf-8") as f:
            eventos = "".join(l for l in f if l.startswith(fecha))[-15000:]
    return ops, eventos


def generar_reporte(fecha: str, patrimonio: str = "desconocido") -> str:
    ops, eventos = leer_dia(fecha)
    prompt = f"""Eres un analista que revisa un bot de trading en PAPER (dinero simulado).
Estrategia: cruce de medias móviles {config.SMA_RAPIDA}/{config.SMA_LENTA} en velas de
{config.MINUTOS_VELA} min sobre {config.SIMBOLO}, solo compras, {config.MONTO_POR_OPERACION} USD por entrada.
Fecha: {fecha}. Patrimonio de la cuenta paper: {patrimonio}.

Operaciones del día (CSV):
{ops}

Registro de eventos:
{eventos or 'Sin eventos.'}

Escribe en español, breve y concreto (máx. 250 palabras):
1. Qué hizo el bot hoy y el resultado.
2. Si hubo errores técnicos, cuáles y cómo arreglarlos.
3. Una observación honesta sobre el comportamiento de la estrategia.
No recomiendes invertir dinero real ni prometas ganancias."""
    cliente = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    msg = cliente.messages.create(
        model=config.MODELO_CLAUDE,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
        texto = "".join(b.text for b in msg.content if b.type == "text")
    os.makedirs(config.CARPETA_REPORTES, exist_ok=True)
    ruta = os.path.join(config.CARPETA_REPORTES, f"{fecha}.md")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f"# Reporte {fecha}\n\n{texto}\n")
    return ruta


if __name__ == "__main__":
    fecha = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    ruta = generar_reporte(fecha)
    print(f"Reporte guardado en {ruta}\n")
    print(open(ruta, encoding="utf-8").read())
