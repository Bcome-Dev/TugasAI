# client_gui.py
# Chameleon Honeypot GUI – Versi 3.0
# Fitur: Grafik real-time, export log, animasi, status koneksi, logging persisten

import socket
import threading
import json
import time
from datetime import datetime
import os
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

# ───────────── Konfigurasi ─────────────
SERVER_HOST = '127.0.0.1'
SERVER_PORT = 65432
LOG_DIR = "logs"

# Buat folder logs
os.makedirs(LOG_DIR, exist_ok=True)

# ───────────── Kelas Dashboard ─────────────
class ChameleonHoneypotDashboard:
    def __init__(self, root: ctk.CTk):
        self.root = root
        self.root.title("CHAMELEON HONEYPOT SOC v3.0")
        self.root.geometry("1400x800")
        self.root.minsize(1100, 700)

        # Variabel GUI
        self.ports_var = ctk.StringVar(value="[80] [443]")
        self.connection_status = ctk.StringVar(value="Reconnecting...")
        self.score_history = []  # Untuk grafik
        self.max_history = 50
        self.critical_blink = False
        self.log_entries = []

        self.setup_ui()
        self.start_client_thread()

    def setup_ui(self):
        # Header
        header = ctk.CTkLabel(
            self.root,
            text="CHAMELEON HONEYPOT SOC v3.0",
            font=("Consolas", 36, "bold"),
            text_color="#00eeff"
        )
        header.pack(pady=15)

        # Status Koneksi
        self.conn_label = ctk.CTkLabel(
            self.root,
            textvariable=self.connection_status,
            font=("Consolas", 12),
            text_color="#ff5555"
        )
        self.conn_label.pack()

        # Frame Utama Tiga Kolom
        main_frame = ctk.CTkFrame(self.root, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # ─── Kolom Kiri: Active Ports + Export Button ───────────────
        left_frame = ctk.CTkFrame(main_frame, width=280, corner_radius=15, fg_color="#161616")
        left_frame.pack(side="left", fill="y", padx=(0, 15))

        ctk.CTkLabel(
            left_frame,
            text="ACTIVE PORTS",
            font=("Consolas", 16, "bold"),
            text_color="white"
        ).pack(pady=(20, 10))

        self.ports_display = ctk.CTkLabel(
            left_frame,
            textvariable=self.ports_var,
            font=("Consolas", 18),
            text_color="#40f0ff",
            justify="center"
        )
        self.ports_display.pack(pady=10)

        # Tombol Export Log
        export_btn = ctk.CTkButton(
            left_frame,
            text="💾 EXPORT LOGS",
            command=self.export_logs,
            font=("Consolas", 14, "bold"),
            fg_color="#005577",
            hover_color="#0077aa"
        )
        export_btn.pack(pady=20)

        # ─── Kolom Tengah: Live Logs + Grafik ───────────────────────
        center_frame = ctk.CTkFrame(main_frame, corner_radius=15, fg_color="#121212")
        center_frame.pack(side="left", fill="both", expand=True, padx=10)

        # Notebook-style: Logs & Graph
        tab_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        tab_frame.pack(fill="x", padx=15, pady=10)

        self.tab_logs = ctk.CTkButton(tab_frame, text="Live Logs", command=lambda: self.show_tab("logs"), width=120)
        self.tab_graph = ctk.CTkButton(tab_frame, text="Threat Graph", command=lambda: self.show_tab("graph"), width=120)
        self.tab_logs.pack(side="left", padx=5)
        self.tab_graph.pack(side="left", padx=5)

        self.current_tab = "logs"

        # Area konten
        self.content_frame = ctk.CTkFrame(center_frame, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=10, pady=(0, 15))

        # Logs
        self.log_box = ctk.CTkTextbox(
            self.content_frame,
            font=("Consolas", 13),
            fg_color="#0d0d0d",
            text_color="#00ffcc",
            wrap="none"
        )
        self.log_box.pack(fill="both", expand=True)
        self.log_box.configure(state="disabled")

        # Grafik (sembunyikan dulu)
        self.fig = Figure(figsize=(5, 3), facecolor="#121212")
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor("#121212")
        self.ax.tick_params(colors='white')
        self.ax.spines['bottom'].set_color('white')
        self.ax.spines['top'].set_color('white')
        self.ax.spines['left'].set_color('white')
        self.ax.spines['right'].set_color('white')
        self.ax.set_ylim(0, 100)
        self.ax.set_title("Threat Score (Last 50s)", color="#40f0ff", fontsize=12)
        self.ax.grid(True, color="#333333")

        self.canvas = FigureCanvasTkAgg(self.fig, self.content_frame)
        self.graph_widget = self.canvas.get_tk_widget()

        # ─── Kolom Kanan: Threat Gauge ───────────────────────
        right_frame = ctk.CTkFrame(main_frame, width=220, corner_radius=15, fg_color="#161616")
        right_frame.pack(side="right", fill="y", padx=(15, 0))

        ctk.CTkLabel(
            right_frame,
            text="THREAT\nLEVEL",
            font=("Consolas", 18, "bold"),
            text_color="white"
        ).pack(pady=(20, 5))

        self.score_label = ctk.CTkLabel(
            right_frame,
            text="0",
            font=("Consolas", 60, "bold"),
            text_color="green"
        )
        self.score_label.pack()

        self.status_label = ctk.CTkLabel(
            right_frame,
            text="SAFE",
            font=("Consolas", 20, "bold"),
            text_color="green"
        )
        self.status_label.pack(pady=5)

    def show_tab(self, tab_name):
        if tab_name == "logs":
            self.graph_widget.pack_forget()
            self.log_box.pack(fill="both", expand=True)
        elif tab_name == "graph":
            self.log_box.pack_forget()
            self.graph_widget.pack(fill="both", expand=True)
        self.current_tab = tab_name

    def update_gui_safe(self, data: dict):
        ports_str = " ".join(f"[{p}]" for p in data.get("ports", [80, 443]))
        score = data.get("score", 0)
        attack_type = data.get("type", "Unknown")

        if score < 40:
            status, color = "SAFE", "green"
        elif score < 80:
            status, color = "WARNING", "#ffcc00"
        else:
            status, color = "CRITICAL", "red"

        # Simpan untuk grafik
        self.score_history.append(score)
        if len(self.score_history) > self.max_history:
            self.score_history.pop(0)

        # Simpan log
        timestamp = datetime.now().strftime("%H:%M:%S")
        confidence = 99 if attack_type == "DDoS Attack" else 85 if attack_type == "Port Scanning" else 10
        log_entry = f"[{timestamp}] {attack_type} | Risk: {confidence}% | Score: {score}\n"
        self.log_entries.append(log_entry)

        self.root.after(0, self._apply_gui_updates, ports_str, str(score), status, color, log_entry)

    def _apply_gui_updates(self, ports_str, score_str, status, color, log_entry):
        # Update status koneksi
        self.connection_status.set("Connected")
        self.conn_label.configure(text_color="#00cc66")

        # Update port & status
        self.ports_var.set(ports_str)
        self.score_label.configure(text=score_str, text_color=color)
        self.status_label.configure(text=status, text_color=color)

        # Update log
        self.log_box.configure(state="normal")
        self.log_box.insert("end", log_entry)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

        # Update grafik
        self.ax.clear()
        self.ax.set_facecolor("#121212")
        self.ax.plot(self.score_history, color="#00eeff", linewidth=2)
        self.ax.set_ylim(0, 100)
        self.ax.set_title("Threat Score (Last 50s)", color="#40f0ff", fontsize=12)
        self.ax.tick_params(colors='white')
        for spine in self.ax.spines.values():
            spine.set_color('white')
        self.ax.grid(True, color="#333333")
        self.canvas.draw()

        # Animasi CRITICAL
        if status == "CRITICAL":
            self._blink_critical()
        else:
            self.score_label.configure(text_color=color)

    def _blink_critical(self):
        if not hasattr(self, '_blinking') or not self._blinking:
            self._blinking = True
            self._toggle_blink(5)  # 5 kali kedip

    def _toggle_blink(self, count):
        if count <= 0:
            self._blinking = False
            self.score_label.configure(text_color="red")
            return
        current = self.score_label.cget("text_color")
        new_color = "white" if current == "red" else "red"
        self.score_label.configure(text_color=new_color)
        self.root.after(300, self._toggle_blink, count - 1)

    def export_logs(self):
        if not self.log_entries:
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(LOG_DIR, f"honeypot_logs_{timestamp}.txt")
        try:
            with open(filepath, "w") as f:
                f.writelines(self.log_entries)
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"[✅] Logs exported to {filepath}\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        except Exception as e:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", f"[❌] Export failed: {e}\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

    def client_worker(self):
        while True:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.connect((SERVER_HOST, SERVER_PORT))
                    self.root.after(0, lambda: self.connection_status.set("Connected"))
                    self.root.after(0, lambda: self.conn_label.configure(text_color="#00cc66"))
                    buffer = ""

                    while True:
                        raw = sock.recv(1024)
                        if not raw:
                            break
                        buffer += raw.decode('utf-8')

                        while '\n' in buffer:
                            line, buffer = buffer.split('\n', 1)
                            line = line.strip()
                            if line:
                                try:
                                    data = json.loads(line)
                                    self.update_gui_safe(data)
                                except json.JSONDecodeError:
                                    continue

            except (ConnectionRefusedError, ConnectionResetError, OSError) as e:
                self.root.after(0, lambda: self.connection_status.set("Reconnecting..."))
                self.root.after(0, lambda: self.conn_label.configure(text_color="#ff5555"))
                time.sleep(3)
            except Exception as e:
                print(f"[❌ CLIENT] Error: {e}")
                time.sleep(3)

    def start_client_thread(self):
        thread = threading.Thread(target=self.client_worker, daemon=True)
        thread.start()


# ───────────── Entry Point ─────────────
if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    app = ctk.CTk()
    ChameleonHoneypotDashboard(app)
    app.mainloop()