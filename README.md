# GPS Tracker dengan Raspberry Pi CM4

Pelacak GPS berbasis Python: membaca data NMEA dari USB GPS Beitian, mencatatnya, dan menampilkan posisi pada peta web.

## Fitur
- Membaca kecepatan, posisi, arah, ketinggian, dan jumlah satelit
- Menyimpan data tiap 30 detik ke CSV, dikosongkan saat ganti hari
- Peta di browser dengan bar sinyal, 10 data terbaru, dan unduh CSV
- Buzzer berbunyi bila kecepatan di atas 50 km/jam
- Speedometer simulator untuk menguji buzzer tanpa berkendara
- Akses jarak jauh dengan Tailscale

## Perangkat
Raspberry Pi CM4 dan USB GPS Beitian.

## Alur
GPS (USB) → `gps_tracker.py` → `gps_log.csv` + `gps_now.json` → `dashboard.py` → browser

## Instalasi
```bash
sudo apt install python3-serial python3-nmea2
cp gps_tracker.py dashboard.py simulator.py buzzer_dummy.py /home/pi/
python3 /home/pi/gps_tracker.py   # uji coba, Ctrl+C untuk berhenti
sudo cp systemd/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gps-tracker gps-dashboard
```
Buka `http://<IP-Pi>:8000`. Peta memerlukan internet.

Untuk port tetap, tambahkan `--port /dev/ttyACM0 --baud 9600` pada `ExecStart`.

## Simulator
Jalankan `python3 /home/pi/simulator.py`, lalu buka `http://<IP-Pi>:8001`.
Buzzer ada di GPIO 11 (`raspi-gpio`). `buzzer_dummy.py` untuk tes lewat terminal.

## Keamanan
Dashboard tidak memakai password. Gunakan hanya di jaringan tepercaya atau lewat Tailscale, jangan port forwarding.
