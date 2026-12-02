import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
import subprocess
import sounddevice as sd
import soundfile as sf
import numpy as np
import threading
import time
import re
import whisper

# Mengatur tema tampilan dasar
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("dark-blue")

class StemSyncApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Konfigurasi Jendela Utama (Rasio 16:9 Landscape)
        self.title("StemSync ARA (Smart Audio Router, AI Lyrics & Demucs All-in-One)")
        self.geometry("960x540")
        self.resizable(False, False)

        # Variabel kontrol audio & routing
        self.selected_folder = ""
        self.is_playing = False
        self.is_paused = False
        self.stream_a = None
        self.stream_b = None
        
        self.audio_stems = {}
        self.pointer_a = 0
        self.pointer_b = 0
        self.fs = 44100
        self.total_duration = 0
        self.current_time = 0
        self.progress_thread = None
        self.is_seeking = False
        
        # Penyimpanan data lirik terstruktur & elemen UI lirik
        self.lyrics_timed = []
        self.lyric_labels = []
        self.current_active_lyric_index = -1
        
        # Penanda untuk mengunci lirik manual agar tidak tertimpa lirik otomatis folder
        self.manual_loaded = False

        # Ambil daftar perangkat audio yang valid
        self.devices = sd.query_devices()
        self.device_list = [f"{i}: {d['name']}" for i, d in enumerate(self.devices) if d['max_output_channels'] > 0]

        # --- HEADER ---
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(fill="x", padx=20, pady=(15, 10))

        self.title_label = ctk.CTkLabel(
            self.header_frame, 
            text="🎵 StemSync ARA (Smart Routing, Demucs & AI LRC)", 
            font=ctk.CTkFont(size=20, weight="bold")
        )
        self.title_label.pack(side="left")

        # --- MAIN CONTAINER (2 KOLOM SPLIT SCREEN) ---
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. KOLOM KIRI (MIXER & DEVICE ROUTING)
        self.left_frame = ctk.CTkFrame(self.main_container, width=480)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        self.mixer_title = ctk.CTkLabel(
            self.left_frame, 
            text="MIXER & DEVICE ROUTING", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.mixer_title.pack(anchor="w", padx=15, pady=(10, 5))

        # Pengaturan Perangkat Output (Routing)
        frame_dev = ctk.CTkFrame(self.left_frame, fg_color="#2b2b2b")
        frame_dev.pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(frame_dev, text="Output 1 (Headset -> Fokus Vokal):", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(5, 0))
        default_headset = self.device_list[0] if self.device_list else ""
        self.combo_a = ctk.CTkComboBox(frame_dev, values=self.device_list, width=420)
        self.combo_a.set(default_headset)
        self.combo_a.pack(padx=10, pady=(2, 5))

        ctk.CTkLabel(frame_dev, text="Output 2 (Speaker -> Fokus Instrumen):", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(5, 0))
        default_speaker = self.device_list[0] if self.device_list else ""
        self.combo_b = ctk.CTkComboBox(frame_dev, values=self.device_list, width=420)
        self.combo_b.set(default_speaker)
        self.combo_b.pack(padx=10, pady=(2, 10))

        # Tombol Integrasi Demucs & Pilih Folder Stems
        btn_action_frame = ctk.CTkFrame(self.left_frame, fg_color="transparent")
        btn_action_frame.pack(fill="x", padx=15, pady=8)

        self.btn_pisah = ctk.CTkButton(
            btn_action_frame, text="✂️ Pisah Vokal (Demucs)", 
            fg_color="#B22222", hover_color="#8B0000", height=32,
            command=self.run_demucs_thread
        )
        self.btn_pisah.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.btn_load = ctk.CTkButton(
            btn_action_frame, text="📂 Pilih Folder Stems", 
            fg_color="#5D43C6", hover_color="#4b359f", height=32,
            command=self.load_song_folder
        )
        self.btn_load.pack(side="right", fill="x", expand=True, padx=(5, 0))

        self.lbl_folder = ctk.CTkLabel(self.left_frame, text="Folder: Belum ada folder dipilih", text_color="gray", font=ctk.CTkFont(size=11))
        self.lbl_folder.pack(anchor="w", padx=15, pady=(0, 5))

        # Virtual Mixer Sliders (Volume Kontrol per Instrumen)
        self.stem_controls = {}
        stem_names = [("Vocals", "vocals"), ("Drums", "drums"), ("Bass", "bass"), ("Other / Gitar", "other")]

        for label_text, key in stem_names:
            f = ctk.CTkFrame(self.left_frame, fg_color="transparent")
            f.pack(fill="x", padx=15, pady=2)
            
            ctk.CTkLabel(f, text=label_text, width=90, anchor="w", font=ctk.CTkFont(size=11)).pack(side="left")
            
            slider = ctk.CTkSlider(f, from_=0.0, to=1.0, number_of_steps=100)
            slider.set(1.0)
            slider.pack(side="left", fill="x", expand=True, padx=5)
            
            self.stem_controls[key] = slider

        # 2. KOLOM KANAN (PLAYER & KARAOKE LRC)
        self.right_frame = ctk.CTkFrame(self.main_container, width=450)
        self.right_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))

        self.player_title = ctk.CTkLabel(
            self.right_frame, 
            text="PLAYER & AI KARAOKE LRC", 
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.player_title.pack(anchor="w", padx=15, pady=(15, 5))

        self.song_label = ctk.CTkLabel(
            self.right_frame, 
            text="Judul: [ 🎶 Belum ada lagu dipilih ]", 
            font=ctk.CTkFont(size=12)
        )
        self.song_label.pack(anchor="w", padx=15, pady=5)

        # Seekbar / Progress Bar Interaktif
        self.progressbar = ctk.CTkSlider(self.right_frame, from_=0.0, to=1.0, number_of_steps=1000, command=self.on_seek)
        self.progressbar.set(0.0)  
        self.progressbar.pack(fill="x", padx=15, pady=10)

        self.time_label = ctk.CTkLabel(self.right_frame, text="00:00 / 00:00", font=ctk.CTkFont(size=11))
        self.time_label.pack(anchor="w", padx=15)

        # Tombol Kontrol Play, Pause, Stop
        self.btn_frame = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        self.btn_frame.pack(anchor="w", padx=15, pady=10)

        self.btn_start = ctk.CTkButton(
            self.btn_frame, text="▶ Play Routing", width=100, 
            fg_color="green", hover_color="#228B22",
            command=self.start_audio
        )
        self.btn_start.pack(side="left", padx=(0, 8))

        self.btn_pause = ctk.CTkButton(
            self.btn_frame, text="⏸ Pause", width=90, 
            fg_color="orange", hover_color="#CC8400",
            command=self.pause_audio, state="disabled"
        )
        self.btn_pause.pack(side="left", padx=(0, 8))

        self.btn_stop = ctk.CTkButton(
            self.btn_frame, text="⏹ Stop", width=90, 
            fg_color="red", hover_color="#B22222",
            command=self.stop_audio, state="disabled"
        )
        self.btn_stop.pack(side="left")

        # Kotak Lirik Karaoke Dinamis
        self.separator = ctk.CTkFrame(self.right_frame, height=2, fg_color="#333333")
        self.separator.pack(fill="x", padx=15, pady=5)

        self.lyrics_scroll = ctk.CTkScrollableFrame(self.right_frame, fg_color="#141414", height=80)
        self.lyrics_scroll.pack(fill="both", expand=True, padx=15, pady=(5, 5))
        
        self.init_instruction_label = ctk.CTkLabel(
            self.lyrics_scroll, 
            text="Silakan pilih folder stems lagu...\nLirik berjalan otomatis akan muncul di sini.", 
            text_color="#888888", 
            font=ctk.CTkFont(size=12),
            justify="center"
        )
        self.init_instruction_label.pack(pady=20)

        # Tombol AI Whisper & Manual Load
        btn_lrc_frame = ctk.CTkFrame(self.right_frame, fg_color="transparent")
        btn_lrc_frame.pack(fill="x", padx=15, pady=(0, 10))

        self.btn_ai_lrc = ctk.CTkButton(
            btn_lrc_frame, text="✨ Generate Lirik AI (Whisper)", 
            fg_color="#5D43C6", hover_color="#4b359f", height=28,
            command=self.generate_ai_lyrics_thread
        )
        self.btn_ai_lrc.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.btn_load_lrc = ctk.CTkButton(
            btn_lrc_frame, text="📂 Muat Manual", 
            fg_color="#333333", hover_color="#444444", height=28, width=100,
            command=self.browse_lyrics_file
        )
        self.btn_load_lrc.pack(side="right")

        # --- FOOTER ---
        self.footer_label = ctk.CTkLabel(
            self, 
            text="[ Skripsi Project - StemSync ARA ]", 
            font=ctk.CTkFont(size=11), 
            text_color="gray"
        )
        self.footer_label.pack(side="right", padx=20, pady=2)

        self.lbl_status = ctk.CTkLabel(self, text="Status: Siap digunakan (All-in-One)", text_color="blue", font=ctk.CTkFont(size=11, slant="italic"))
        self.lbl_status.pack(anchor="w", padx=20, pady=2)

    def run_demucs_thread(self):
        file_path = filedialog.askopenfilename(
            title="Pilih File Lagu Mentah (MP3 / WAV)",
            filetypes=[("Audio Files", "*.mp3 *.wav *.flac *.m4a"), ("All Files", "*.*")]
        )
        if not file_path:
            return

        self.btn_pisah.configure(state="disabled", text="⏳ Demucs Memisahkan Vokal...")
        self.lbl_status.configure(text="Status: AI Demucs sedang memproses pemisahan audio (tunggu beberapa saat)...", text_color="orange")

        def process_demucs():
            try:
                cleaned_path = file_path.strip('"\'')
                cmd = f'demucs -n htdemucs "{cleaned_path}"'
                result = subprocess.run(cmd, capture_output=True, text=True, shell=True)

                if result.returncode == 0:
                    self.lbl_status.configure(text="Status: Pemisahan Demucs berhasil! Silakan pilih folder hasil.", text_color="green")
                    messagebox.showinfo("Sukses Demucs", "Pemisahan stems berhasil!\nFile tersimpan di folder 'separated/htdemucs/'. Silakan klik 'Pilih Folder Stems' untuk membukanya.")
                else:
                    self.lbl_status.configure(text="Status: Gagal memproses Demucs", text_color="red")
                    messagebox.showerror("Error Demucs", f"Terjadi kesalahan:\n{result.stderr}")
            except Exception as e:
                messagebox.showerror("Error", f"Gagal menjalankan Demucs: {e}")
            finally:
                self.btn_pisah.configure(state="normal", text="✂️ Pisah Vokal (Demucs)")

        threading.Thread(target=process_demucs, daemon=True).start()

    def load_song_folder(self):
        folder_path = filedialog.askdirectory(title="Pilih Folder Stems Lagu")
        if folder_path:
            required_files = ["vocals.wav", "drums.wav", "bass.wav", "other.wav"]
            files_in_folder = os.listdir(folder_path)
            if all(any(f in item for item in files_in_folder) for f in required_files):
                self.selected_folder = folder_path
                self.manual_loaded = False  
                folder_name = os.path.basename(folder_path)
                self.lbl_folder.configure(text=f"Folder: {folder_name}", text_color="black")
                self.song_label.configure(text=f"Judul: [ 🎶 {folder_name} ]")
                self.auto_load_lyrics(folder_path)
            else:
                messagebox.showerror("Error", "Folder tidak valid! Pastikan folder berisi file vocals.wav, drums.wav, bass.wav, dan other.wav.")

    def auto_load_lyrics(self, folder_path):
        if self.manual_loaded:
            return

        found_lyrics = False
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                if file.endswith((".lrc", ".txt")):
                    lrc_path = os.path.join(root, file)
                    self.parse_and_load_lyrics(lrc_path)
                    found_lyrics = True
                    break
            if found_lyrics:
                break
        
        if not found_lyrics:
            self.lyrics_timed = []
            self.clear_lyrics_ui()
            lbl = ctk.CTkLabel(self.lyrics_scroll, text="Lirik belum ada. Klik '✨ Generate Lirik AI' atau '📂 Muat Manual'.", text_color="#888888", font=ctk.CTkFont(size=12))
            lbl.pack(pady=20)

    def clear_lyrics_ui(self):
        for widget in self.lyrics_scroll.winfo_children():
            widget.destroy()
        self.lyric_labels = []
        self.current_active_lyric_index = -1

    def generate_ai_lyrics_thread(self):
        if not self.selected_folder:
            messagebox.showwarning("Peringatan", "Pilih folder lagu stems terlebih dahulu!")
            return
        
        vocals_path = os.path.join(self.selected_folder, "vocals.wav")
        if not os.path.exists(vocals_path):
            messagebox.showerror("Error", "File 'vocals.wav' tidak ditemukan di folder ini!")
            return

        self.btn_ai_lrc.configure(state="disabled", text="⏳ Sedang Menerjemahkan AI...")
        self.lbl_status.configure(text="Status: AI Whisper sedang mentranskripsi vokal (offline)...", text_color="orange")

        def run_whisper():
            try:
                model = whisper.load_model("base")
                result = model.transcribe(vocals_path, language="id", word_timestamps=True)

                folder_name = os.path.basename(self.selected_folder)
                lrc_path = os.path.join(self.selected_folder, f"{folder_name}.lrc")

                with open(lrc_path, "w", encoding="utf-8") as f:
                    for segment in result["segments"]:
                        start_sec = segment["start"]
                        minutes = int(start_sec // 60)
                        seconds = int(start_sec % 60)
                        milliseconds = int(int((start_sec % 1) * 100) / 10)
                        
                        time_tag = f"[{minutes:02d}:{seconds:02d}.{milliseconds:01d}]"
                        text = segment["text"].strip()
                        f.write(f"{time_tag}{text}\n")

                self.manual_loaded = False  
                self.parse_and_load_lyrics(lrc_path)
                self.lbl_status.configure(text="Status: Lirik AI Whisper berhasil dibuat & disimpan!", text_color="green")
                messagebox.showinfo("Sukses", "Lirik otomatis berhasil digenerate oleh AI Whisper!")
            except Exception as e:
                messagebox.showerror("Error AI", f"Gagal memproses Whisper AI: {e}\nPastikan FFmpeg sudah terpasang dengan benar.")
                self.lbl_status.configure(text="Status: Gagal generate lirik AI", text_color="red")
            finally:
                self.btn_ai_lrc.configure(state="normal", text="✨ Generate Lirik AI (Whisper)")

        threading.Thread(target=run_whisper, daemon=True).start()

    def browse_lyrics_file(self):
        file_path = filedialog.askopenfilename(
            title="Pilih File Lirik Manual", 
            filetypes=[("Lirik Files", "*.lrc *.txt"), ("All Files", "*.*")]
        )
        if file_path:
            self.manual_loaded = True  
            self.lyrics_timed = []
            self.clear_lyrics_ui()
            
            self.parse_and_load_lyrics(file_path)
            
            if self.is_playing or self.current_time > 0:
                self.update_lyrics_display(self.current_time)
            
            file_name = os.path.basename(file_path)
            self.lbl_status.configure(text=f"Status: Berhasil memuat lirik manual ({file_name})", text_color="green")

    def parse_and_load_lyrics(self, file_path):
        self.lyrics_timed = []
        self.clear_lyrics_ui()
        
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            
            pattern = re.compile(r'\[(\d{2}):(\d{2})(?:\.(\d{1,3}))?\]')

            for line in lines:
                matches = pattern.findall(line)
                clean_text = pattern.sub('', line).strip()
                if matches and clean_text:
                    for m in matches:
                        minutes = int(m[0])
                        seconds = int(m[1])
                        fraction = int(m[2]) if m[2] else 0
                        if len(m[2]) == 1:
                            fraction *= 100
                        elif len(m[2]) == 2:
                            fraction *= 10
                        
                        total_seconds = minutes * 60 + seconds + (fraction / 1000.0)
                        self.lyrics_timed.append((total_seconds, clean_text))
                elif clean_text:
                    self.lyrics_timed.append((0.0, clean_text))

            self.lyrics_timed.sort(key=lambda x: x[0])

            for idx, (t, text) in enumerate(self.lyrics_timed):
                lbl = ctk.CTkLabel(
                    self.lyrics_scroll, 
                    text=text, 
                    text_color="#666666", 
                    font=ctk.CTkFont(size=14, weight="bold"),
                    anchor="w",
                    justify="left",
                    wraplength=310
                )
                lbl.pack(anchor="w", padx=10, pady=8)
                self.lyric_labels.append(lbl)

            if self.lyrics_timed and (self.is_playing or self.current_time > 0):
                self.update_lyrics_display(self.current_time)

        except Exception as e:
            messagebox.showerror("Error", f"Gagal memproses file lirik: {e}")

    def update_lyrics_display(self, current_time):
        if not self.lyrics_timed:
            return

        active_idx = -1
        for idx, (t, text) in enumerate(self.lyrics_timed):
            if current_time >= t:
                active_idx = idx
            else:
                break

        if active_idx != -1 and active_idx != self.current_active_lyric_index:
            self.current_active_lyric_index = active_idx
            
            for idx, lbl in enumerate(self.lyric_labels):
                if idx == active_idx:
                    lbl.configure(text_color="#FFFFFF", font=ctk.CTkFont(size=15, weight="bold"))
                else:
                    lbl.configure(text_color="#666666", font=ctk.CTkFont(size=14, weight="bold"))
            
            try:
                total_lines = len(self.lyric_labels)
                if total_lines > 0:
                    scroll_fraction = max(0.0, min(1.0, (active_idx - 1) / float(total_lines)))
                    self.lyrics_scroll._parent_canvas.yview_moveto(scroll_fraction)
            except Exception:
                pass

    def load_stems_data(self):
        self.audio_stems = {}
        max_len = 0
        for key in ["vocals", "drums", "bass", "other"]:
            file_path = os.path.join(self.selected_folder, f"{key}.wav")
            data, self.fs = sf.read(file_path, dtype='float32')
            if len(data.shape) == 1:
                data = np.column_stack((data, data))
            self.audio_stems[key] = data
            if len(data) > max_len:
                max_len = len(data)

        self.total_duration = max_len / self.fs

        for key in self.audio_stems:
            d = self.audio_stems[key]
            if len(d) < max_len:
                padding = np.zeros((max_len - len(d), 2), dtype=np.float32)
                self.audio_stems[key] = np.vstack((d, padding))

    def on_seek(self, value):
        if self.is_playing and self.total_duration > 0:
            self.is_seeking = True
            target_time = float(value) * self.total_duration
            self.pointer_a = int(target_time * self.fs)
            self.pointer_b = int(target_time * self.fs)
            self.current_time = target_time
            self.update_lyrics_display(self.current_time)
            self.is_seeking = False

    def update_progress(self):
        while self.is_playing:
            if not self.is_paused and not self.is_seeking and self.total_duration > 0:
                self.current_time = self.pointer_a / self.fs
                if self.current_time > self.total_duration:
                    self.current_time = self.total_duration
                
                progress_val = self.current_time / self.total_duration
                self.progressbar.set(progress_val)
                
                cur_m, cur_s = divmod(int(self.current_time), 60)
                tot_m, tot_s = divmod(int(self.total_duration), 60)
                time_str = f"{cur_m:02d}:{cur_s:02d} / {tot_m:02d}:{tot_s:02d}"
                self.time_label.configure(text=time_str)

                self.update_lyrics_display(self.current_time)

                if self.current_time >= self.total_duration:
                    self.stop_audio()
                    break
            time.sleep(0.1)

    def start_audio(self):
        if not self.selected_folder:
            messagebox.showwarning("Peringatan", "Harap pilih folder lagu stems terlebih dahulu!")
            return

        dev_a_str = self.combo_a.get()
        dev_b_str = self.combo_b.get()

        if not dev_a_str or not dev_b_str:
            messagebox.showwarning("Peringatan", "Harap pilih kedua perangkat output!")
            return

        try:
            dev_a_idx = int(dev_a_str.split(":")[0])
            dev_b_idx = int(dev_b_str.split(":")[0])
        except Exception as e:
            messagebox.showerror("Error", f"Gagal membaca indeks perangkat: {e}")
            return

        if dev_a_idx == dev_b_idx:
            messagebox.showwarning("Peringatan", "Perangkat Output 1 dan 2 tidak boleh sama agar routing efektif!")
            return

        try:
            if not self.is_paused:
                self.load_stems_data()
                self.pointer_a = 0
                self.pointer_b = 0

            def callback_a(outdata, frames, time_info, status):
                if self.is_paused or self.is_seeking:
                    outdata.fill(0)
                    return
                
                max_len = len(self.audio_stems["vocals"])
                if self.pointer_a >= max_len:
                    outdata.fill(0)
                    return
                
                end_ptr = min(self.pointer_a + frames, max_len)
                actual_frames = end_ptr - self.pointer_a
                
                vol_vocal = self.stem_controls["vocals"].get()
                chunk = self.audio_stems["vocals"][self.pointer_a:end_ptr] * vol_vocal
                
                if actual_frames < frames:
                    padding = np.zeros((frames - actual_frames, 2), dtype=np.float32)
                    chunk = np.vstack((chunk, padding))
                
                self.pointer_a += actual_frames
                outdata[:] = chunk

            def callback_b(outdata, frames, time_info, status):
                if self.is_paused or self.is_seeking:
                    outdata.fill(0)
                    return
                
                max_len = len(self.audio_stems["drums"])
                if self.pointer_b >= max_len:
                    outdata.fill(0)
                    return
                
                end_ptr = min(self.pointer_b + frames, max_len)
                actual_frames = end_ptr - self.pointer_b
                
                chunk = np.zeros((actual_frames, 2), dtype=np.float32)
                for key in ["drums", "bass", "other"]:
                    vol = self.stem_controls[key].get()
                    stem_chunk = self.audio_stems[key][self.pointer_b:end_ptr]
                    chunk += stem_chunk * vol
                
                if actual_frames < frames:
                    padding = np.zeros((frames - actual_frames, 2), dtype=np.float32)
                    chunk = np.vstack((chunk, padding))
                
                self.pointer_b += actual_frames
                outdata[:] = chunk

            target_fs = 44100
            block_size = 1024
            
            if not self.is_playing:
                self.stream_a = sd.OutputStream(
                    device=dev_a_idx, samplerate=target_fs, channels=2, 
                    blocksize=block_size, callback=callback_a
                )
                self.stream_b = sd.OutputStream(
                    device=dev_b_idx, samplerate=target_fs, channels=2, 
                    blocksize=block_size, callback=callback_b
                )
                self.stream_a.start()
                self.stream_b.start()

            self.is_playing = True
            self.is_paused = False

            if self.progress_thread is None or not self.progress_thread.is_alive():
                self.progress_thread = threading.Thread(target=self.update_progress, daemon=True)
                self.progress_thread.start()

            self.btn_start.configure(state="disabled")
            self.btn_pause.configure(state="normal", text="⏸ Pause")
            self.btn_stop.configure(state="normal")
            self.lbl_status.configure(text="Status: Memutar Smart Routing (Live Lyrics Active)", text_color="green")

        except Exception as e:
            messagebox.showerror("Error", f"Gagal memutar audio stream: {e}")

    def pause_audio(self):
        if self.is_playing and not self.is_paused:
            self.is_paused = True
            self.btn_pause.configure(text="▶ Resume", fg_color="green")
            self.lbl_status.configure(text="Status: Audio dijeda (Paused)", text_color="orange")
        elif self.is_playing and self.is_paused:
            self.is_paused = False
            self.btn_pause.configure(text="⏸ Pause", fg_color="orange")
            self.lbl_status.configure(text="Status: Memutar audio kembali...", text_color="green")

    def stop_audio(self):
        try:
            if self.stream_a:
                self.stream_a.stop()
                self.stream_a.close()
            if self.stream_b:
                self.stream_b.stop()
                self.stream_b.close()
            
            self.is_playing = False
            self.is_paused = False
            self.pointer_a = 0
            self.pointer_b = 0
            self.current_time = 0

            self.progressbar.set(0.0)
            self.time_label.configure(text="00:00 / 00:00")

            self.btn_start.configure(state="normal")
            self.btn_pause.configure(state="disabled", text="⏸ Pause", fg_color="orange")
            self.btn_stop.configure(state="disabled")
            self.lbl_status.configure(text="Status: Pemutaran dihentikan", text_color="red")

        except Exception as e:
            print(f"Error saat stop: {e}")

if __name__ == "__main__":
    app = StemSyncApp()
    app.mainloop()