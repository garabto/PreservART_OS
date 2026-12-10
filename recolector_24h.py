import csv
from datetime import datetime
import os
import time
import serial

PUERTO = "/dev/rfcomm0"   # Usa "/dev/ttyACM0" si mandas datos por el cable USB
BAUDRATE = 9600           # Usa 115200 si usas "/dev/ttyACM0"

carpeta = os.path.dirname(os.path.abspath(__file__))
archivo_csv = os.path.join(
    carpeta, f"expediente_24h_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
)

with open(archivo_csv, "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerow([
        "Timestamp",
        "Temperatura_C",
        "Humedad_Relativa_%",
        "Distancia_ToF_mm",
        "Calidad_Aire_ADC",
        "Vitrina_Abierta",
        "Buzzer_Activo",
        "Rele_Activo",
    ])

print(f"[PRESERV·ART] Grabando telemetría 24h en: {archivo_csv}")

while True:
    try:
        with serial.Serial(PUERTO, BAUDRATE, timeout=2) as ser, open(
            archivo_csv, "a", newline="", encoding="utf-8"
        ) as f:
            writer = csv.writer(f)
            while True:
                linea = ser.readline().decode("utf-8", errors="ignore").strip()
                if not linea or linea.startswith("Temp_C"):
                    continue

                partes = linea.split(",")
                if len(partes) >= 7:
                    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    puerta = (
                        1
                        if partes[4].strip().upper() in ("1", "ABIERTA")
                        else 0
                    )
                    fila = [
                        ahora,
                        partes[0],
                        partes[1],
                        partes[2],
                        partes[3],
                        puerta,
                        partes[5],
                        partes[6],
                    ]
                    writer.writerow(fila)
                    f.flush()
    except Exception as e:
        print(f"[RECONECTANDO EN 3S] {e}")
        time.sleep(3)