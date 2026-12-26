# Mulai cepat

## 1. Pemasangan

Anda butuh Python 3.10 atau lebih baru dan ponsel dengan USB debugging yang aktif (atau emulator: BlueStacks, LDPlayer, MuMu…).

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install astraqt-sdk          # offline: file .whl dari developer kit (folder sdk)
astra-bot info                   # versi, apakah adb ditemukan
astra-bot devices                # ponsel Anda harus berstatus device
```

SDK mencari `adb` sendiri: di sebelah Astra Qt, di Android SDK, di PATH. Kalau tidak ditemukan,
tunjuk lokasinya dengan `--adb path\to\adb.exe`.

## 2. Bot baru

```powershell
astra-bot new nick.coin-farm --game com.example.game
```

Anda mendapat folder `coin-farm`:

```
coin-farm/
  astra-bot.json   manifes: nama, pengaturan, mode, izin
  main.py          kode bot
  README.md        deskripsi untuk pengguna
  templates/       gambar tombol yang akan dicari di layar
```

`id` (`nick.coin-farm`) adalah nama unik bot: `author.name`, huruf Latin, angka, `. - _`.
Paket game (`com.example.game`) bisa Anda lihat di alamat halaman game itu di Google Play.

## 3. Template tombol

```powershell
astra-bot shot -o shots\game.png                                   # tangkapan layar
astra-bot crop shots\game.png 840 1630 400 120 -o coin-farm\templates\button.png
```

`X Y W H` adalah sudut kiri atas, lebar, dan tinggi tombol dalam piksel tangkapan layar.
Paint praktis untuk membacanya: arahkan mouse ke sudutnya dan koordinatnya muncul di bagian bawah jendela.
`crop` akan memberitahu ukuran dasar tangkapan layarnya: tulis ukuran itu ke `screen` di manifes, lalu template
akan menyesuaikan diri ke ponsel dengan resolusi lain.

## 4. Kodenya

```python
from astra_bot import Bot, run, vision

class CoinFarm(Bot):
    def loop(self):
        frame = self.device.frame()                       # frame baru
        button = vision.find(frame, "templates/button.png")
        if button:
            self.device.tap(button)                       # sentuh pusat dari yang ditemukan
            self.status("Menyentuh", done=self.counter("done", 1))
        self.sleep(self.settings["delay"])                # jeda; "Stop" langsung memutusnya

if __name__ == "__main__":
    run(CoinFarm)
```

## 5. Menjalankannya

```powershell
astra-bot run coin-farm                         # Ctrl+C untuk berhenti
astra-bot run coin-farm --set delay=0.5 -v      # satu pengaturan dan log terperinci (print() juga tampil)
```

## 6. Di dalam Astra Qt

"Bots" (Bot) → "My bots" (Bot saya) → "+ Add bot" (Tambah bot) → pilih folder `coin-farm`. Bot mendapat lencana "TEST", formulir pengaturan dari
manifes, log, dan status. Bot uji per paket langganan: Basic 1, Plus 2, Pro 3, Max 5.

## Selanjutnya

- Biarkan ponselnya dan jalankan bot pada sebuah rekaman: [perkakas](04-tools.md).
- Debug bersama model AI lewat MCP: [perkakas → MCP](04-tools.md#mcp).
- Terbitkan: [penerbitan](06-publishing.md).
