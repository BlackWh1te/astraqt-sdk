# Satu bot untuk semua layar

Anda punya satu ponsel dan pemainnya punya banyak: 19.5:9, 20:9, 16:9, tablet, emulator. `self.screen` mengubah
koordinat dan template Anda ke layar pemainnya. Ini opsional: `self.device` dan `vision` tetap bekerja seperti sebelumnya.

Anda butuh SDK 1.3.0. Ini juga bekerja di Astra Qt 1.4.2 yang sudah terbit, tetapi versi itu membawa SDK 1.2.0 di dalamnya: pasang yang
baru ke folder bot, `py -m venv .venv` lalu `.venv\Scripts\pip install astraqt-sdk`.

## Kenapa sebuah bot rusak

Sebuah game tidak merenggangkan gambarnya. Sebuah tombol mempertahankan ukurannya dan berpegang pada tepinya sendiri: "Play" ke sudut
kanan bawah, mejanya ke tengah. Di layar yang lebih panjang, jarak di antara keduanya berbeda, dan koordinat dari ponsel
Anda meleset.

## Cara memakainya

1. Catat ukuran tangkapan layar **Anda** (`astra-bot shot` menampilkannya):

```json
"screen": { "base_width": 1440, "base_height": 3120, "orientation": "portrait" }
```

2. Potong templatenya. `crop` mencatat di sebelahnya, di `templates/places.json`, asal setiap template:

```powershell
astra-bot crop shots\game.png 1040 2800 340 220 -o templates\play.png
```

3. Di kode, pakai `self.screen` alih-alih `vision` dan `self.device`:

```python
def loop(self):
    if self.screen.tap_template("templates/play.png"):       # SDK tahu skala dan tempatnya
        self.status("Bermain")
    self.screen.tap(1290, 2950, anchor="bottom right")       # piksel dari tangkapan layar Anda
    self.screen.swipe((200, 2900), (720, 1560))              # sebuah kartu dari tangan ke meja
    self.sleep(0.5)
```

| Panggilan | Apa fungsinya |
|---|---|
| `find(template, threshold=0.85, region=None)` | cari sebuah template: pertama di tempat template itu dipotong, lalu di seluruh layar; `Match` atau `None` |
| `wait_for(template, timeout=10)`, `tap_template(template, timeout=0)` | tunggu sampai muncul; cari dan sentuh |
| `tap(x, y)`, `hold(x, y, ms=600)`, `swipe(from, to, ms=300)` | angkanya adalah piksel dari tangkapan layar Anda, `Match` dan `Point` adalah tempat yang sudah ditemukan |
| `frame()` | frame dalam piksel tangkapan layar Anda: 1080×2400 dengan basis 1440×3120 tampak seperti 1440×3200 |
| `region(x, y, w, h)`, `point(x, y)` | di mana area atau titik ini berada di layar pemainnya, untuk `frame().crop(...)` |
| `to_device(x, y)` | pecahan untuk `self.device`, misalnya `with self.device.finger(0, self.screen.to_device(300, 2700)):` |
| `size` | ukuran layar pemainnya dalam piksel Anda |

Apa yang ditemukan `self.screen` disentuh dengan `self.screen.tap`, dan apa yang ditemukan `vision` pada frame biasa dengan `self.device.tap`.

## Jangkar

`anchor` menyatakan tepi mana yang dipegang tombolnya: `left`, `right`, `top`, `bottom`, `center`, dan `stretch` (tempat dalam
persen), misalnya `"bottom right"`. Tanpa itu, SDK mengambil tepi terdekat dan menghitung sepertiga tengah layar
dari pusatnya. Itu sebuah tebakan, biasanya tebakan yang tepat. Kalau sebuah tombol bergeser di layar lain, tulis `anchor`
sendiri: di dalam panggilannya, atau saat memotong, `astra-bot crop ... --anchor "bottom right"`.

## Skala gamenya: screen.scale

| Nilai | Kapan |
|---|---|
| `"short"` (sama seperti tanpa field ini) | ukuran tombolnya mengikuti sisi pendek; cocok untuk sebagian besar game |
| `"width"`, `"height"` | mengikuti lebar atau tingginya: terlihat di tablet |
| sebuah angka dari 0 sampai 1 | di antaranya, seperti Match di Unity: 0 adalah lebarnya, 1 adalah tingginya |
| `"auto"` | SDK mengukur skalanya lewat template pertama yang ditemukannya dan mengingatnya untuk layar ini |

## Cara memeriksa layar lain

**Di ponsel Anda sendiri.** Ponselnya menampilkan layar berukuran lain untuk sementara, dan gamenya menata tombolnya seperti
yang dilihat pemainnya:

```powershell
astra-bot shot --screen 1080x2400 -o shots\20x9.png
astra-bot run . --screen 720x1600
```

`astra-bot` bertanya dulu sebelum mengubah apa pun dan mengembalikan layar lamanya di akhir. Kalau kabelnya tercabut lebih dulu,
menjalankan `--screen` berikutnya atau `astra-bot screen reset` akan mengembalikannya. Layar yang paling umum adalah `1080x2400`,
`1080x2340`, `720x1600`, `1440x3120`, emulator `1080x1920` dan `720x1280`, tablet `1600x2560`.

Di realme, OPPO, dan OnePlus, nyalakan dulu "Disable permission monitoring" di opsi developer, di Xiaomi "USB
debugging (Security settings)".

**Dengan tangkapan layar.** Kumpulkan tangkapan layar dari ponsel yang berbeda-beda di satu folder, misalnya dari para pemain:

```powershell
astra-bot screens shots .
```

Perintahnya menampilkan template mana yang ditemukan pada tangkapan layar yang mana, dan di posisi mana. Tangkapan layar yang direnggangkan ke ukuran lain di
editor gambar tidak berguna: game sungguhan akan menata tombolnya secara berbeda.

## Kalau sebuah layar sama sekali tidak cocok

Tulis proporsi mana saja yang sanggup ditangani botnya, sisi panjang terhadap sisi pendek:

```json
"screen": { "base_width": 1440, "base_height": 3120, "aspect": [1.77, 2.4] }
```

Di layar lain, botnya tidak berjalan dan langsung memberitahu alasannya, alih-alih berhenti di tengah pertandingan.

## Memindahkan bot yang ditulis untuk satu ponsel

1. Tulis `base_width` dan `base_height` ponsel Anda.
2. Kode yang membaca piksel sendiri: pakai `frame = self.screen.frame()`. Di ponsel Anda, frame-nya tetap sama.
3. Sentuhan lewat angka: `self.device.tap(x, y)` → `self.screen.tap(x, y)`. Area: `self.screen.region(x, y, w, h)`.
4. Periksa `--screen 1080x2400` dan `--screen 720x1600`, lalu tetapkan `anchor` di tempat yang meleset.
5. `wm size` Anda sendiri di dalam bot tidak dibutuhkan lagi: layar pemainnya tetap apa adanya.

## Apa yang tidak bisa dilakukan self.screen

- Tata letak yang lain: kalau gamenya menampilkan tombol yang berbeda di tablet, Anda butuh template tersendiri.
- Gambar yang sangat kecil: pada 720×1600 sebuah angka berukuran separuh dari ukurannya pada 1440×3120 dan bisa jadi tidak terbaca. Periksa pada `720x1600`.
- Rotasi: bot untuk layar potret tidak bekerja di layar lanskap.

Contoh: [examples/any-screen](../../../examples/any-screen/).
