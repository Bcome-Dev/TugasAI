# server.py
# Chameleon Honeypot Server – Versi 3.0
# Fitur: Thread-safe state, logging support, robust port logic

import socket
import threading
import time
import random
import json
import os

# ───────────── Konfigurasi ─────────────
HOST = '127.0.0.1'
PORT = 65432
PORT_POOL = [21, 22, 23, 80, 443, 3306, 8080, 5000, 666, 1337]
TRAP_PORTS = {666, 1337}

# Thread-safe lock
state_lock = threading.Lock()

# ───────────── Simulasi Traffic Generator ─────────────
def traffic_generator(shared_state, lock):
    """Mengisi shared_state dengan data lalu lintas simulasi setiap 2 detik."""
    while True:
        ip = ".".join(str(random.randint(1, 255)) for _ in range(4))
        packet_size = random.randint(0, 2000)
        req_count = random.randint(0, 1000)

        # Naive Bayes Simulation
        if req_count > 800 and packet_size < 100:
            attack_type = "DDoS Attack"
        elif req_count > 200 and 100 <= packet_size <= 1500:
            attack_type = "Port Scanning"
        else:
            attack_type = "Normal Traffic"

        # Fuzzy Logic Threat Score
        if attack_type == "DDoS Attack" or req_count > 600:
            threat_score = random.randint(80, 100)
        elif attack_type == "Port Scanning" and 200 <= req_count <= 600:
            threat_score = random.randint(40, 79)
        else:
            threat_score = random.randint(0, 39)

        # Generate & Test: Adaptasi Port
        if threat_score > 80:  # CRITICAL
            ports = sorted(set(random.sample(PORT_POOL, k=min(8, len(PORT_POOL)))) | TRAP_PORTS)
        elif threat_score > 40:  # WARNING
            ports = sorted(random.sample(PORT_POOL, k=min(5, len(PORT_POOL))))
        else:  # SAFE
            ports = [80, 443]

        # Update state dengan lock
        with lock:
            shared_state.update({
                'ip': ip,
                'type': attack_type,
                'score': threat_score,
                'ports': ports
            })

        time.sleep(2)


# ───────────── Server Utama ─────────────
def main():
    shared_state = {
        'ip': '192.168.1.100',
        'type': 'Normal Traffic',
        'score': 0,
        'ports': [80, 443]
    }

    # Jalankan generator di latar belakang
    gen_thread = threading.Thread(target=traffic_generator, args=(shared_state, state_lock), daemon=True)
    gen_thread.start()

    # Siapkan socket server
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((HOST, PORT))
        server_socket.listen()
        print(f"[✅ SERVER] Chameleon Honeypot v3.0 aktif di {HOST}:{PORT}")

        while True:
            try:
                conn, addr = server_socket.accept()
                print(f"[🔌] Koneksi baru dari {addr}")

                while True:
                    with state_lock:
                        payload = json.dumps(shared_state) + "\n"
                    try:
                        conn.sendall(payload.encode('utf-8'))
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        print(f"[⚠️] Koneksi ke {addr} terputus.")
                        break
                    time.sleep(2.0)

            except KeyboardInterrupt:
                print("\n[🛑] Server dimatikan oleh pengguna.")
                break
            except Exception as e:
                print(f"[❌] Error server: {e}")
                continue


if __name__ == "__main__":
    # Buat folder logs jika belum ada
    os.makedirs("logs", exist_ok=True)
    main()