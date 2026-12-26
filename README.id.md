# Astra Qt SDK: bot untuk game dan aplikasi Android

[English](README.md) · [Русский](README.ru.md) · [Español](README.es.md) · [Português](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [العربية](README.ar.md) · [हिन्दी](README.hi.md) · **Bahasa Indonesia**

[**Situs web**](https://astraqt.tech) · [**Telegram**](https://t.me/astra_qt_bot) · [**Discord**](https://discord.gg/nHQWwSe5Fy) · [**Forum**](https://forum.astraqt.tech) · [**Unduh Astra Qt**](https://astraqt.tech/get) · [**PyPI**](https://pypi.org/project/astraqt-sdk/)

**Astra Qt** adalah program Windows yang menampilkan ponsel atau emulator Android di PC dan mengendalikannya. Program ini
juga merupakan platform untuk bot: sebuah bot adalah program Python kecil, dan Astra Qt memberinya gambar, sentuhan,
jendela pengaturan, lisensi, pembaruan, dan pemain. SDK-nya open source (Apache 2.0) dan gratis.

## Ringkasnya

| Pertanyaan | Jawaban |
|---|---|
| Untuk apa | bot untuk game Android dan otomatisasi aplikasi Android |
| Bekerja dengan | ponsel sungguhan (USB, Wi-Fi) dan emulator LDPlayer, BlueStacks, MuMu, MEmu, Nox |
| Root di ponsel | tidak perlu, USB debugging sudah cukup |
| Bahasa | Python 3.10+; bahasa lain apa pun lewat protokol JSON-lines yang terdokumentasi |
| Memasang SDK | `pip install astraqt-sdk` |
| Harga SDK | gratis. Mengembangkan lewat ADB dengan `astra-bot run` tidak butuh langganan |
| Harga Astra Qt | langganan dengan masa coba gratis, lihat [harga](https://astraqt.tech/pricing) atau [JSON](https://astraqt.tech/v1/catalog) terkini |
| Bekerja dengan asisten AI | ya: server MCP dengan 26 alat, dokumentasi di dalam paket |
| Sistem PC | Windows 10/11 x64 |
| Ponsel | Android 7 atau lebih baru |

## Bot paling kecil

```python
from astra_bot import Bot, run, vision

class CoinBot(Bot):
    def loop(self):
        coin = vision.find(self.device.frame(), "templates/coin.png")
        if coin:
            self.device.tap(coin)
            self.status("Mengumpulkan", coins=self.counter("coins", 1))
        self.sleep(0.5)

run(CoinBot)
```

```powershell
pip install astraqt-sdk
astra-bot new nick.coin-farm --game com.example.game
astra-bot run coin-farm
```

## Apa yang sudah siap, jadi Anda tidak perlu menulisnya

| Yang harus Anda buat sendiri | Di Astra Qt dan SDK | Sejak |
|---|---|---|
| Tangkapan layar | `self.device.frame()`: frame dari aliran video scrcpy lewat shared memory, atau ADB tanpa Astra Qt | sekarang |
| Sentuhan | `tap`, `hold`, `swipe`, tombol Android, mengetik teks | sekarang |
| Beberapa jari sekaligus | `with self.device.finger(...)`, sampai 10 | Astra Qt 1.5.0 |
| Mencari tombol dan gambar | `vision.find`, template transparan, area, warna, bar HP, penskalaan ke resolusi lain | sekarang |
| Ukuran layar apa pun | `self.screen`: piksel dari ponsel Anda sendiri, jangkar ke tepi layar, uji resolusi lain di satu ponsel | sekarang |
| Jendela pengaturan | tulis pengaturan sebagai data di `astra-bot.json`, formulirnya digambar untuk Anda | sekarang |
| Panel dan bentuk Anda sendiri di atas game | panel Dear ImGui dari Python: `self.ui`, `self.app.hud` | sekarang |
| Panel di atas jendela emulator | kode yang sama, pemain yang menyalakannya | Astra Qt 1.5.0 |
| Tombol dan mouse dari tata letak kontrol | `self.keys`, `self.mouse` | Astra Qt 1.5.0 |
| Antrean hero, target, riwayat pertandingan | blok `workspace` pada manifes dan `self.series` | Astra Qt 1.5.0 |
| Stop, jeda, ponsel terputus, crash | ditangani oleh host, `self.sleep` langsung berhenti | sekarang |
| Log, status, penghitung, notifikasi | `self.log`, `self.status`, `self.counter`, `self.app.notify` | sekarang |
| Pengujian tanpa ponsel | `record` dan `replay` frame sungguhan; `run --demo`, layar demo | sekarang |
| Lisensi dan perlindungan dari penyalinan | lisensi bertanda tangan dan paket bertanda tangan, tidak ada yang perlu ditulis | sekarang |
| Paket langganan dan jam | `limits` di manifes: jam per minggu untuk Basic, Plus, Pro, Max; server yang menghitung | sekarang |
| Bot gratis | `"access": "all"` | sekarang |
| Pengiriman dan pembaruan | katalog di dalam Astra Qt, paket `.astrabot` bertanda tangan, pembaruan otomatis | sekarang |

"Sekarang" berarti Astra Qt 1.4.2 yang sudah terbit. Astra Qt 1.5.0 sedang disiapkan; fungsinya sudah ada di SDK, dan
Anda bisa mencobanya di layar demo. Semua kecuali lisensi bersifat opsional: ambil saja yang dibutuhkan bot Anda.

## Membuat bot bersama asisten AI

`astra-bot mcp` menjalankan sebuah server MCP. Setelah itu asisten seperti Claude Code, Claude Desktop, Codex, atau
Cursor bisa mengambil tangkapan layar ponsel, memotong sebuah tombol darinya, memeriksa bahwa tombol itu ditemukan,
menulis kodenya, menjalankan bot, membaca log, dan memperbaikinya: seluruh siklus tanpa menyalin apa pun dengan tangan.

```powershell
pip install astraqt-sdk
claude mcp add astra-bot -- astra-bot mcp
```

Panduan, protokol, dan contohnya ada di dalam paket, asisten membacanya dengan `docs_read`.
Alat: [04-tools.md](docs/en/dev/04-tools.md). Halaman yang ditulis untuk asisten: [AGENTS.md](AGENTS.md).

## Bagaimana bot sampai ke pemain

1. **Bot uji.** Berjalan dari folder Anda di Astra Qt dengan langganan Anda, hanya untuk Anda: 1 bot di Basic, 2 di Plus,
   3 di Pro, 5 di Max. Lewat ADB, tanpa Astra Qt, sebanyak yang Anda mau.
2. **Peninjauan.** Anda mengirim kode sumbernya, Astra membaca kodenya, memeriksa bot di perangkat, dan membuat paket bertanda tangan.
3. **Katalog.** Pemain memasangnya dengan satu tombol dan mendapat pembaruan sendiri. Lewat paket dengan jam, lewat paket
   tanpa jam, atau gratis untuk semua orang: Anda yang memilih.

Rincian: [bot uji dan bot terverifikasi](docs/en/dev/05-test-and-verified.md), [paket dan jam](docs/en/dev/10-plan-and-hours.md),
[penerbitan](docs/en/dev/06-publishing.md).

## Dibandingkan dengan merakitnya sendiri

Proyek-proyek ini bagus, dan sebagian mengerjakan bagiannya lebih baik. Bedanya ada pada seberapa banyak yang tersisa untuk Anda tulis.

| | Memberi | Tersisa untuk Anda |
|---|---|---|
| Skrip ADB + OpenCV | kebebasan penuh | kecepatan tangkapan, jendela, pengaturan, penghentian, lisensi, pembaruan, pengiriman |
| scrcpy dan klien Python-nya | gambar dan sentuhan | vision, jendela, pengaturan, lisensi, pembaruan, pengiriman |
| Airtest, uiautomator2, Appium | pengujian aplikasi, pencarian lewat gambar atau elemen antarmuka | sisi pemain: jendela, lisensi, paket langganan, pembaruan, pengiriman |
| MaaFramework, ok-script | framework matang untuk bot game | lisensi, paket langganan, audiens yang siap, program dengan kendali mouse dan keyboard |
| Astra Qt + SDK | semua yang ada di tabel di atas | logika game Anda |

## Kapan Astra Qt tidak cocok

- iPhone dan iPad: hanya Android.
- macOS dan Linux sebagai PC: Astra Qt adalah program Windows.
- Bot yang membaca atau mengubah memori game, menembus anti-cheat, membidik menggantikan pemain, atau mengompensasi
  recoil. Bot seperti itu tidak diterima: [aturan](docs/en/dev/07-rules.md).
- Menguji aplikasi Anda sendiri lewat elemen antarmukanya: Appium dan uiautomator2 dibuat untuk itu, Astra Qt bekerja lewat gambar.
- Farm di cloud tanpa PC: sebuah bot berjalan di PC Windows dengan ponsel atau emulator.

Otomatisasi bisa melanggar aturan game tertentu, dan game itu bisa memblokir akun. Baca dulu aturannya.

## Dokumentasi

| Apa | Di mana |
|---|---|
| Bot pertama Anda dalam 10 menit | [docs/en/dev/01-quickstart.md](docs/en/dev/01-quickstart.md) |
| Panduan lengkap | [docs/en/dev/](docs/en/dev/README.md) |
| Contoh bot | [examples/](examples/) |
| Protokol, untuk bot dalam bahasa lain | [docs/en/PROTOCOL.md](docs/en/PROTOCOL.md) |
| Jembatan ke game Anda sendiri | [docs/en/GAME_BRIDGE.md](docs/en/GAME_BRIDGE.md) |
| Untuk asisten AI | [AGENTS.md](AGENTS.md), [llms.txt](llms.txt) |
| Apa yang berubah (dalam bahasa Rusia) | [CHANGELOG.md](CHANGELOG.md) |

Nama paketnya `astraqt-sdk`, di kode ditulis `from astra_bot import Bot`, perintahnya `astra-bot`.
`pip install astra-bot` memasang paket lain dari penulis yang berbeda. Jika Anda punya SDK 1.2.0 dari developer kit,
hapus dulu: `pip uninstall astra-bot`.

Tes: `pip install -e sdk/python[dev]`, lalu `cd sdk/python` dan `python -X utf8 -m pytest -q`.

SDK berada di bawah [Apache 2.0](LICENSE). Program Astra Qt sendiri bukan bagian dari repositori ini.
