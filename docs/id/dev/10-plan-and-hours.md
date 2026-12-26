# Langganan pemain: paket dan jam

Bot tahu langganan Astra Qt mana yang dimiliki pemain dan memutuskan apa yang diberikan pada langganan itu. Jam pertandingan dihitung
oleh **server Astra**, Anda tidak perlu menulis penghitungnya.

## Berbayar, atau gratis untuk semua orang

Hanya lisensinya yang wajib: bot terverifikasi berjalan dengan izin dari server Astra, dan SDK yang mengurus hal itu
sendiri. Selebihnya terserah Anda:

| Bagaimana | Apa yang ditulis di `astra-bot.json` | Siapa yang bisa menjalankannya |
|---|---|---|
| menurut paket langganan, dengan jam | `limits`, lihat di bawah | paket langganan di `limits.plans` selama jamnya masih tersisa |
| menurut paket langganan, tanpa jam | tidak ada | paket berbayar apa pun |
| gratis untuk semua orang | `"access": "all"` | semua orang yang Astra Qt-nya aktif, termasuk masa coba |

`access` adalah apa yang Anda minta di katalog: saat botnya diterbitkan, kami menyalinnya ke server, sama seperti `limits`.

## Nilai berbeda untuk paket berbeda

```python
steps = self.plan.choose({"basic": 10, "plus": 25, "pro": 50, "max": 1000})
```

Paketnya adalah `basic`, `plus`, `pro`, `max`. Kalau salah satunya tidak ada, yang dipakai adalah paket terdekat di bawahnya. Kalau
paketnya tidak diketahui atau memang belum ada (Astra Qt yang lebih lama, sesi uji), yang dipakai adalah nilai **terendah** dari yang
terdaftar: bot tidak pernah menjanjikan lebih dari yang boleh diberikannya.

## Jam dan level

Batasnya ditulis di `astra-bot.json`. Saat botnya diterbitkan, kami menyalinnya ke server; setelah itu batasnya bisa diubah
tanpa memperbarui botnya.

```json
"limits": {
  "levels": [{"id": "high", "title": "High"}, {"id": "xhigh", "title": "X-High"}, {"id": "max", "title": "Max"}],
  "plans": {
    "basic": {"hours": 48, "level": "high", "extra_level": "xhigh", "extra_hours": 10},
    "plus":  {"hours": 84, "level": "xhigh", "extra_level": "max", "extra_hours": 10},
    "max":   {"hours": null, "level": "max"}
  }
}
```

| Field | Artinya |
|---|---|
| `levels` | level dari yang lemah ke yang kuat. Hilangkan kalau Anda tidak punya level, maka `level` juga tidak dibutuhkan |
| `hours` | jam per minggu pada `level` itu dan di bawahnya, `null` berarti tak terbatas |
| `extra_level`, `extra_hours` | jam pada level di atasnya. Penghitungnya tersendiri, **di atas** `hours` |
| `unit` | `match` (jam hanya dihitung selama pertandingan) atau `time` (sepanjang waktu bot bekerja). `match` kalau dihilangkan |

Paket langganan yang tidak ada di `plans` tidak mendapat botnya. Minggunya dihitung sejak langganan dimulai, tidak ada sisa yang
dibawa ke minggu berikutnya.

## Sebuah pertandingan

```python
from astra_bot import NoHours

def loop(self):
    table = self.find_table()               # menunggu tidak dihitung
    with self.play(self.settings["level"]) as game:
        self.play_match(table, game.level)  # level yang diberikan paket langganan
```

- `self.play(level)` meminta izin ke server dan menunggu jawabannya. Jam dihitung sampai akhir blok `with`.
- `game.level` bisa lebih rendah daripada yang diminta pemain: mainkan pada level itu.
- Kalau jamnya habis di tengah pertandingan, selesaikan pertandingan itu. Server tidak akan mengizinkan yang berikutnya.
- Minta izinnya **sebelum** Anda duduk di meja: kalau tidak, bot sudah mengambil tempat duduk tetapi tidak bisa bermain.

Kalau tidak akan ada pertandingan baru lagi, `self.play()` memunculkan `NoHours`. Anda boleh mengabaikannya: bot berhenti sendiri dan
menunjukkan alasannya kepada pemain. Kalau ada sesuatu yang harus diselesaikan dulu:

```python
try:
    game = self.play("max")
except NoHours as stop:
    self.log.info(stop.message)   # sebuah teks untuk pemain
    self.leave_lobby()
    raise
```

`stop.code`: `no_hours` berarti jamnya sudah habis, `refused` berarti server menutup aksesnya (misalnya langganannya
sudah berakhir), `offline` berarti server tidak menjawab dalam satu menit.

## Apa yang tersisa

`self.plan.left` dan `self.plan.extra_left` adalah detik dari jam biasa dan dari level di atasnya, `None` berarti tak terbatas.
`self.plan.week_ends` adalah kapan jam baru datang, `self.plan.until` adalah akhir langganannya.

## Mencobanya di PC Anda sendiri

Untuk ini Anda tidak butuh langganan, SDK yang berperan sebagai servernya:

```
astra-bot run --plan basic              seperti pemain dengan Basic
astra-bot run --plan basic --left 5     tersisa 5 menit: lihat bagaimana bot berhenti
```

Build terverifikasi tidak bisa dijalankan dengan cara ini: build itu hanya mendengarkan server Astra.
