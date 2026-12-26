# Manifes astra-bot.json

Sebuah file di akar folder bot. Dari file ini Astra Qt menampilkan kartu bot, menggambar formulir pengaturan,
meminta izin, dan menjalankan prosesnya. Periksa dengan `astra-bot check`.

```json
{
  "format": "astra-bot",
  "format_version": 1,
  "id": "nick.coin-farm",
  "name": "Coin Farm",
  "version": "1.2.0",
  "author": { "name": "nick", "contact": "@nick" },
  "description": "Mengumpulkan koin dalam mode lari.",
  "game": { "title": "Example Game", "packages": ["com.example.game"], "require_foreground": true },
  "entry": { "python": "main.py" },
  "sdk": ">=1.0",
  "permissions": ["app.macros"],
  "screen": { "base_width": 2340, "base_height": 1080, "orientation": "landscape" },
  "modes": [
    { "id": "run", "title": "Lari", "sub": "Berlari dan mengumpulkan koin" },
    { "id": "daily", "title": "Harian", "sub": "Mengambil hadiah lalu keluar" }
  ],
  "settings": [
    { "key": "rounds", "type": "int", "label": "Lari", "default": 10, "min": 1, "max": 500 },
    { "key": "delay", "type": "float", "label": "Jeda, dtk", "default": 0.8, "min": 0.1, "max": 10 },
    { "key": "boost", "type": "bool", "label": "Ambil boost", "default": false },
    { "key": "route", "type": "choice", "label": "Rute", "default": "left",
      "options": [{ "value": "left", "label": "Kiri" }, { "value": "right", "label": "Kanan" }] },
    { "key": "note", "type": "text", "label": "Catatan", "default": "", "max_length": 40 }
  ],
  "status_fields": [ { "key": "coins", "label": "Koin" }, { "key": "runs", "label": "Lari" } ],
  "changelog": [
    { "version": "1.2.0", "date": "2026-12-26", "ru": ["Бот сам забирает награды"],
      "en": ["The bot collects rewards by itself"] }
  ]
}
```

## Field

| Field | Wajib | Deskripsi |
|---|---|---|
| `format`, `format_version` | ya | `"astra-bot"` dan `1` |
| `id` | ya | 3–64 karakter dari `a-z 0-9 . - _`, sebaiknya `author.name`. Nilainya tidak boleh pernah berubah: katalog, pembaruan, dan lisensi semuanya mengacu padanya |
| `name` | ya | sampai 60 karakter |
| `version` | ya | `1.0.0`; setiap build baru untuk katalog butuh versi baru |
| `author` | ya | `{"name", "contact"}` atau sebuah string |
| `description` | tidak | sampai 500 karakter |
| `game.packages` | tidak | paket Android tempat bot bekerja |
| `game.require_foreground` | tidak | `true` secara bawaan kalau `packages` diisi: Astra Qt tidak akan membiarkan bot menyentuh layar selama aplikasi lain sedang tampil |
| `entry` | ya | `{"python": "main.py"}`; untuk katalog, exe-nya kami sendiri yang membangun |
| `sdk` | tidak | versi SDK yang dipakai saat bot diperiksa |
| `permissions` | tidak | lihat di bawah |
| `screen` | tidak | ukuran tangkapan layar asal template dipotong, orientasinya, dan `max_fps` — berapa frame per detik yang dibutuhkan bot (1–30, bawaan 4). Opsional `scale` dan `aspect`: [satu bot untuk semua layar](13-any-screen.md) |
| `icon`, `cover` | tidak | gambar bot: file PNG, JPEG, atau WebP di dalam folder bot |
| `min_host` | tidak | Astra Qt tertua tempat bot bekerja, misalnya `"1.5.0"`. Astra Qt sejak 1.5.0 memeriksanya; 1.4.2 dan yang lebih lama tidak mengenal field ini dan tetap menjalankan bot |
| `access` | tidak | siapa yang mendapat bot di katalog: `"paid"` — menurut paket langganan (sama seperti tanpa field ini), `"all"` — gratis untuk semua orang, tanpa jam: [paket dan jam](10-plan-and-hours.md#berbayar-atau-gratis-untuk-semua-orang) |
| `layout` | tidak | tata letak tombol untuk `self.keys` dan `self.mouse`, butuh izin `app.profile`: [tombol dan mouse](03-api.md) |
| `workspace` | tidak | hero, antrean, profil, aksi, layar demo: [ruang kerja](11-workspace.md) |
| `i18n` | tidak | terjemahan label: `{"en": {"Герои": "Heroes"}}` |
| `modes` | tidak | mode jalan; yang pertama menjadi bawaan; di kode namanya `self.mode` |
| `settings` | tidak | sampai 120 pengaturan (Astra Qt sebelum 1.5.0 — 40), formulirnya di Astra Qt; di kode namanya `self.settings["key"]` |
| `status_fields` | tidak | label untuk field dari `self.status(...)` di kartu bot |
| `changelog` | tidak | apa yang berubah di setiap versi, yang terbaru di atas: `{"version", "date", "ru": [...], "en": [...]}`. Opsional: [riwayat versi](06-publishing.md#2-apa-yang-berubah-riwayat-versi) |

## Pengaturan

| `type` | Field | Di kode |
|---|---|---|
| `bool` | `default` | `True` / `False` |
| `int` | `default`, `min`, `max`, `step` | `int`, selalu di dalam `min..max` |
| `float` | `default`, `min`, `max`, `step` | `float` |
| `choice` | `options` (`[{value, label}]` atau daftar nilai), `default` | nilai `value`-nya |
| `text` | `default`, `max_length` (sampai 2000) | `str` |

Semuanya menerima `key` (huruf Latin, angka, `_`), `label` (sampai 60 karakter), dan `help` (petunjuk, sampai
300 karakter). Semuanya juga menerima `group` (grup di formulir), `unit` (satuan), `depends_on` (kapan pengaturan
ini tersedia), `scopes` (`hero`, `device`), `restart` (perlu dijalankan ulang), `secret` pada `text`, dan `image` pada opsi
`choice`. Rinciannya: [WORKSPACE.md](../../en/WORKSPACE.md#settings-the-new-fields).
Skema lengkap file ini untuk editor Anda: `docs/astra-bot.schema.json` (`"$schema"` di bagian atas manifes).

Nilainya sampai dalam keadaan sudah diperiksa: SDK mengubah tipenya dan menjaga angka tetap di dalam rentang.
Pengguna boleh mengubah pengaturan saat bot berjalan: `self.settings` diperbarui dan `on_settings(changed)` dipanggil.

## Izin

| Izin | Apa yang diberikan | Apa yang dilihat pengguna |
|---|---|---|
| `app.profile` | tombol dan mouse lewat tata letak tombol (`self.keys`, `self.mouse`, `self.app.press_key`) | daftarnya sebelum menjalankan pertama kali |
| `app.macros` | menjalankan makro milik pengguna | — " — |
| `app.record` | perekaman video dan memutar ulang beberapa detik terakhir | — " — |
| `app.ai` | pertanyaan tentang frame ke AI milik pengguna sendiri (belum tersedia) | bahwa pertanyaannya dibayar dari akun mereka di penyedia AI |
| `app.ui` | panel sendiri dan bentuk debug di jendela Astra Qt ([panel](09-ui.md)) | — " — |
| `files` | mengirim file dari folder bot ke ponsel | — " — |
| `bridge` | menyambung ke bridge di dalam game Anda | — " — |
| `adb` | path ke adb dan serial perangkat: bot mengendalikan ponselnya sendiri | **sebuah peringatan** |
| `network` | akses ke internet (jelaskan ke mana dan untuk apa saat peninjauan) | — " — |

Tanpa izinnya, metode itu mengembalikan error `not_permitted`. Ambil hanya yang Anda butuhkan: setiap izin
tambahan memperlambat peninjauan katalog.
