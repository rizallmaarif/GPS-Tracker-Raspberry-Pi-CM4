#!/usr/bin/env python3
"""Masukkan kecepatan secara manual untuk menguji buzzer di GPIO 11."""
import subprocess

PIN = "11"
BATAS_KMH = 50.0


def buzzer(nyala):
    subprocess.run(["raspi-gpio", "set", PIN, "op", "dh" if nyala else "dl"], check=True)


def main():
    print(f"Ketik kecepatan (km/jam) lalu Enter. Ketik q untuk keluar. Batas: {BATAS_KMH:g}")
    buzzer(False)
    try:
        while True:
            teks = input("Kecepatan: ").strip().replace(",", ".")
            if teks.lower() == "q":
                break
            try:
                speed = float(teks)
            except ValueError:
                print("Masukkan angka, contoh: 55")
                continue
            lewat = speed > BATAS_KMH
            buzzer(lewat)
            print(f"  {speed:g} km/jam -> Buzzer {'NYALA' if lewat else 'mati'}")
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        buzzer(False)  # pastikan buzzer mati saat program berhenti


if __name__ == "__main__":
    main()
