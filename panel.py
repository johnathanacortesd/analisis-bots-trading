"""Panel lateral EN VIVO del EUR/USD REAL, con probabilidades medidas en 6 años de datos.

- Eliges la temporalidad (1, 5, 15 min o 1 h), el vencimiento (cuántas velas adelante)
  y el pago que te ofrecen (ej. 80 %).
- El panel calcula, para cada patrón, en qué % de los casos el precio fue en la dirección
  esperada al vencimiento, usando tus datos de HistData (2018-2023).
- Te dice si alguna señal SUPERA el punto de equilibrio del pago. Solo lo dice si el margen
  de error lo permite y se repite en las dos mitades del periodo.

Uso:  python panel.py
Requiere los CSV de HistData en datos_forex (la primera vez tarda en leerlos).
Solo sirve para el mercado REAL (lunes a viernes). Los activos "OTC" de fin de semana
de las plataformas de opciones binarias NO son el mercado real y este panel no aplica a ellos.
"""
import glob
import math
import os
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import ttk

import numpy as np
import pandas as pd
import requests

from escaner import detectar_patrones

CARPETA = "datos_forex"
CACHE_M1 = os.path.join(CARPETA, "eurusd_m1.pkl")
TEMPORALIDADES = {"1 min": ("1min", "1m", "5d"), "5 min": ("5min", "5m", "1mo"),
                  "15 min": ("15min", "15m", "1mo"), "1 hora": ("1h", "60m", "3mo")}
VENCIMIENTOS = [1, 3, 5, 10]
REFRESCO_SEG = 30

NOMBRES = {
    "pin_alcista": ("Pin bar alcista", +1), "pin_bajista": ("Pin bar bajista", -1),
    "envolvente_alcista": ("Envolvente alcista", +1), "envolvente_bajista": ("Envolvente bajista", -1),
    "rsi_sobreventa": ("RSI < 30", +1), "rsi_sobrecompra": ("RSI > 70", -1),
    "ruptura_max_24h": ("Rompe máx. 24 velas", +1), "ruptura_min_24h": ("Rompe mín. 24 velas", -1),
    "tres_alcistas": ("3 velas verdes", +1), "tres_bajistas": ("3 velas rojas", -1),
}

# ---------------------------------------------------------------- datos

def cargar_m1() -> pd.DataFrame:
    if os.path.exists(CACHE_M1):
        return pd.read_pickle(CACHE_M1)
    archivos = sorted(glob.glob(os.path.join(CARPETA, "**", "DAT_ASCII_EURUSD_M1_*.csv"), recursive=True))
    if not archivos:
        raise FileNotFoundError("No hay CSV de HistData en la carpeta datos_forex")
    partes = []
    for a in archivos:
        d = pd.read_csv(a, sep=";", header=None, names=["t", "open", "high", "low", "close", "vol"])
        d.index = pd.to_datetime(d["t"], format="%Y%m%d %H%M%S").dt.tz_localize("Etc/GMT+5").dt.tz_convert("UTC")
        partes.append(d[["open", "high", "low", "close"]])
    m1 = pd.concat(partes).sort_index()
    m1 = m1[~m1.index.duplicated()]
    m1.to_pickle(CACHE_M1)
    return m1


def remuestrear(m1: pd.DataFrame, regla: str) -> pd.DataFrame:
    if regla == "1min":
        return m1
    return m1.resample(regla).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


def velas_en_vivo(intervalo: str, rango: str) -> pd.DataFrame:
    url = "https://query1.finance.yahoo.com/v8/finance/chart/EURUSD=X"
    r = requests.get(url, params={"interval": intervalo, "range": rango},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close")},
                      index=pd.to_datetime(res["timestamp"], unit="s", utc=True))
    return df.dropna()

# ---------------------------------------------------------------- estadística

def wilson_inferior(aciertos: int, n: int) -> float:
    if n == 0:
        return 0.0
    z, p = 1.96, aciertos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centro - margen


def estadisticas(hist: pd.DataFrame, venc: int) -> dict:
    """Acierto de cada patrón al vencimiento. Los empates (mismo precio) no cuentan,
    como en las plataformas que devuelven el monto si el precio queda igual."""
    pat = detectar_patrones(hist)
    mov = hist["close"].shift(-venc) - hist["close"]
    mitad = hist.index[len(hist) // 2]
    validos = mov.dropna()
    validos = validos[validos != 0]
    base = float((validos > 0).mean())
    tabla = {}
    for clave, (_, d) in NOMBRES.items():
        m = (mov[pat[clave]] * d).dropna()
        m = m[m != 0]
        n = len(m)
        if n < 50:
            tabla[clave] = None
            continue
        gana = m > 0
        tabla[clave] = {
            "n": n, "acierto": float(gana.mean()), "inferior": wilson_inferior(int(gana.sum()), n),
            "mitad1": float(gana[m.index < mitad].mean()), "mitad2": float(gana[m.index >= mitad].mean()),
            "azar": base if d > 0 else 1 - base,
        }
    return tabla


FONDO, TARJETA, BORDE = "#0f1115", "#181b22", "#262a33"
TEXTO, SUAVE, TENUE = "#eceff4", "#9aa3b2", "#5c6370"
VERDE, ROJO, AMARILLO, AZUL = "#2ecc71", "#ff5c5c", "#f5c542", "#4c8dff"
FUENTE = "Segoe UI"
ESCALA = (0.40, 0.65)   # rango de % que muestran las barras


class Panel:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cola: queue.Queue = queue.Queue()
        self.m1 = None
        self.cache_stats: dict = {}
        self.tabla = None
        self.activos: list[str] = []
        self.en_vivo = False

        root.title("Escáner EUR/USD real")
        root.geometry("430x700")
        root.minsize(400, 640)
        root.attributes("-topmost", True)
        root.configure(bg=FONDO)

        self.v_temp = tk.StringVar(value="15 min")
        self.v_venc = tk.StringVar(value="1")
        self.v_pago = tk.StringVar(value="80")

        # ---- encabezado
        cab = tk.Frame(root, bg=FONDO)
        cab.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(cab, text="EUR/USD", bg=FONDO, fg=TEXTO, font=(FUENTE, 15, "bold")).pack(side="left", pady=(6, 0))
        tk.Label(cab, text=" real", bg=FONDO, fg=SUAVE, font=(FUENTE, 10)).pack(side="left", pady=(10, 0))
        self.l_precio = tk.Label(cab, text="—", bg=FONDO, fg=TEXTO, font=(FUENTE, 22, "bold"))
        self.l_precio.pack(side="right")
        sub = tk.Frame(root, bg=FONDO)
        sub.pack(fill="x", padx=16)
        self.l_hora = tk.Label(sub, text="", bg=FONDO, fg=TENUE, font=(FUENTE, 8), anchor="w")
        self.l_hora.pack(side="left")
        self.punto = tk.Canvas(sub, width=12, height=12, bg=FONDO, highlightthickness=0)
        self.punto.pack(side="right")
        self.l_vivo = tk.Label(sub, text="cargando", bg=FONDO, fg=SUAVE, font=(FUENTE, 8, "bold"))
        self.l_vivo.pack(side="right", padx=3)

        # ---- controles
        ctrl = self._tarjeta(root)
        self.botones_temp = self._segmentado(ctrl, "Temporalidad", list(TEMPORALIDADES), self.v_temp)
        fila = tk.Frame(ctrl, bg=TARJETA)
        fila.pack(fill="x")
        izq = tk.Frame(fila, bg=TARJETA)
        izq.pack(side="left", fill="x", expand=True)
        self.botones_venc = self._segmentado(izq, "Vencimiento (velas)", [str(v) for v in VENCIMIENTOS], self.v_venc)
        der = tk.Frame(fila, bg=TARJETA)
        der.pack(side="right", padx=(12, 0), anchor="n")
        tk.Label(der, text="Pago %", bg=TARJETA, fg=SUAVE, font=(FUENTE, 9)).pack(anchor="w")
        tk.Entry(der, textvariable=self.v_pago, width=5, justify="center", bg=BORDE, fg=TEXTO,
                 insertbackground=TEXTO, relief="flat", font=(FUENTE, 11, "bold")).pack(pady=(2, 0), ipady=2)

        # ---- equilibrio
        self.l_equilibrio = tk.Label(root, text="", bg=FONDO, fg=AMARILLO, font=(FUENTE, 9, "bold"),
                                     wraplength=390, justify="left", anchor="w")
        self.l_equilibrio.pack(fill="x", padx=16, pady=(8, 0))

        # ---- señales
        tk.Label(root, text="SEÑAL EN LA ÚLTIMA VELA CERRADA", bg=FONDO, fg=TENUE,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(fill="x", padx=16, pady=(6, 2))
        self.caja_senales = tk.Frame(root, bg=FONDO)
        self.caja_senales.pack(fill="x", padx=16)

        # ---- todos los patrones
        self.l_tabla = tk.Label(root, text="TODOS LOS PATRONES", bg=FONDO, fg=TENUE,
                                font=(FUENTE, 8, "bold"), anchor="w")
        self.l_tabla.pack(fill="x", padx=16, pady=(8, 2))
        self.lienzo = tk.Canvas(root, bg=TARJETA, highlightthickness=1, highlightbackground=BORDE, height=300)
        self.lienzo.pack(fill="x", padx=16)
        self.lienzo.bind("<Configure>", lambda e: self.pintar())

        self.l_estado = tk.Label(root, text="Leyendo datos históricos (la primera vez tarda 1-2 min)...",
                                 bg=FONDO, fg=SUAVE, font=(FUENTE, 8), anchor="w")
        self.l_estado.pack(fill="x", padx=16, pady=(6, 0))
        tk.Label(root, text="Estadística del pasado, no asesoría financiera. Solo mercado real; no aplica a OTC.",
                 bg=FONDO, fg=TENUE, font=(FUENTE, 7), justify="left", anchor="w").pack(fill="x", padx=16, pady=(2, 8))

        self.v_temp.trace_add("write", lambda *_: (self._marcar_botones(), self.recalcular()))
        self.v_venc.trace_add("write", lambda *_: (self._marcar_botones(), self.recalcular()))
        self.v_pago.trace_add("write", lambda *_: self.pintar())
        self._marcar_botones()
        self._pintar_punto()

        threading.Thread(target=self._cargar_historia, daemon=True).start()
        self.root.after(200, self._revisar_cola)

    # ---------------- piezas de diseño
    def _tarjeta(self, padre):
        marco = tk.Frame(padre, bg=TARJETA, highlightthickness=1, highlightbackground=BORDE)
        marco.pack(fill="x", padx=16, pady=(10, 0))
        interior = tk.Frame(marco, bg=TARJETA)
        interior.pack(fill="x", padx=12, pady=8)
        return interior

    def _segmentado(self, padre, titulo, opciones, var):
        tk.Label(padre, text=titulo, bg=TARJETA, fg=SUAVE, font=(FUENTE, 9), anchor="w").pack(fill="x")
        fila = tk.Frame(padre, bg=TARJETA)
        fila.pack(fill="x", pady=(2, 5))
        botones = {}
        for i, op in enumerate(opciones):
            b = tk.Label(fila, text=op, bg=BORDE, fg=SUAVE, font=(FUENTE, 9, "bold"),
                         padx=6, pady=3, cursor="hand2")
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))
            fila.grid_columnconfigure(i, weight=1, uniform="seg")
            b.bind("<Button-1>", lambda e, v=op: var.set(v))
            botones[op] = b
        return botones

    def _marcar_botones(self):
        for botones, var in ((self.botones_temp, self.v_temp), (self.botones_venc, self.v_venc)):
            for op, b in botones.items():
                activo = op == var.get()
                b.config(bg=AZUL if activo else BORDE, fg="white" if activo else SUAVE)

    def _pintar_punto(self):
        self.punto.delete("all")
        color = VERDE if self.en_vivo else TENUE
        self.punto.create_oval(2, 2, 10, 10, fill=color, outline=color)

    # ---------------- hilos de trabajo
    def _cargar_historia(self):
        try:
            self.m1 = cargar_m1()
            self.cola.put(("anios", f"{self.m1.index[0].year}–{self.m1.index[-1].year}"))
            self.cola.put(("estado", "Datos históricos listos."))
            self.cola.put(("recalcular", None))
        except Exception as e:
            self.cola.put(("estado", f"Error leyendo HistData: {e}"))

    def _calcular(self, temp: str, venc: int):
        clave = (temp, venc)
        if clave not in self.cache_stats:
            hist = remuestrear(self.m1, TEMPORALIDADES[temp][0])
            self.cache_stats[clave] = estadisticas(hist, venc)
        self.cola.put(("tabla", (clave, self.cache_stats[clave])))
        self._escanear(temp)

    def _escanear(self, temp: str):
        try:
            _, intervalo, rango = TEMPORALIDADES[temp]
            vivo = velas_en_vivo(intervalo, rango)
            pat = detectar_patrones(vivo)
            cerrada = vivo.index[-2]            # la última está en formación
            activos = [k for k, v in pat.loc[cerrada].items() if v]
            self.cola.put(("vivo", (temp, float(vivo["close"].iloc[-1]), vivo.index[-1], activos)))
        except Exception as e:
            self.cola.put(("estado", f"Sin datos en vivo ({e.__class__.__name__}). Reintento en {REFRESCO_SEG}s."))

    def recalcular(self):
        if self.m1 is None:
            return
        self.l_estado.config(text="Calculando probabilidades para esta combinación...")
        threading.Thread(target=self._calcular, args=(self.v_temp.get(), int(self.v_venc.get())),
                         daemon=True).start()

    def _refrescar(self):
        if self.m1 is not None:
            threading.Thread(target=self._escanear, args=(self.v_temp.get(),), daemon=True).start()
        self.root.after(REFRESCO_SEG * 1000, self._refrescar)

    def _revisar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "estado":
                    self.l_estado.config(text=dato)
                elif tipo == "anios":
                    self.l_tabla.config(text=f"TODOS LOS PATRONES · medidos en {dato}")
                elif tipo == "recalcular":
                    self.recalcular()
                    self.root.after(REFRESCO_SEG * 1000, self._refrescar)
                elif tipo == "tabla":
                    clave, tabla = dato
                    if clave == (self.v_temp.get(), int(self.v_venc.get())):
                        self.tabla = tabla
                        self.l_estado.config(text="Listo.")
                        self.pintar()
                elif tipo == "vivo":
                    temp, precio, t_ult, activos = dato
                    if temp == self.v_temp.get():
                        self.activos = activos
                        viejo = (pd.Timestamp.now(tz="UTC") - t_ult).total_seconds() > 3 * 3600
                        self.en_vivo = not viejo
                        self.l_vivo.config(text="en vivo" if self.en_vivo else "mercado cerrado",
                                           fg=VERDE if self.en_vivo else SUAVE)
                        self._pintar_punto()
                        self.l_precio.config(text=f"{precio:.5f}")
                        hora = t_ult.tz_convert("America/Bogota").strftime("%a %d %b · %H:%M")
                        self.l_hora.config(text=f"Vela {hora} (hora Col.) · act. {datetime.now():%H:%M:%S}")
                        self.pintar()
        except queue.Empty:
            pass
        self.root.after(300, self._revisar_cola)

    # ---------------- lógica de veredicto
    def _equilibrio(self) -> float | None:
        try:
            pago = float(self.v_pago.get().replace(",", ".")) / 100
            return 1 / (1 + pago) if pago > 0 else None
        except ValueError:
            return None

    def _supera(self, e: dict, eq: float) -> bool:
        return e["inferior"] > eq and e["mitad1"] > eq and e["mitad2"] > eq

    # ---------------- dibujo
    def pintar(self):
        eq = self._equilibrio()
        self.l_equilibrio.config(
            text=(f"Pago {self.v_pago.get()}% → necesitas acertar más de {eq:.1%} para no perder"
                  if eq else "Escribe el pago en % (ej. 80)."))
        self._pintar_senales(eq)
        self._pintar_barras(eq)

    def _pintar_senales(self, eq):
        for w in self.caja_senales.winfo_children():
            w.destroy()
        if self.tabla is None or eq is None:
            return
        if not self.activos:
            tarjeta = tk.Frame(self.caja_senales, bg=TARJETA, highlightthickness=1, highlightbackground=BORDE)
            tarjeta.pack(fill="x", pady=2)
            tk.Label(tarjeta, text="Sin patrones en la última vela. Esperando...", bg=TARJETA, fg=SUAVE,
                     font=(FUENTE, 10), anchor="w").pack(fill="x", padx=12, pady=10)
            return
        alguna_supera = False
        for clave in self.activos:
            nombre, d = NOMBRES[clave]
            e = self.tabla.get(clave)
            supera = e is not None and self._supera(e, eq)
            alguna_supera |= supera
            tarjeta = tk.Frame(self.caja_senales, bg=TARJETA, highlightthickness=2,
                               highlightbackground=VERDE if supera else ROJO)
            tarjeta.pack(fill="x", pady=2)
            fila = tk.Frame(tarjeta, bg=TARJETA)
            fila.pack(fill="x", padx=8, pady=5)
            tk.Label(fila, text="↑ COMPRA" if d > 0 else "↓ VENTA", bg=VERDE if d > 0 else ROJO,
                     fg="#0f1115", font=(FUENTE, 8, "bold"), padx=5).pack(side="left")
            tk.Label(fila, text=f"  {nombre}", bg=TARJETA, fg=TEXTO, font=(FUENTE, 10, "bold")).pack(side="left")
            if e is None:
                valor, color = "sin datos", SUAVE
            else:
                valor = f"{e['acierto']:.1%} {'✓' if supera else '✕'}"
                color = VERDE if supera else ROJO
            tk.Label(fila, text=valor, bg=TARJETA, fg=color, font=(FUENTE, 11, "bold")).pack(side="right")
        nota = (f"✓ supera el {eq:.1%} necesario con margen de error." if alguna_supera else
                f"✕ No llega al {eq:.1%} necesario: no operar por esta señal.")
        tk.Label(self.caja_senales, text=nota, bg=FONDO, fg=VERDE if alguna_supera else ROJO,
                 font=(FUENTE, 8, "bold"), anchor="w").pack(fill="x", pady=(1, 0))

    def _x(self, p, x0, x1):
        lo, hi = ESCALA
        return x0 + (min(max(p, lo), hi) - lo) / (hi - lo) * (x1 - x0)

    def _pintar_barras(self, eq):
        c = self.lienzo
        c.delete("all")
        ancho = max(c.winfo_width(), 360)
        if self.tabla is None or eq is None:
            c.create_text(ancho / 2, 140, text="Calculando...", fill=SUAVE, font=(FUENTE, 10))
            return
        x0, x1 = 170, ancho - 54
        paso, fondo_y = 24, 22 + 24 * len(NOMBRES)
        y = 22
        # escala
        for p in (0.40, 0.50, 0.60):
            xp = self._x(p, x0, x1)
            c.create_line(xp, 12, xp, fondo_y - 8, fill=BORDE, dash=(2, 3))
            c.create_text(xp, 8, text=f"{p:.0%}", fill=TENUE, font=(FUENTE, 7))
        xe = self._x(eq, x0, x1)
        c.create_line(xe, 12, xe, fondo_y - 8, fill=AMARILLO, width=2)
        c.create_text(min(xe + 3, x1), fondo_y - 4, text=f"equilibrio {eq:.1%}", fill=AMARILLO,
                      font=(FUENTE, 7, "bold"), anchor="ne" if xe > ancho - 110 else "nw")
        for clave, (nombre, d) in NOMBRES.items():
            e = self.tabla.get(clave)
            activo = clave in self.activos
            if activo:
                c.create_rectangle(2, y - 10, ancho - 2, y + 12, fill="#22304a", outline="")
            flecha = "↑" if d > 0 else "↓"
            c.create_text(12, y, text=flecha, fill=VERDE if d > 0 else ROJO, font=(FUENTE, 11, "bold"), anchor="w")
            c.create_text(28, y, text=nombre, fill=TEXTO if activo else SUAVE,
                          font=(FUENTE, 9, "bold" if activo else "normal"), anchor="w")
            if e is None:
                c.create_text(x0, y, text="pocos datos", fill=TENUE, font=(FUENTE, 8), anchor="w")
                y += paso
                continue
            supera = self._supera(e, eq)
            color = VERDE if supera else ("#c94f4f" if e["acierto"] < eq else AMARILLO)
            c.create_rectangle(x0, y - 6, x1, y + 6, fill=BORDE, outline="")
            c.create_rectangle(x0, y - 6, self._x(e["acierto"], x0, x1), y + 6, fill=color, outline="")
            # margen de error (mínimo 95 %)
            xi = self._x(e["inferior"], x0, x1)
            c.create_line(xi, y - 8, xi, y + 8, fill=TEXTO, width=1)
            xa = self._x(e["azar"], x0, x1)
            c.create_text(xa, y + 11, text="▲", fill=TENUE, font=(FUENTE, 6))
            c.create_text(x1 + 6, y, text=f"{e['acierto']:.1%}", fill=VERDE if supera else TEXTO,
                          font=(FUENTE, 9, "bold"), anchor="w")
            y += paso
        c.create_text(12, fondo_y - 4, text="▲ azar   | mínimo con 95% de confianza", fill=TENUE,
                      font=(FUENTE, 7), anchor="nw")
        c.config(height=fondo_y + 12)


if __name__ == "__main__":
    raiz = tk.Tk()
    Panel(raiz)
    raiz.mainloop()
