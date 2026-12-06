"""Genera las gráficas del README a partir de los resultados obtenidos (python docs/graficas.py)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

for f in fm.findSystemFonts():
    if "Inter" in f and "Display" not in f: fm.fontManager.addfont(f)
fams = {f.name for f in fm.fontManager.ttflist}
plt.rcParams["font.family"] = "Inter" if "Inter" in fams else "DejaVu Sans"
TXT, TXT2, GRID, SURF = "#191919", "#666666", "#e6e6e6", "#ffffff"
AZUL, ROJO, GRIS, AMAR = "#257de0", "#ec4647", "#b5b5b5", "#c98a00"
OUT = os.path.dirname(os.path.abspath(__file__))

def base(ax):
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TXT2, length=0)
    ax.set_facecolor(SURF)

def titulo(fig, t, sub):
    fig.text(0.04, 0.95, t, fontsize=15, fontweight="bold", color=TXT, va="top")
    fig.text(0.04, 0.885, sub, fontsize=10.5, color=TXT2, va="top")

def pie(fig, t):
    fig.text(0.04, 0.03, t, fontsize=8.5, color=TXT2)

# 1) SPY 5 años
nombres = ["Comprar y mantener SPY", "Diario 50/200", "15 min, horario regular", "15 min, todo el día"]
vals = [61.81, 39.61, -5.77, -8.74]
cols = [AZUL, GRIS, GRIS, GRIS]
fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160); fig.patch.set_facecolor(SURF)
fig.subplots_adjust(left=0.27, right=0.92, top=0.76, bottom=0.14)
y = range(len(nombres))[::-1]
ax.barh(list(y), vals, color=cols, height=0.56, edgecolor=SURF, linewidth=2)
ax.axvline(0, color=TXT2, linewidth=1)
for yi, v in zip(y, vals):
    ax.text(v + (1.5 if v >= 0 else -1.5), yi, f"{v:+.1f}%", va="center",
            ha="left" if v >= 0 else "right", fontsize=11, fontweight="bold", color=TXT)
ax.set_yticks(list(y)); ax.set_yticklabels(nombres, fontsize=11, color=TXT)
ax.set_xlim(-22, 75); ax.xaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
base(ax)
titulo(fig, "Ninguna estrategia le ganó a no hacer nada",
       "Rendimiento en 5 años (nov 2021 - nov 2026), cruce de medias móviles sobre SPY vs. comprar y mantener")
pie(fig, "Datos: Alpaca (feed IEX). Estrategias con deslizamiento de 0,05% por operación, sin comisión.")
fig.savefig(f"{OUT}/1_spy_vs_comprar_y_mantener.png", facecolor=SURF); plt.close(fig)

# 2) Ruptura de Londres
etq = ["2018", "2019", "2020", "2021", "2022", "2023", "dic 2024 -\nnov 2026"]
r = [-0.016, -0.282, 0.006, -0.045, -0.019, -0.103, 0.055]
fig, ax = plt.subplots(figsize=(10, 5.4), dpi=160); fig.patch.set_facecolor(SURF)
fig.subplots_adjust(left=0.1, right=0.97, top=0.74, bottom=0.2)
x = list(range(len(etq)))
ax.bar(x, r, color=[AZUL if v > 0 else ROJO for v in r], width=0.6, edgecolor=SURF, linewidth=2)
ax.axhline(0, color=TXT2, linewidth=1)
for xi, v in zip(x, r):
    ax.text(xi, v + (0.012 if v >= 0 else -0.012), f"{v:+.3f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=10, fontweight="bold", color=TXT)
ax.axvspan(5.5, 6.5, color="#f2f2f2", zorder=0)
ax.text(6, -0.24, "periodo donde\nparecía funcionar", ha="center", fontsize=9, color=TXT2)
ax.text(2.5, 0.075, "6 años que la estrategia no había visto", ha="center", fontsize=9.5, color=TXT2)
ax.set_xticks(x); ax.set_xticklabels(etq, fontsize=10, color=TXT)
ax.set_ylim(-0.33, 0.11); ax.set_ylabel("Resultado promedio por operación (R)", color=TXT2, fontsize=9.5)
ax.yaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
base(ax)
titulo(fig, "Lo que parecía ganar en 2 años, perdía en 5 de 6 años no vistos",
       "Ruptura de Londres en EUR/USD: resultado promedio por operación, con 2 pips de costo (1 R = monto arriesgado)")
pie(fig, "Datos: HistData (2018-2023, velas de 1 min) y Yahoo Finance (2024-2026, velas de 1 h). 1.400 operaciones fuera de muestra.")
fig.savefig(f"{OUT}/2_ruptura_londres_fuera_de_muestra.png", facecolor=SURF); plt.close(fig)

# 3) Patrones
pats = [("Pin bar alcista", 49, 47, 51), ("Pin bar bajista", 48, 46, 50), ("Envolvente alcista", 48, 47, 50),
        ("Envolvente bajista", 48, 46, 50), ("RSI < 30", 53, 51, 55), ("RSI > 70", 53, 51, 55),
        ("Cierre sobre máx. 24 h", 47, 44, 49), ("Cierre bajo mín. 24 h", 47, 45, 49),
        ("3 velas alcistas", 48, 47, 50), ("3 velas bajistas", 48, 46, 49)]
fig, ax = plt.subplots(figsize=(10, 6.2), dpi=160); fig.patch.set_facecolor(SURF)
fig.subplots_adjust(left=0.25, right=0.95, top=0.78, bottom=0.12)
ys = list(range(len(pats)))[::-1]
ax.axvline(50, color=TXT2, linewidth=1.2, linestyle=(0, (3, 3)))
ax.axvline(55.6, color=AMAR, linewidth=2)
ax.text(49.8, len(pats) - 0.3, "azar (50%)", ha="right", fontsize=9, color=TXT2)
ax.text(55.8, len(pats) - 0.3, "necesario con\npago 80% (55,6%)", ha="left", fontsize=9, color=AMAR, fontweight="bold", va="center")
for yi, (n, a, lo, hi) in zip(ys, pats):
    ax.plot([lo, hi], [yi, yi], color=GRIS, linewidth=2, solid_capstyle="round")
    ax.plot(a, yi, "o", color=AZUL, markersize=9, markeredgecolor=SURF, markeredgewidth=2)
    ax.text(60.8, yi, f"{a}%", va="center", ha="right", fontsize=10.5, color=TXT, fontweight="bold")
ax.set_yticks(ys); ax.set_yticklabels([p[0] for p in pats], fontsize=10.5, color=TXT)
ax.set_xlim(42, 61); ax.set_ylim(-0.6, len(pats) + 0.2)
ax.set_xticks([42,44,46,48,50,52,54,56])
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax.xaxis.grid(True, color=GRID, linewidth=0.8); ax.set_axisbelow(True)
base(ax)
titulo(fig, "Los patrones técnicos más populares aciertan como una moneda",
       "% de veces que EUR/USD fue en la dirección del patrón 4 h después (punto) e intervalo de confianza 95% (línea)")
pie(fig, "Datos: HistData, EUR/USD velas de 1 h, 2018-2023. Entre 1.700 y 4.200 casos por patrón.")
fig.savefig(f"{OUT}/3_patrones_vs_azar.png", facecolor=SURF); plt.close(fig)
print(os.listdir(OUT))
