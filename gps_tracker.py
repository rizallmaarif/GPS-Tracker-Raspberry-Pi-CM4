#!/usr/bin/env python3
"""GPS tracker untuk Raspberry Pi CM4 + USB GPS (NMEA 0183).

Instalasi:  sudo apt install python3-serial python3-nmea2
Jalankan:   python3 gps_tracker.py
"""
import argparse
import glob
import json
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pynmea2
import serial

BAUD_RATES = (9600, 38400, 115200, 4800)
BUZZER_PIN = "11"
BATAS_KMH = 50.0     # buzzer bunyi di atas kecepatan ini
MIN_SPEED_KMH = 2.0  # di bawah ini dianggap diam (noise GPS)
LOG_INTERVAL = 30    # simpan CSV tiap detik kelipatan ini (00 dan 30)


def baris(kolom):
    """Rapikan satu baris log: kolom rata dan dipisah tanda |."""
    lebar = (19, 11, 11, 9, 12, 10, 7)
    return " | ".join(f"{str(k):<{w}}" for k, w in zip(kolom, lebar)) + "\n"


def hapus_log_lama(logfile, hari_ini):
    """Kosongkan log (judul kolom tetap) bila datanya dari hari sebelumnya."""
    with open(logfile.name) as f:
        judul = f.readline()
        data_pertama = f.readline()
    if data_pertama and data_pertama[:10] < hari_ini:
        logfile.seek(0)
        logfile.truncate()
        logfile.write(judul)
        logfile.flush()


def buzzer(nyala):
    """Nyalakan/matikan buzzer. Kalau gagal, GPS tetap berjalan."""
    try:
        subprocess.run(["raspi-gpio", "set", BUZZER_PIN, "op", "dh" if nyala else "dl"],
                       check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"Buzzer gagal: {e}")


def baca_simulasi(file):
    """Kecepatan dari simulator.py; None bila tidak ada kiriman 5 detik terakhir."""
    try:
        if time.time() - file.stat().st_mtime < 5:
            return float(file.read_text())
    except (OSError, ValueError):
        pass
    return None


def berhenti(*_):
    """Saat service dihentikan, keluar lewat jalur yang sama dengan Ctrl+C."""
    raise KeyboardInterrupt


def find_gps():
    """Cari port dan baud rate yang mengeluarkan kalimat NMEA valid."""
    ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    for port in ports:
        for baud in BAUD_RATES:
            try:
                with serial.Serial(port, baud, timeout=1) as ser:
                    end = time.time() + 2.5
                    while time.time() < end:
                        line = ser.readline().decode("ascii", "ignore").strip()
                        if line.startswith("$G") and "*" in line:
                            try:
                                pynmea2.parse(line, check=True)
                                return port, baud
                            except pynmea2.ParseError:
                                pass
            except (serial.SerialException, OSError) as e:
                print(f"Tidak bisa membuka {port}: {e}")
                break
    return None


def track(port, baud, logfile):
    sats, alt, max_speed = 0, None, 0.0
    last_data = time.time()
    last_log = None

    with serial.Serial(port, baud, timeout=1) as ser:
        print(f"GPS terhubung di {port} @ {baud}")
        while True:
            line = ser.readline().decode("ascii", "ignore").strip()
            if not line:
                if time.time() - last_data > 5:
                    raise serial.SerialException("tidak ada data dari GPS")
                continue
            last_data = time.time()

            try:
                msg = pynmea2.parse(line, check=True)
            except pynmea2.ParseError:
                continue

            kind = getattr(msg, "sentence_type", "")
            if kind == "GGA":
                sats = int(msg.num_sats or 0)
                alt = msg.altitude
            elif kind == "RMC":
                # selama simulasi aktif, buzzer mengikuti angka simulator
                sim = baca_simulasi(Path(logfile.name).with_name("sim_speed.txt"))
                if sim is not None:
                    buzzer(sim > BATAS_KMH)
                if msg.status != "A":
                    if sim is None:
                        buzzer(False)  # sinyal hilang, jangan terus berbunyi
                    print(f"Menunggu sinyal (fix)... satelit: {sats}")
                    continue
                if msg.spd_over_grnd is None or not msg.datestamp or not msg.timestamp:
                    continue

                speed = float(msg.spd_over_grnd) * 1.852  # knot -> km/jam
                if speed < MIN_SPEED_KMH:
                    speed = 0.0
                max_speed = max(max_speed, speed)
                if sim is None:
                    buzzer(speed > BATAS_KMH)

                utc = datetime.combine(msg.datestamp, msg.timestamp.replace(tzinfo=None))
                local = utc.replace(tzinfo=timezone.utc).astimezone()

                arah = msg.true_course if msg.true_course is not None else "-"
                tinggi = alt if alt is not None else "-"
                print(f"Waktu     : {local:%d-%m-%Y %H:%M:%S}\n"
                      f"Latitude  : {msg.latitude:.6f}\n"
                      f"Longitude : {msg.longitude:.6f}\n"
                      f"Kecepatan : {speed:.1f} km/jam\n"
                      f"Maksimum  : {max_speed:.1f} km/jam\n"
                      f"Arah      : {arah} derajat\n"
                      f"Altitude  : {tinggi} m\n"
                      f"Satelit   : {sats}\n"
                      + "-" * 30)

                # data terbaru untuk dashboard web
                sementara = Path(logfile.name).with_name("gps_now.tmp")
                sementara.write_text(json.dumps({
                    "waktu": f"{local:%H:%M:%S}", "lat": f"{msg.latitude:.6f}",
                    "lon": f"{msg.longitude:.6f}", "speed": f"{speed:.1f}",
                    "alt": alt, "sats": sats}))
                sementara.replace(sementara.with_suffix(".json"))

                slot = local.replace(microsecond=0)
                if slot.second % LOG_INTERVAL == 0 and slot != last_log:
                    last_log = slot
                    hapus_log_lama(logfile, f"{local:%Y-%m-%d}")
                    logfile.write(baris([f"{local:%Y-%m-%d %H:%M:%S}",
                                         f"{msg.latitude:.6f}", f"{msg.longitude:.6f}",
                                         f"{speed:.2f}", arah, tinggi, sats]))
                    logfile.flush()


def main():
    signal.signal(signal.SIGTERM, berhenti)
    buzzer(False)
    ap = argparse.ArgumentParser(description="GPS tracker")
    ap.add_argument("--port", help="contoh: /dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=9600, help="dipakai bila --port diisi")
    ap.add_argument("--log", default="gps_log.csv")
    args = ap.parse_args()

    path = Path(args.log)
    is_new = not path.exists() or path.stat().st_size == 0

    with path.open("a", newline="") as f:
        if is_new:
            f.write(baris(["waktu", "latitude", "longitude", "speed_kmh",
                           "arah_derajat", "altitude_m", "satelit"]))
            f.flush()
        try:
            while True:
                found = (args.port, args.baud) if args.port else find_gps()
                if not found:
                    print("GPS tidak ditemukan, coba lagi...")
                    time.sleep(3)
                    continue
                try:
                    track(*found, f)
                except (serial.SerialException, OSError) as e:
                    buzzer(False)
                    print(f"Koneksi GPS bermasalah: {e}")
                    time.sleep(3)
        except KeyboardInterrupt:
            print(f"\nSelesai. Data tersimpan di {path}")
        finally:
            buzzer(False)


if __name__ == "__main__":
    main()
