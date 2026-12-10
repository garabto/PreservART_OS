from collections import deque
import csv
import datetime
import os
import threading
import time
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import serial
import serial.tools.list_ports

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# Configuración base: Estética Curatorial / Galería de Arte
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# ================= PALETA: GALERÍA CURATORIAL & ARCHIVO HISTÓRICO =================
BG_CANVAS = "#F5F2EB"        # Lienzo marfil cálido (papel algodón)
BG_HEADER = "#FFFFFF"        # Blanco galería puro
BG_CARD = "#FFFFFF"          # Tarjetas blancas limpias
BORDER_GALLERY = "#DFD8C8"   # Filete arena / marco sutil
GOLD_ACCENT = "#B89758"      # Oro viejo / latón museográfico
GOLD_LIGHT = "#EDE6D6"       # Crema dorado suave

INK_CHARCOAL = "#1C1B18"     # Carbón editorial (texto principal)
TEXT_SERIF_MUTED = "#6E6A5F" # Gris piedra / pie de foto
CRIMSON_SEAL = "#9F1239"     # Carmesí lacre (alerta crítica)
AMBER_OCHRE = "#B45309"      # Ocre tostado (advertencia)
OLIVE_SAFE = "#3F6212"       # Verde oliva curatorial (óptimo)


class MonitorPatrimonioPro(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title(
            "PRESERV·ART  —  Archivo Histórico & Conservación Preventiva"
        )
        self.geometry("1200x780")
        self.minsize(1060, 700)
        self.configure(fg_color=BG_CANVAS)

        self.serial_conn = None
        self.leyendo = False
        self.ultimo_estado_alerta = "NOMINAL"

        # Historial para la gráfica en vivo (últimos 40 puntos)
        self.max_puntos = 40
        self.hist_tiempos = deque(maxlen=self.max_puntos)
        self.hist_hum = deque(maxlen=self.max_puntos)
        self.hist_temp = deque(maxlen=self.max_puntos)

        # Archivo CSV con timestamp
        self.archivo_csv = (
            f"catalogo_conservacion_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )
        with open(
            self.archivo_csv, mode="w", newline="", encoding="utf-8"
        ) as f:
            writer = csv.writer(f)
            writer.writerow([
                "Timestamp",
                "Temperatura_C",
                "Humedad_Relativa_%",
                "Distancia_ToF_mm",
                "Calidad_Aire_ADC",
                "Vitrina_Abierta",
                "Ventilador_Activo",
                "Estado_Alerta",
            ])

        self._construir_header_curatorial()
        self._construir_cuerpo()
        self._actualizar_reloj()

    def _construir_header_curatorial(self):
        header_wrap = ctk.CTkFrame(
            self,
            fg_color=BG_HEADER,
            corner_radius=0,
            border_width=0,
        )
        header_wrap.pack(fill="x", side="top")

        top_band = ctk.CTkFrame(header_wrap, fg_color="transparent", height=78)
        top_band.pack(fill="x", padx=28, pady=(8, 4))
        top_band.pack_propagate(False)

        # Izquierda: Monograma Circular Dorado + Título Editorial
        brand_box = ctk.CTkFrame(top_band, fg_color="transparent")
        brand_box.pack(side="left", fill="y")

        emblem = ctk.CTkCanvas(
            brand_box,
            width=60,
            height=60,
            bg=BG_HEADER,
            highlightthickness=0,
        )
        emblem.pack(side="left", padx=(0, 16), pady=6)
        emblem.create_oval(4, 4, 56, 56, outline=GOLD_ACCENT, width=2.5)
        emblem.create_oval(9, 9, 51, 51, outline=BORDER_GALLERY, width=1.0)
        emblem.create_line(30, 15, 19, 43, fill=INK_CHARCOAL, width=2.4)
        emblem.create_line(30, 15, 41, 43, fill=INK_CHARCOAL, width=2.4)
        emblem.create_line(22, 35, 38, 35, fill=GOLD_ACCENT, width=2.0)

        title_stack = ctk.CTkFrame(brand_box, fg_color="transparent")
        title_stack.pack(side="left", pady=6)

        ctk.CTkLabel(
            title_stack,
            text="P R E S E R V · A R T",
            font=("Georgia", 23),
            text_color=INK_CHARCOAL,
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_stack,
            text="Archivo Histórico de Pachuca  ·  Curaduría y Control Microclimático",
            font=("Georgia", 11, "italic"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", pady=(1, 0))

        # Derecha: Reloj de sala + Selector de Puerto + Botón Enlace
        ctrl_box = ctk.CTkFrame(top_band, fg_color="transparent")
        ctrl_box.pack(side="right", pady=14)

        self.lbl_reloj = ctk.CTkLabel(
            ctrl_box,
            text="--/--/----  --:--:--",
            font=("Consolas", 11),
            text_color=TEXT_SERIF_MUTED,
        )
        self.lbl_reloj.pack(side="left", padx=(0, 16))

        puertos = [p.device for p in serial.tools.list_ports.comports()] or [
            "COM8"
        ]
        self.combo_puertos = ctk.CTkComboBox(
            ctrl_box,
            values=puertos,
            width=105,
            height=32,
            corner_radius=2,
            font=("Consolas", 11),
            fg_color=BG_CANVAS,
            border_color=BORDER_GALLERY,
            button_color=GOLD_LIGHT,
            button_hover_color=GOLD_ACCENT,
            text_color=INK_CHARCOAL,
        )
        self.combo_puertos.pack(side="left", padx=6)

        self.btn_conectar = ctk.CTkButton(
            ctrl_box,
            text="CONECTAR TELEMETRÍA",
            width=165,
            height=32,
            corner_radius=2,
            border_width=1,
            border_color=GOLD_ACCENT,
            font=("Georgia", 10, "bold"),
            fg_color=INK_CHARCOAL,
            text_color=BG_HEADER,
            hover_color=GOLD_ACCENT,
            command=self.toggle_conexion,
        )
        self.btn_conectar.pack(side="left", padx=(6, 0))

        # Filete inferior + Sub-barra de secciones
        ctk.CTkFrame(
            header_wrap, fg_color=BORDER_GALLERY, height=1, corner_radius=0
        ).pack(fill="x", padx=28)

        nav_bar = ctk.CTkFrame(header_wrap, fg_color="transparent", height=28)
        nav_bar.pack(fill="x", padx=28)
        nav_bar.pack_propagate(False)

        ctk.CTkLabel(
            nav_bar,
            text="SALA I · VITRINA CLIMATIZADA      |      HIGROMETRÍA      ·      TERMOMETRÍA      ·      BARRERA ÓPTICA      ·      CALIDAD DE AIRE",
            font=("Consolas", 9, "bold"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(side="left", pady=4)

        ctk.CTkLabel(
            nav_bar,
            text="NODO STM32F410RB · 9600 BPS",
            font=("Consolas", 9),
            text_color=GOLD_ACCENT,
        ).pack(side="right", pady=4)

        ctk.CTkFrame(
            header_wrap, fg_color=BORDER_GALLERY, height=1, corner_radius=0
        ).pack(fill="x")

    def _construir_cuerpo(self):
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.pack(fill="both", expand=True, padx=24, pady=14)
        main_container.grid_columnconfigure(0, weight=3)
        main_container.grid_columnconfigure(1, weight=1)
        main_container.grid_rowconfigure(0, weight=1)

        # ================= COLUMNA IZQUIERDA (4 FICHAS + GRÁFICA) =================
        left_col = ctk.CTkFrame(main_container, fg_color="transparent")
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        left_col.grid_rowconfigure(0, weight=0)
        left_col.grid_rowconfigure(1, weight=1)
        left_col.grid_columnconfigure(0, weight=1)

        cards_grid = ctk.CTkFrame(left_col, fg_color="transparent")
        cards_grid.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        cards_grid.grid_columnconfigure((0, 1), weight=1)

        self.card_hum, self.val_hum, self.badge_hum, self.bar_hum = (
            self._crear_kpi_card(
                cards_grid,
                0,
                0,
                "I.  HUMEDAD RELATIVA",
                "Rango museográfico ideal: 45.0% – 55.0% HR",
                "--.- %",
                GOLD_ACCENT,
            )
        )
        self.card_temp, self.val_temp, self.badge_temp, self.bar_temp = (
            self._crear_kpi_card(
                cards_grid,
                0,
                1,
                "II.  TEMPERATURA DE SALA",
                "Estabilidad térmica requerida: 18.0°C – 24.0°C",
                "--.- °C",
                INK_CHARCOAL,
            )
        )
        self.card_tof, self.val_tof, self.badge_tof, self.bar_tof = (
            self._crear_kpi_card(
                cards_grid,
                1,
                0,
                "III.  PERÍMETRO DE PROXIMIDAD",
                "Distancia mínima de seguridad: > 100 mm",
                "--- mm",
                OLIVE_SAFE,
            )
        )
        self.card_gas, self.val_gas, self.badge_gas, self.bar_gas = (
            self._crear_kpi_card(
                cards_grid,
                1,
                1,
                "IV.  PUREZA ATMOSFÉRICA (VOC)",
                "Umbral libre de contaminantes: < 3500 ADC",
                "---- ADC",
                GOLD_ACCENT,
            )
        )

        # Registrador Gráfico estilo Catálogo
        chart_frame = ctk.CTkFrame(
            left_col,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        chart_frame.grid(row=1, column=0, sticky="nsew")

        chart_header = ctk.CTkFrame(chart_frame, fg_color="transparent")
        chart_header.pack(fill="x", padx=18, pady=(12, 2))

        ctk.CTkLabel(
            chart_header,
            text="REGISTRO HIGROMÉTRICO Y TÉRMICO EN VIVO",
            font=("Georgia", 12, "bold"),
            text_color=INK_CHARCOAL,
        ).pack(side="left")

        ctk.CTkLabel(
            chart_header,
            text="Banda de conservación (45% – 55% HR)",
            font=("Georgia", 10, "italic"),
            text_color=OLIVE_SAFE,
        ).pack(side="right")

        self._configurar_grafica(chart_frame)

        # ================= COLUMNA DERECHA (FICHA + CUSTODIA + BITÁCORA + CSV) =================
        right_col = ctk.CTkFrame(main_container, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_rowconfigure(3, weight=1)
        right_col.grid_columnconfigure(0, weight=1)

        # 0. Ficha Visual de la Pieza en Custodia (compacta para dar aire abajo)
        piece_card = ctk.CTkFrame(
            right_col,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        piece_card.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        self._renderizar_vista_pieza(piece_card)

        # 1. Estado de Vitrina (MC-38)
        self.panel_vitrina = ctk.CTkFrame(
            right_col,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        self.panel_vitrina.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        ctk.CTkLabel(
            self.panel_vitrina,
            text="ESTADO DEL RECINTO (MC-38)",
            font=("Consolas", 9, "bold"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", padx=14, pady=(8, 1))

        self.lbl_vitrina_estado = ctk.CTkLabel(
            self.panel_vitrina,
            text="Vitrina Cerrada y Sellada",
            font=("Georgia", 14, "bold"),
            text_color=OLIVE_SAFE,
        )
        self.lbl_vitrina_estado.pack(anchor="w", padx=14, pady=(0, 8))

        # 2. Actuadores (Relé + Buzzer)
        self.panel_actuador = ctk.CTkFrame(
            right_col,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        self.panel_actuador.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        ctk.CTkLabel(
            self.panel_actuador,
            text="SISTEMAS DE MITIGACIÓN",
            font=("Consolas", 9, "bold"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", padx=14, pady=(8, 2))

        self.lbl_ventilador = ctk.CTkLabel(
            self.panel_actuador,
            text="• Extractor / Relé: En reposo",
            font=("Georgia", 11),
            text_color=TEXT_SERIF_MUTED,
        )
        self.lbl_ventilador.pack(anchor="w", padx=14, pady=1)

        self.lbl_buzzer = ctk.CTkLabel(
            self.panel_actuador,
            text="• Alarma acústica: Silenciada",
            font=("Georgia", 11),
            text_color=TEXT_SERIF_MUTED,
        )
        self.lbl_buzzer.pack(anchor="w", padx=14, pady=(1, 8))

        # 3. Bitácora de Eventos + Expediente CSV (visible completo)
        log_frame = ctk.CTkFrame(
            right_col,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        log_frame.grid(row=3, column=0, sticky="nsew")

        ctk.CTkLabel(
            log_frame,
            text="BITÁCORA DE CONSERVACIÓN",
            font=("Consolas", 9, "bold"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", padx=14, pady=(8, 4))

        self.txt_log = ctk.CTkTextbox(
            log_frame,
            fg_color=BG_CANVAS,
            text_color=INK_CHARCOAL,
            font=("Consolas", 10),
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        self.txt_log.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self._agregar_log("Sala lista. Esperando enlace UART...")

        # Pie con el nombre completo del archivo CSV
        csv_box = ctk.CTkFrame(
            log_frame,
            fg_color=GOLD_LIGHT,
            corner_radius=2,
            border_width=1,
            border_color=GOLD_ACCENT,
        )
        csv_box.pack(fill="x", side="bottom", padx=12, pady=(0, 10))

        ctk.CTkLabel(
            csv_box,
            text="EXPEDIENTE CSV AUTOMÁTICO:",
            font=("Consolas", 9, "bold"),
            text_color=INK_CHARCOAL,
        ).pack(anchor="w", padx=10, pady=(5, 0))

        ctk.CTkLabel(
            csv_box,
            text=self.archivo_csv,
            font=("Consolas", 9, "bold"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", padx=10, pady=(0, 6))

    def _renderizar_vista_pieza(self, parent):
        img_path = None
        for ext in ("pieza_vitrina.jpg", "pieza_vitrina.png", "pieza_vitrina.jpeg"):
            if os.path.exists(ext):
                img_path = ext
                break

        if HAS_PIL and img_path:
            pil_img = Image.open(img_path)
            ctk_img = ctk.CTkImage(light_image=pil_img, size=(265, 74))
            ctk.CTkLabel(parent, text="", image=ctk_img).pack(
                padx=12, pady=(8, 4)
            )
        else:
            art = ctk.CTkCanvas(
                parent,
                width=265,
                height=68,
                bg=BG_CANVAS,
                highlightthickness=1,
                highlightbackground=BORDER_GALLERY,
            )
            art.pack(padx=12, pady=(8, 4))
            art.create_rectangle(20, 10, 74, 58, outline=GOLD_ACCENT, width=1.5)
            art.create_rectangle(25, 15, 69, 53, outline=INK_CHARCOAL, width=1.0)
            art.create_oval(37, 24, 57, 44, outline=CRIMSON_SEAL, width=1.4)
            art.create_line(92, 18, 242, 18, fill=INK_CHARCOAL, width=1.5)
            art.create_line(92, 29, 215, 29, fill=GOLD_ACCENT, width=1.2)
            art.create_line(92, 41, 238, 41, fill=BORDER_GALLERY, width=1.0)
            art.create_line(92, 50, 200, 50, fill=BORDER_GALLERY, width=1.0)

        ctk.CTkLabel(
            parent,
            text="PIEZA EN CUSTODIA · EXP. 001-HGO",
            font=("Georgia", 9, "bold"),
            text_color=INK_CHARCOAL,
        ).pack(anchor="w", padx=14, pady=(0, 6))

    def _crear_kpi_card(
        self, parent, row, col, titulo, subtitulo, valor_init, color_acento
    ):
        card = ctk.CTkFrame(
            parent,
            fg_color=BG_CARD,
            corner_radius=2,
            border_width=1,
            border_color=BORDER_GALLERY,
        )
        card.grid(
            row=row,
            column=col,
            padx=(0 if col == 0 else 7, 7 if col == 0 else 0),
            pady=(0 if row == 0 else 7, 7 if row == 0 else 0),
            sticky="nsew",
        )

        top_row = ctk.CTkFrame(card, fg_color="transparent")
        top_row.pack(fill="x", padx=16, pady=(10, 2))

        ctk.CTkLabel(
            top_row,
            text=titulo,
            font=("Georgia", 11, "bold"),
            text_color=INK_CHARCOAL,
        ).pack(side="left")

        badge = ctk.CTkLabel(
            top_row,
            text="EN ESPERA",
            font=("Consolas", 9, "bold"),
            fg_color=BG_CANVAS,
            text_color=TEXT_SERIF_MUTED,
            corner_radius=2,
            padx=8,
            pady=2,
        )
        badge.pack(side="right")

        lbl_val = ctk.CTkLabel(
            card,
            text=valor_init,
            font=("Georgia", 28, "bold"),
            text_color=INK_CHARCOAL,
        )
        lbl_val.pack(anchor="w", padx=16, pady=(2, 4))

        bar = ctk.CTkProgressBar(
            card,
            height=4,
            corner_radius=0,
            progress_color=color_acento,
            fg_color=BG_CANVAS,
        )
        bar.set(0.0)
        bar.pack(fill="x", padx=16, pady=(0, 6))

        ctk.CTkLabel(
            card,
            text=subtitulo,
            font=("Georgia", 10, "italic"),
            text_color=TEXT_SERIF_MUTED,
        ).pack(anchor="w", padx=16, pady=(0, 10))

        return card, lbl_val, badge, bar

    def _configurar_grafica(self, parent):
        self.fig = Figure(figsize=(6, 3.0), dpi=100, facecolor=BG_CARD)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor("#FAF8F5")

        self.ax.tick_params(colors=TEXT_SERIF_MUTED, labelsize=8)
        for spine in self.ax.spines.values():
            spine.set_color(BORDER_GALLERY)
            spine.set_linewidth(1.0)
        self.ax.grid(True, linestyle=":", alpha=0.6, color="#D5CEBE")
        self.ax.set_ylim(0, 105)

        self.ax.axhspan(45, 55, color=OLIVE_SAFE, alpha=0.10)
        self.ax.axhline(
            55, color=OLIVE_SAFE, linestyle="--", linewidth=1.0, alpha=0.75
        )
        self.ax.axhline(
            45, color=OLIVE_SAFE, linestyle="--", linewidth=1.0, alpha=0.75
        )

        (self.line_hum,) = self.ax.plot(
            [],
            [],
            color=CRIMSON_SEAL,
            linewidth=2.0,
            marker="o",
            markersize=2.8,
            label="Humedad Relativa (%)",
        )
        (self.line_temp,) = self.ax.plot(
            [],
            [],
            color=GOLD_ACCENT,
            linewidth=1.8,
            linestyle="-",
            label="Temperatura (°C)",
        )

        leg = self.ax.legend(
            loc="upper left",
            facecolor=BG_HEADER,
            edgecolor=BORDER_GALLERY,
            labelcolor=INK_CHARCOAL,
            fontsize=8,
            frameon=True,
        )
        leg.get_frame().set_linewidth(1.0)
        self.fig.tight_layout(pad=1.2)

        self.canvas = FigureCanvasTkAgg(self.fig, master=parent)
        self.canvas.get_tk_widget().pack(
            fill="both", expand=True, padx=14, pady=(4, 12)
        )

    def _actualizar_reloj(self):
        ahora = datetime.datetime.now().strftime("%d %b %Y  ·  %H:%M:%S").upper()
        self.lbl_reloj.configure(text=ahora)
        self.after(1000, self._actualizar_reloj)

    def _agregar_log(self, mensaje):
        hora = datetime.datetime.now().strftime("%H:%M:%S")
        self.txt_log.insert("end", f"[{hora}] {mensaje}\n")
        self.txt_log.see("end")

    # ================= CONEXIÓN BLUETOOTH / UART REAL =================
    def toggle_conexion(self):
        if not self.leyendo:
            puerto = self.combo_puertos.get()
            try:
                self.serial_conn = serial.Serial(puerto, 9600, timeout=1)
                self.leyendo = True
                self.btn_conectar.configure(
                    text="DESCONECTAR",
                    fg_color=CRIMSON_SEAL,
                    text_color=BG_HEADER,
                    border_color=CRIMSON_SEAL,
                    hover_color="#881337",
                )
                self._agregar_log(f"Conectado a STM32F4 en {puerto} (9600 bps)")
                threading.Thread(target=self.leer_uart, daemon=True).start()
            except Exception as e:
                self._agregar_log(f"Error UART: {e}")
        else:
            self.leyendo = False
            if self.serial_conn:
                self.serial_conn.close()
            self.btn_conectar.configure(
                text="CONECTAR TELEMETRÍA",
                fg_color=INK_CHARCOAL,
                text_color=BG_HEADER,
                border_color=GOLD_ACCENT,
                hover_color=GOLD_ACCENT,
            )
            self._agregar_log("Puerto Bluetooth desconectado.")

    def leer_uart(self):
        while self.leyendo:
            try:
                if self.serial_conn and self.serial_conn.in_waiting > 0:
                    linea = (
                        self.serial_conn.readline()
                        .decode("utf-8", errors="ignore")
                        .strip()
                    )
                    if not linea or linea.startswith("Temp_C"):
                        continue

                    partes = linea.split(",")
                    if len(partes) >= 5:
                        temp = float(partes[0])
                        hum = float(partes[1])
                        dist = int(partes[2])
                        gas = int(partes[3])
                        puerta_raw = partes[4].strip().upper()
                        puerta = 1 if puerta_raw in ("1", "ABIERTA") else 0

                        hw_buzzer = int(partes[5]) if len(partes) > 5 else None
                        hw_relay = int(partes[6]) if len(partes) > 6 else None

                        self.after(
                            0,
                            self.procesar_lectura,
                            temp,
                            hum,
                            dist,
                            gas,
                            puerta,
                            hw_buzzer,
                            hw_relay,
                        )
            except Exception:
                pass
            time.sleep(0.05)

    # ================= ACTUALIZACIÓN DE UI Y CSV =================
    def procesar_lectura(self, temp, hum, dist, gas, puerta, hw_buzzer=None, hw_relay=None):
        self.val_hum.configure(text=f"{hum:.1f} %")
        self.bar_hum.set(min(max(hum / 100.0, 0.0), 1.0))

        self.val_temp.configure(text=f"{temp:.1f} °C")
        self.bar_temp.set(min(max(temp / 50.0, 0.0), 1.0))

        if dist < 0:
            self.val_tof.configure(text="Sin eco")
            self.bar_tof.set(1.0)
        else:
            self.val_tof.configure(text=f"{dist} mm")
            self.bar_tof.set(min(max(dist / 500.0, 0.0), 1.0))

        self.val_gas.configure(text=f"{gas} ADC")
        self.bar_gas.set(min(max(gas / 4095.0, 0.0), 1.0))

        alerta_actual = "NOMINAL"
        ventilador_on = False
        buzzer_on = False

        # Control de Humedad (45% - 55%)
        if hum > 55.0:
            self.badge_hum.configure(
                text="EXCESO HR", fg_color=CRIMSON_SEAL, text_color=BG_HEADER
            )
            self.bar_hum.configure(progress_color=CRIMSON_SEAL)
            self.card_hum.configure(border_color=CRIMSON_SEAL)
            ventilador_on = True
            alerta_actual = f"HUMEDAD ELEVADA ({hum:.1f}%) -> EXTRACTOR ON"
        elif hum < 45.0:
            self.badge_hum.configure(
                text="BAJA HR", fg_color=AMBER_OCHRE, text_color=BG_HEADER
            )
            self.bar_hum.configure(progress_color=AMBER_OCHRE)
            self.card_hum.configure(border_color=AMBER_OCHRE)
            alerta_actual = f"HUMEDAD BAJA ({hum:.1f}%)"
        else:
            self.badge_hum.configure(
                text="ÓPTIMO", fg_color=OLIVE_SAFE, text_color=BG_HEADER
            )
            self.bar_hum.configure(progress_color=OLIVE_SAFE)
            self.card_hum.configure(border_color=BORDER_GALLERY)

        # Temperatura
        if 18.0 <= temp <= 24.0:
            self.badge_temp.configure(
                text="ESTABLE", fg_color=GOLD_LIGHT, text_color=INK_CHARCOAL
            )
            self.card_temp.configure(border_color=BORDER_GALLERY)
        else:
            self.badge_temp.configure(
                text="DERIVA °C", fg_color=AMBER_OCHRE, text_color=BG_HEADER
            )
            self.card_temp.configure(border_color=AMBER_OCHRE)

        # Proximidad ToF (< 100 mm)
        if 0 <= dist < 100:
            self.badge_tof.configure(
                text="PROXIMIDAD", fg_color=AMBER_OCHRE, text_color=BG_HEADER
            )
            self.bar_tof.configure(progress_color=AMBER_OCHRE)
            self.card_tof.configure(border_color=AMBER_OCHRE)
            buzzer_on = True
            alerta_actual = f"PROXIMIDAD DETECTADA ({dist} mm)"
        else:
            self.badge_tof.configure(
                text="DESPEJADO", fg_color=GOLD_LIGHT, text_color=OLIVE_SAFE
            )
            self.bar_tof.configure(progress_color=OLIVE_SAFE)
            self.card_tof.configure(border_color=BORDER_GALLERY)

        # Calidad de Aire MQ-135
        if gas > 3500:
            self.badge_gas.configure(
                text="VOC ALTO", fg_color=CRIMSON_SEAL, text_color=BG_HEADER
            )
            self.card_gas.configure(border_color=CRIMSON_SEAL)
            ventilador_on = True
            alerta_actual = f"GAS / VOC ELEVADO ({gas} ADC)"
        else:
            self.badge_gas.configure(
                text="LIMPIO", fg_color=GOLD_LIGHT, text_color=OLIVE_SAFE
            )
            self.card_gas.configure(border_color=BORDER_GALLERY)

        # Vitrina Magnética (MC-38)
        if puerta == 1:
            self.lbl_vitrina_estado.configure(
                text="Apertura de Vitrina!", text_color=CRIMSON_SEAL
            )
            self.panel_vitrina.configure(border_color=CRIMSON_SEAL)
            buzzer_on = True
            ventilador_on = True
            alerta_actual = "INTRUSIÓN: VITRINA ABIERTA -> RELÉ Y ALARMA ON"
        else:
            self.lbl_vitrina_estado.configure(
                text="Vitrina Cerrada y Sellada", text_color=OLIVE_SAFE
            )
            self.panel_vitrina.configure(border_color=BORDER_GALLERY)

        if hw_buzzer is not None:
            buzzer_on = bool(hw_buzzer)
        if hw_relay is not None:
            ventilador_on = bool(hw_relay)

        # Actuadores visuales
        if ventilador_on:
            self.lbl_ventilador.configure(
                text="• Extractor / Relé: Activo (ON)", text_color=AMBER_OCHRE
            )
            self.panel_actuador.configure(border_color=AMBER_OCHRE)
        else:
            self.lbl_ventilador.configure(
                text="• Extractor / Relé: En reposo", text_color=TEXT_SERIF_MUTED
            )
            self.panel_actuador.configure(border_color=BORDER_GALLERY)

        if buzzer_on:
            self.lbl_buzzer.configure(
                text="• Alarma acústica: Disparada", text_color=CRIMSON_SEAL
            )
        else:
            self.lbl_buzzer.configure(
                text="• Alarma acústica: Silenciada", text_color=TEXT_SERIF_MUTED
            )

        # Registrar cambios importantes en bitácora (con valores detallados)
        if alerta_actual != self.ultimo_estado_alerta:
            self._agregar_log(alerta_actual)
            self.ultimo_estado_alerta = alerta_actual

        # Actualizar Gráfica
        ahora_str = datetime.datetime.now().strftime("%H:%M:%S")
        self.hist_tiempos.append(ahora_str)
        self.hist_hum.append(hum)
        self.hist_temp.append(temp)

        x_vals = list(range(len(self.hist_hum)))
        self.line_hum.set_data(x_vals, list(self.hist_hum))
        self.line_temp.set_data(x_vals, list(self.hist_temp))
        self.ax.set_xlim(0, max(self.max_puntos - 1, len(x_vals)))
        self.canvas.draw_idle()

        # Guardar en CSV
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(
            self.archivo_csv, mode="a", newline="", encoding="utf-8"
        ) as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp,
                round(temp, 2),
                round(hum, 2),
                dist,
                gas,
                puerta,
                int(ventilador_on),
                alerta_actual,
            ])


if __name__ == "__main__":
    app = MonitorPatrimonioPro()
    app.mainloop()