# Perkakas developer

Semuanya berupa perintah `astra-bot`. Pilih perangkatnya dengan `--device <serial>` kalau yang tersambung lebih dari satu.

| Perintah | Untuk apa |
|---|---|
| `astra-bot devices` | daftar ponsel dan emulator |
| `astra-bot shot [-o file.png]` | tangkapan layar untuk template |
| `astra-bot crop <tangkapan layar> X Y W H -o templates/name.png` | potong sebuah template; memperingatkan Anda kalau template itu mirip beberapa tempat |
| `astra-bot record --seconds 30 --fps 2` | rekam frame ke `recordings/<time>` |
| `astra-bot replay recordings/<folder> <bot>` | jalankan bot pada sebuah rekaman, tanpa ponsel |
| `astra-bot run <bot> [--mode m] [--set k=v] [-v]` | jalankan di perangkat |
| `astra-bot run <bot> --screen 1080x2400` | jalankan (atau `shot`) dengan layar berukuran lain di ponsel Anda sendiri; `astra-bot screen reset` mengembalikan layarnya setelah sambungan terputus |
| `astra-bot screens <tangkapan layar> <bot>` | template mana saja yang ditemukan pada tangkapan layar dari ponsel yang berbeda-beda ([layar](13-any-screen.md)) |
| `astra-bot run <bot> --no-ticket` | periksa bahwa bot berhenti sendiri tanpa lisensi |
| `astra-bot bench` | kecepatan tangkapan layar |
| `astra-bot check [--strict]` | manifesnya; dengan `--strict` juga pemeriksaan kode seperti untuk katalog |
| `astra-bot pack` | bangun `.astrabot` untuk sebuah pengajuan |
| `astra-bot mcp [--bot folder]` | server MCP untuk model AI |
| `astra-bot info` | versi, adb, kunci uji |

## Rekaman dan menjalankan tanpa ponsel

Sebuah rekaman adalah folder berisi frame PNG dan `frames.jsonl`. `replay` menyerahkan frame satu per satu ke bot dan
menulis sentuhannya ke `actions-<time>.jsonl` di sebelah frame-nya (aksi apa, pada frame yang mana). Dengan begitu mudah untuk:

- men-debug vision pada satu set layar yang sama;
- memeriksa bahwa sebuah suntingan tidak merusak bot (bandingkan `actions-*.jsonl` sebelum dan sesudahnya);
- bekerja tanpa ponsel di tangan.

`--loop` memutar rekamannya berulang-ulang. Saat frame-nya habis, bot berhenti secara normal (`replay_end`).

## MCP

MCP memungkinkan sebuah model AI (Claude Desktop, Claude Code, Codex, Cursor, dan lainnya) mengerjakan ponsel dan bot
bersama Anda: melihat layar, memotong template, menulis dan memperbaiki kode bot, menjalankannya, dan membaca lognya.

```powershell
claude mcp add astra-bot -- astra-bot mcp --bot D:\bots\coin-farm
```

Claude Desktop dan klien stdio lainnya: perintah `astra-bot mcp` tanpa argumen. Kalau **Astra Qt sedang
berjalan**, servernya menemukan program itu sendiri (file `%LOCALAPPDATA%\AstraQt\mcp.json`) dan bekerja lewat program itu:
frame yang cepat, ponsel dari sesi itu, lisensinya, dan jendela konfirmasinya. Kalau tidak — lewat ADB,
seperti sebelumnya. Selama sambungan ke Astra Qt masih hidup, SDK tidak mengirim `adb input` ke ponselnya (masukan ganda
merusak sentuhannya).

### Perkakas

| Grup | Perkakas | Apa fungsinya |
|---|---|---|
| Umum | `astra_status` | Python, pustaka, adb, ponsel, Astra Qt, folder bot, bot yang sedang berjalan, sebuah petunjuk |
| | `docs_read(topic)` | sebuah dokumen panduan: quickstart, manifest, api, tools, rules, errors, protocol, … |
| Ponsel | `phone_screenshot` | tangkapan layar (JPEG 1024 px + ukuran frame penuh di dalam teksnya) |
| | `phone_tap`, `phone_swipe`, `phone_key`, `phone_text` | sentuhan, sapuan, tombol sistem, mengetik teks |
| Vision | `cv_crop` | potong sebuah template, periksa bahwa template itu unik, catat ukuran frame dasarnya |
| | `cv_find` | cari sebuah template: kecocokannya, skor terbaiknya, sebuah gambar dengan kotak |
| | `cv_color` | warna sebuah titik (B, G, R dan hex) |
| Proyek | `bot_create`, `bot_add`, `bot_list` | buat bot di folder bot, tambahkan sebuah folder, daftar botnya |
| | `bot_files`, `bot_read`, `bot_write`, `bot_edit`, `bot_undo` | file-file bot (riwayat suntingannya ada di `.astra-history/`) |
| | `bot_check` | manifes dan kodenya |
| Menjalankan | `bot_start`, `bot_stop`, `bot_reload` | jalankan, hentikan, mulai ulang setelah suntingan |
| | `bot_status`, `bot_logs`, `bot_frame` | keadaannya (dengan ekor stderr setelah crash), log menurut kursor `since`, frame milik bot |
| | `bot_settings` | tanpa `values` — nilai dan skemanya, dengan `values` — mengubahnya (sisanya dipertahankan) |

Nama lama `screenshot`, `tap`, `swipe`, `key`, `crop_template`, `find_template`, `devices` masih bekerja sebagai
alias dari nama yang baru.

### Aturan pemanggilan

- **Koordinat adalah pecahan 0..1** dari lebar dan tinggi layar (tengahnya `0.5, 0.5`); bilangan bulat
  `0` dan `1` juga pecahan. Piksel hanya dengan `"units": "px"`. Region berupa `[x, y, w, h]` dalam pecahan.
- **Bot disebut lewat `id`-nya** dari manifes; foldernya hanya dibutuhkan di `bot_create` dan `bot_add`.
- **Error** tiba sebagai `{code, message, hint, next}` — lihat [08-errors.md](08-errors.md).
- File bot hanya bisa disunting di dalam foldernya sendiri dan hanya dengan ekstensi
  `.py .json .md .txt .toml .yaml .yml .ini .cfg`, sampai 256 KB; sebelum setiap penulisan, versi sebelumnya masuk
  ke `.astra-history/` (`bot_undo` mengembalikannya).

Urutan kerja yang disarankan server itu sendiri kepada modelnya (`instructions`, prompt `new_bot` dan `fix_bot`):

```
astra_status → bot_create → phone_screenshot → cv_crop → cv_find → bot_write/bot_edit
             → bot_start  → bot_logs(since)  → bot_edit → bot_reload
```

Dokumentasi dan contohnya ada di dalam servernya: resource `astra://docs/<topic>` dan
`astra://examples/<name>/<file>` (dan teks yang sama lewat `docs_read`).
Panduan bahasa Inggrisnya juga ada di sana: `docs_read(topic, lang="en")` atau resource `astra://docs/en/<topic>`
(prompt `new_bot` dan `fix_bot` menerima `lang` yang sama).

Contoh tugas untuk modelnya: "Buat bot yang mengambil hadiah harian: ambil tangkapan layar, potong tombolnya,
selesaikan main.py, jalankan, dan periksa lognya."

Di Astra Qt perkakas yang sama akan tersedia di server MCP miliknya sendiri ("Settings" (Pengaturan) → MCP); himpunannya masih berbeda.

## Log terperinci

`astra-bot run -v` menampilkan `print()` dan semua yang ditulis bot ke stderr. Variabel `ASTRA_BOT_DEBUG=1`
menyalakan level `debug` pada `self.log`.
