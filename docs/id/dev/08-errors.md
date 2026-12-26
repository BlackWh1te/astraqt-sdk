# Error perkakas (MCP)

Setiap panggilan perkakas `astra-bot mcp` yang gagal menjawab dengan cara yang sama: `isError: true`, dan JSON yang sama persis di
`structuredContent` maupun di teksnya.

```json
{
  "code": "edit_not_unique",
  "message": "Potongan itu muncul 3 kali di main.py.",
  "hint": "Ambil potongan yang lebih besar supaya hanya ada satu, atau kirim replace_all: true.",
  "next": "bot_read"
}
```

- `code` — untuk programnya dan untuk model AI, selalu dalam huruf Latin;
- `message` — apa yang terjadi, dalam bahasa sederhana;
- `hint` — apa yang harus dilakukan;
- `next` — perkakas mana yang dipanggil berikutnya (kosong kalau manusia yang memutuskan langkah selanjutnya).

Kadang ada field tambahan di sebelahnya, misalnya `problems` — daftar masalah pada manifes.

Kodenya berasal dari protokol bot (`docs/en/PROTOCOL.md`) plus kode dari perkakasnya sendiri. Tabelnya
di dalam kode ada di `sdk/python/astra_bot/mcp_errors.py` (`CODES`).

## Kode protokol

| `code` | Artinya | Apa yang harus dilakukan | `next` |
|---|---|---|---|
| `bad_params` | parameter panggilannya salah | periksa nama dan nilainya: koordinat berupa pecahan 0..1, region berupa `[x, y, w, h]`, waktu dalam ms | `docs_read` |
| `unknown_method` | perkakas seperti itu tidak ada | ambil namanya dari daftar perkakas | — |
| `unsupported` | masukan ini tidak bisa melakukannya | lakukan hal yang sama dengan perkakas lain, atau secara manual di Astra Qt | `astra_status` |
| `not_permitted` | tidak ada izin untuk aksi itu | tambahkan izinnya ke `astra-bot.json`, manusia akan mengonfirmasinya di Astra Qt | `bot_read` |
| `paused` | ponselnya sedang di tangan manusia | tunggu lalu coba lagi | `astra_status` |
| `not_foreground` | game milik bot tidak sedang di layar | buka gamenya di ponsel | `phone_screenshot` |
| `rate_limited` | terlalu banyak aksi berturut-turut | ambil jeda, panggil lebih jarang | — |
| `device_lost` | ponselnya terputus | periksa kabelnya dan USB debugging | `astra_status` |
| `timeout` | perangkatnya (atau Astra Qt) tidak menjawab tepat waktu | ulangi panggilannya | `astra_status` |
| `internal` | sebuah error di dalam Astra | ulangi; kalau terus terjadi, tunjukkan teksnya ke pemiliknya | — |

## Kode perkakas

| `code` | Artinya | Apa yang harus dilakukan | `next` |
|---|---|---|---|
| `needs_plan` | butuh paket langganan Astra yang lain: MCP Astra Qt butuh langganan Basic, sentuhan di ponsel yang dilakukan AI butuh Pro | paket langganannya diubah oleh manusia, bukan oleh AI; tanpa Pro, biarkan bot yang mengendalikan ponselnya (`bot_start`) | `astra_status` |
| `needs_consent` | manusia harus mengizinkannya di jendela Astra Qt | minta manusianya menekan "Allow" (Izinkan) lalu coba lagi | `astra_status` |
| `phone_busy` | ponselnya sudah dikendalikan Astra Qt atau oleh sebuah bot | bekerjalah lewat Astra Qt; sebuah bot bisa dihentikan dengan `bot_stop` | `astra_status` |
| `no_python` | tidak ditemukan Python yang cocok untuk botnya | butuh Python 3.10+; Astra Qt punya satu yang tertanam | `astra_status` |
| `sdk_missing` | Python ini tidak punya pustaka `astra_bot` | `pip install astraqt-sdk`, atau jalankan dari Astra Qt | `astra_status` |
| `bot_not_found` | tidak ada bot dengan `id` itu | ambil `id`-nya dari daftar bot | `bot_list` |
| `bad_manifest` | `astra-bot.json` punya error | perbaiki masalah yang terdaftar di field `problems` | `bot_read` |
| `limit_reached` | paket langganannya tidak punya tempat tersisa untuk bot uji | hentikan atau hapus bot lain di Astra Qt | `bot_list` |
| `not_running` | botnya tidak berjalan | jalankan dengan `bot_start` | `bot_start` |
| `no_device` | ponselnya tidak tersambung | sambungkan ponsel dengan USB debugging, atau jalankan Astra Qt | `astra_status` |
| `no_screenshot` | belum ada tangkapan layar | ambil tangkapan layar | `phone_screenshot` |
| `file_not_allowed` | file ini tidak boleh disentuh | hanya file di dalam folder bot: `.py .json .md .txt .toml .yaml .yml .ini .cfg`, sampai 256 KB | `bot_files` |
| `edit_not_found` | tidak ada potongan teks seperti itu di filenya | baca filenya dan salin potongannya kata demi kata, beserta indentasinya | `bot_read` |
| `edit_not_unique` | potongannya muncul beberapa kali | ambil potongan yang lebih besar, atau `replace_all: true` | `bot_read` |

## Kasus yang sering terjadi

| Apa yang Anda lihat | Kenapa | Apa yang harus dilakukan |
|---|---|---|
| `bot_logs` menampilkan `ModuleNotFoundError: cv2` | botnya punya Python sendiri tanpa OpenCV | `pip install astraqt-sdk` ke dalam `.venv`-nya, atau jalankan dari Astra Qt (Python yang tertanam) |
| `phone_tap` menjawab `bad_params` soal pecahan | koordinatnya berisi piksel, bukan pecahan | pecahan 0..1 atau `"units": "px"` |
| `phone_text` menjawab `phone_busy` saat Astra Qt berjalan | teks tidak bisa dikirim lewat ADB ke ponsel yang sedang terbuka di Astra Qt (itu merusak sentuhannya) | ketik teksnya di Astra Qt secara manual |
| `cv_find` tidak menemukan apa pun dan skornya 0.7 | templatenya dipotong dari frame berukuran lain | periksa `screen.base_width/base_height`, atau potong lagi templatenya dengan `cv_crop` |
| `bot_start` menjawab `needs_consent` | menjalankan bot uji pertama kali dikonfirmasi oleh manusia | tekan "Allow" di Astra Qt |
