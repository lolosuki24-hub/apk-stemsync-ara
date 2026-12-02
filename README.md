# StemSync ARA
Aplikasi desktop berbasis Python untuk membantu latihan musik. Aplikasi ini memisahkan vokal dan instrumen dari sebuah lagu, mengatur volume tiap bagian, dan mengeluarkan suara ke dua perangkat output yang berbeda.

## Fitur
- Pemisahan vokal, drum, bass, dan instrumen lain menggunakan Demucs
- Pengaturan volume tiap stem
- Dua output audio: vokal ke satu perangkat (misalnya headset) dan instrumen ke perangkat lain (misalnya speaker)
- Pembuatan lirik otomatis menggunakan Whisper, dengan tampilan lirik karaoke
- Pemuatan lirik manual

## Teknologi
Python, CustomTkinter, sounddevice, soundfile, NumPy, Demucs, Whisper

## Cara menjalankan
1. Install Python 3.
2. Install library:
   pip install customtkinter sounddevice soundfile numpy openai-whisper demucs
3. Install FFmpeg (dibutuhkan untuk membaca audio).
4. Jalankan: python app.py

## Status
Masih dalam pengembangan. Saat ini baru diuji di Windows dengan headset dan speaker Bluetooth.

## Catatan
File lagu tidak disertakan di repository ini.

![Tampilan aplikasi]
<img width="1197" height="710" alt="tampilan apk" src="https://github.com/user-attachments/assets/4d12a7be-6e25-4490-986c-28f9480e10ba" />

