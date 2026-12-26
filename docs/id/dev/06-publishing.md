# Penerbitan di katalog

## 1. Persiapan

```powershell
astra-bot check --strict        # tidak boleh ada error; jelaskan peringatannya di pengajuan
astra-bot pack                  # dist\<id>-<version>.astrabot
```

Apa saja yang harus ada di foldernya:

- seluruh kode sumbernya (kami tidak menerima exe atau dll tanpa kode sumber — exe-nya kami sendiri yang membangun);
- `README.md`: apa yang dilakukan bot, di game apa, dari layar mana bot harus dijalankan, apa arti pengaturannya;
- template dan setiap file yang dibaca bot;
- `requirements.txt`, kalau Anda butuh pustaka selain numpy, opencv, dan cryptography.

## 2. Apa yang berubah: riwayat versi

Field `changelog` pada `astra-bot.json`: satu entri per versi, yang terbaru di atas. Field ini
opsional: tanpanya bot tetap berjalan, tetap diperiksa, dan tetap dipaketkan sama saja.

```json
"changelog": [
  { "version": "1.2.0", "date": "2026-12-26",
    "ru": ["Бот сам забирает награды", "Меньше промахов на 2400×1080"],
    "en": ["The bot collects rewards by itself", "Fewer misses at 2400×1080"] },
  { "version": "1.1.0", "date": "2026-12-10",
    "ru": ["Новый режим «Ежедневки»"],
    "en": ["New mode: dailies"] }
]
```

Sebuah entri memuat `version` seperti di manifes, `date` dalam bentuk `2026-12-26` (boleh dihilangkan), dan baris per
bahasa: `ru`, `en`, `de`, `es`, `pt_BR`. Bahasa Rusia atau Inggris saja sudah cukup: pemain dengan bahasa lain melihat yang itu.
Sampai 20 baris, masing-masing sampai 300 karakter.

Pemain membaca baris-baris ini sebelum memperbarui botnya, dan di kartu bot, di bawah "What's new" (Apa yang baru).
Kalau Anda memelihara `changelog`, `astra-bot check` mengingatkan Anda soal entri untuk versi saat ini dan
`astra-bot pack` memasukkannya ke kartu di katalog. Simpan entri lama di dalam daftarnya: pemain yang
sudah lama tidak memperbarui akan melihat perubahan dari setiap versi setelah versinya sendiri.

Cara menulisnya:

- apa yang berubah bagi pemain, bukan nama file, fungsi, dan pustaka;
- satu baris per perubahan, sebuah frasa pendek;
- sebutkan perbaikannya sehingga jelas apa yang tadinya mengganggu dan kini tidak lagi.

## 3. Pengajuan di situs web

Isi [formulir pengajuan](https://astraqt.tech/en/developers/submit) di situs web Astra Qt (Anda butuh sebuah akun). Kode sumbernya bisa Anda kirim:

- sebagai tautan ke repositori GitHub publik, beserta branch atau tag-nya;
- sebagai tautan ke arsip di cloud: Google Drive, Yandex Disk, dan lainnya (akses "lewat tautan"), juga untuk proyek privat.

Di pengajuannya: deskripsi untuk katalog, 2–5 tangkapan layar, ketentuannya (gratis atau berbayar), kontak untuk menghubungi Anda.

## 4. Peninjauan

Kami mengunduh kode sumbernya ke lingkungan terisolasi, menjalankan `astra-bot check --strict`, membaca kodenya, memeriksa
cara kerjanya di perangkat, dan membangun exe-nya. Jawabannya datang ke halaman
dukungan di situs web, dan juga ke Telegram jika terhubung dengan akun Anda: apa yang perlu diubah, bahwa bot disetujui,
atau alasan penolakannya.

## 5. Pembaruan

Versi baru berarti pengajuan baru dengan `id` yang sama, `version` yang lebih besar, dan, kalau Anda mau, entri baru di `changelog`.
Setelah lolos peninjauan, pemain mendapat pembaruannya sendiri: pembaruan otomatis menyala secara bawaan.
Dia juga bisa memulainya secara manual, dengan tombol "Update" (Perbarui) di katalog atau di pertanyaan sebelum bot dijalankan,
tempat dia melihat apa yang berubah di setiap versi antara versinya sendiri dan versi yang baru.

## Apa yang mempercepat peninjauan

- hanya izin yang benar-benar Anda butuhkan;
- kode yang jelas, tanpa obfuskasi dan tanpa mengunduh kode dari internet;
- README dengan langkah-langkah menjalankan botnya;
- sebuah rekaman (`astra-bot record`) dari layar tempat bot bekerja: bot akan kami jalankan pada rekaman itu.
