# Bot untuk Astra Qt — panduan developer

English: [English version](../../en/dev/README.md)

Astra Qt adalah aplikasi untuk memainkan game ponsel di PC, dan sekaligus **perkakas untuk developer bot**.
Semua yang bisa dilakukan aplikasi ini (aliran layar yang cepat, sentuhan, profil tombol, perekaman, panel Anda sendiri)
terbuka untuk bot Anda lewat engine-nya. Anda hanya menulis logikanya: apa yang dicari di layar dan apa yang disentuh.

## Mulai dari mana

1. [Mulai cepat](01-quickstart.md) — bot pertama Anda dalam 10 menit.
2. [Manifes astra-bot.json](02-manifest.md) — nama, pengaturan, mode, izin.
3. [API bot](03-api.md) — `self.device`, `vision`, `self.app`, status, event, penghentian.
4. [Perkakas](04-tools.md) — tangkapan layar, template, rekaman, menjalankan tanpa ponsel, MCP untuk model AI.
5. [Bot uji dan bot terverifikasi](05-test-and-verified.md) — lisensi, batas paket langganan.
6. [Penerbitan](06-publishing.md) — cara masuk ke katalog dan menghasilkan uang.
7. [Aturan](07-rules.md) — apa yang boleh dan apa yang tidak.
8. [Error perkakas](08-errors.md) — kode error MCP: artinya apa dan apa yang harus dilakukan.
9. [Panel bot](09-ui.md) — jendela Anda sendiri dengan sakelar dan log di dalam Astra Qt, plus bentuk debug.
10. [Langganan pemain](10-plan-and-hours.md) — paket, jam, dan level: apa yang diberikan pada Basic, Plus, Pro, dan Max.
11. [Ruang kerja](11-workspace.md) — hero, antrean, target, riwayat, dua jari, layar demo, jaringan saraf di dalam `.venv`.
12. [Pindah ke SDK 1.3.0](12-migration-1.3.md) — dari SDK lama dan dari kontroler Anda sendiri.
13. [Satu bot untuk semua layar](13-any-screen.md) — `self.screen`: koordinat ponsel Anda di layar pemain mana pun.

Kalau Anda membuat game sendiri, ada [Astra Game Bridge](../../en/GAME_BRIDGE.md): bot mendapat keadaan dunia
langsung dari game. Protokol untuk bot yang ditulis dalam bahasa lain ada di [PROTOCOL.md](../../en/PROTOCOL.md) dan
[WORKSPACE.md](../../en/WORKSPACE.md).

## Cara kerjanya

```
 Bot Anda (Python + SDK)  ⇄  Astra Qt (atau astra-bot run)  ⇄  ponsel / emulator
        logika               frame, sentuhan, lisensi,          game
                             pengaturan, log, status
```

Sebuah bot adalah proses terpisah. Astra Qt menjalankannya, memberinya frame layar dan melakukan sentuhannya,
menampilkan formulir pengaturan, log dan status, lalu menghentikan bot saat tombolnya ditekan. Bot tidak pernah melihat
kata sandi Anda maupun token Astra Anda.

## Keadaan saat ini

| Bagian | Siap |
|---|---|
| SDK `astra_bot`, CLI `astra-bot`, menjalankan lewat ADB, rekaman, MCP | ya |
| Halaman "Bots" (Bot) di Astra Qt (bot uji dan bot terverifikasi) | ya, Astra Qt 1.3.0 ke atas; panel bot — 1.3.1 ke atas; ruang kerja — 1.5.0 |
| Katalog di dalam Astra Qt | ya, Astra Qt 1.4.2 ke atas |
| [Pengajuan di situs web](https://astraqt.tech/en/developers/submit) | ya |

Anda juga bisa mengembangkan dan memeriksa bot tanpa Astra Qt, dengan `astra-bot run`: perilakunya persis seperti
Astra Qt (protokol yang sama, lisensi uji yang sama, pemeriksaan sentuhan yang sama).
