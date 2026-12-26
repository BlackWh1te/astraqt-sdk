# API bot

```python
from astra_bot import Bot, run, vision, Frame, Match, Point, CallError, Stopped
```

## Siklus hidup

```python
class MyBot(Bot):
    def on_start(self): ...            # sekali, sebelum loop() pertama
    def loop(self): ...                # berulang-ulang; return False untuk mengakhiri sesi
    def on_stop(self, reason): ...     # sekali di akhir; sentuhan bekerja di sini selama bot tak punya workspace
    def on_series(self, state): ...    # antrean, target, atau jeda berubah (ruang kerja)
    def on_action(self, action): ...   # pengguna menekan tombol dari workspace.actions
    def on_clip(self, clip): ...       # sebuah rekaman dimulai atau sudah tersimpan
    def on_settings(self, changed): ...# pengguna mengubah pengaturan saat bot berjalan
    def on_ui(self, event): ...        # pengguna menyentuh sesuatu di panel Anda (self.ui)
    def on_pause(self): ...            # pengguna mengambil ponselnya
    def on_resume(self): ...           # dan mengembalikannya

if __name__ == "__main__":
    run(MyBot)
```

`reason` di `on_stop`:

| `reason` | Kapan |
|---|---|
| `finished` | `loop()` mengembalikan False, atau `self.stop()` tanpa alasan tersendiri |
| `user` | pengguna menekan "Stop" (Berhenti) |
| `licence` | lisensinya habis atau diambil kembali oleh aplikasi |
| `no_hours` / `refused` / `offline` | jam paket langganan sudah habis / server menolak / server tidak menjawab (`NoHours`) |
| `device_lost` | ponsel atau emulatornya terputus |
| `app_exit` | Astra Qt sedang ditutup |
| `host_gone` | aplikasinya hilang: `stdin` bot ditutup |
| `stop` | host menutup masukannya (`stopping`): bot dengan `workspace` sudah dalam proses berhenti |
| `replay_end` | rekamannya habis (`astra-bot replay`) |
| `call_failed:<code>` | sebuah panggilan ke host gagal (`CallError`), misalnya `call_failed:timeout` |
| `error:<Exception>` | botnya crash |

`on_stop` sama sekali tidak dijalankan kalau sesinya tidak pernah dimulai: `bad_manifest`, `no_hello`, `bad_protocol`,
`wrong_bot`, `bad_run_kind`, `no_licence`. Semuanya muncul di log dan di kode keluar (`stopped.reason`
di docs/en/PROTOCOL.md).

`on_stop` punya 15 detik, dan `self.sleep()` di sana menunggu paling lama 2 detik sekali jalan. Sentuhan hanya bekerja di
bot tanpa `workspace`: kalau ada, masukannya ditutup sejak detik pertama penghentian dan SDK melewatinya.
Sebuah exception dari `on_stop` (termasuk `self.stop()`) tidak lagi merusak akhir sesi: SDK menulis satu baris
ke log dan menyelesaikannya dengan benar.

Selama pengguna memegang ponselnya (jeda), sentuhan menunggu dan `self.sleep()` tidak berakhir — bot akan melanjutkan
dari tempat yang sama. Anda tidak perlu melakukan apa pun untuk itu.

## Apa yang diberikan self

| | |
|---|---|
| `self.device` | layar dan masukan |
| `self.screen` | koordinat dan template ponsel Anda di layar mana pun ([layar](13-any-screen.md)) |
| `self.app` | perkakas Astra Qt: profil, makro, perekaman, AI, HUD |
| `self.ui` | panel Anda sendiri di jendela Astra Qt ([panel](09-ui.md)) |
| `self.bridge` | jembatan ke dalam game Anda ([GAME_BRIDGE](../../en/GAME_BRIDGE.md)) |
| `self.settings` | pengaturan (hanya baca), `self.settings["rounds"]` |
| `self.mode` | id mode jalan |
| `self.log` | log: `self.log.info(...)`, `.warning`, `.error`; terlihat di Astra Qt |
| `self.data_dir` | folder untuk file bot (state, cache), disimpan antar-sesi |
| `self.manifest` | manifes yang sudah diurai |
| `self.run_kind` | `"test"` atau `"verified"` |
| `self.stopping`, `self.paused` | penanda |

## Menunggu dan berhenti

| | |
|---|---|
| `self.sleep(seconds)` | jeda. Pakai ini alih-alih `time.sleep`: "Stop" langsung memutusnya |
| `self.wait_until(function, timeout, interval=0.25)` | tunggu sampai fungsinya mengembalikan sesuatu yang benar; `True`/`False` |
| `self.wait_for(template, timeout=10, threshold=0.85, region=None)` | tunggu sampai sebuah gambar muncul; `Match` atau `None` |
| `self.tap_template(template, timeout=0)` | cari dan sentuh; `True` kalau tersentuh |
| `self.stop(reason="finished")` | akhiri sesi dari dalam kode |
| `self.thread(function, *args, name=None)` | pekerjaan Anda sendiri di thread terpisah; mengembalikan sebuah `Thread` |

Penghentian dibangun di atas exception `Stopped`: ia terlempar keluar dari `sleep` dan dari sentuhan saat pengguna
menekan "Stop". Seperti `KeyboardInterrupt`, ia tidak mewarisi `Exception`, jadi `try/except Exception` di kode
Anda tidak akan menangkapnya. Jangan menulis `except:` kosong, dan tangkap error perangkat dengan `except CallError`.

### Thread Anda sendiri

`self.thread(self.watch_chat)` menjalankan sebuah thread latar: "Stop" lewat begitu saja di sana (sebuah `Stopped` di
dalamnya sekadar mengakhiri thread itu), dan error lain mana pun ditulis ke log beserta traceback-nya tanpa mengakhiri sesi.
Hook (`on_settings`, `on_ui`, `on_series`, `on_action`, ...) selalu berjalan di thread `loop()`, jadi Anda tidak
perlu mengunci apa pun sendiri; di thread latar, `self.sleep()` dan masukan bekerja seperti biasa dan diputus
oleh "Stop" dengan cara yang sama. `Connection.call` (panggilan apa pun ke host) bisa menunggu sampai dua timeout berturut-turut:
pertama antrean panggilan, lalu jawabannya sendiri — dengan `timeout=15` itu berarti sampai 30 detik.

## Status dan riwayat

```python
self.status("Berjalan", coins=120, runs=3)    # baris keadaan + field pada kartu bot
self.event("drop", "Sebilah pedang jatuh", rarity="epic")   # satu baris di riwayat
self.counter("coins", 5)                  # penghitung sederhana: +5, mengembalikan totalnya
self.preview(image)                       # gambar di kartu (frame dengan kotak Anda sendiri)
```

`status` boleh dipanggil sesering mungkin: SDK mengirimnya paling banyak 5 kali per detik. `preview` tidak memakan
apa pun selama tidak ada yang melihat kartu botnya.

## Perangkat: self.device

### Frame

```python
frame = self.device.frame()          # Frame: frame.image (numpy BGR), frame.width, frame.height
frame = self.device.frame(max_side=960)   # lebih kecil — pencarian lebih cepat
frame.pixel(100, 200)                # (B, G, R)
piece = frame.crop((x, y, w, h))     # sebagian frame: koordinatnya mulai dari sudut region itu
frame.save("debug.png")
```

Frame yang dipotong menyimpan `piece.origin` — sudut kiri atasnya dalam piksel frame penuh — dan `piece.to_full(hit)`
mengubah apa yang ditemukan pada potongan itu kembali menjadi koordinat frame penuh. `vision.find` pada sebuah potongan
tetap mengembalikan koordinat potongan itu: `self.device.tap(piece.to_full(hit))`.

Di Astra Qt sebuah frame tiba dalam 1–10 ms (aliran layar). Di `astra-bot run` (ADB) perlu 0.3–1.5 s
tergantung resolusi layarnya: di layar besar SDK sendiri yang memilih tangkapan layar JPEG yang cepat
(`ASTRA_ADB_CAPTURE=raw` memberi piksel yang persis tetapi lebih lambat). Untuk men-debug vision, rekaman lebih
praktis (`astra-bot record` / `replay`).

### Koordinat

Di mana pun Anda boleh memberikan **piksel frame** (bilangan bulat), **pecahan layar** (pecahan, dari 0 sampai 1),
sebuah `Point` atau sebuah `Match`:

```python
self.device.tap(540, 1650)       # piksel dari frame terakhir
self.device.tap(0.5, 0.85)       # pecahan: tengah menurut lebar, 85% menurut tinggi
self.device.tap(match)           # pusat template yang ditemukan
```

### Masukan

| | |
|---|---|
| `tap(point)` | sebuah sentuhan |
| `hold(point, ms=600)` | tekan lama |
| `swipe(from, to, ms=300)` | sapuan |
| `touch("down"/"move"/"up", point, pointer=0)` | multi-sentuh, jari 0–9: ponsel di Astra Qt dan layar demo; lewat ADB hanya jari 0 |
| `with finger(0, point) as f: f.move(point)` | jari yang melepaskan dirinya sendiri, bahkan saat terjadi error ([dua jari](11-workspace.md#dua-jari-sekaligus)) |
| `release()` | lepaskan semua jari |
| `key("back")` / `back()` / `home()` | tombol Android: back, home, recents, enter, del, volume_up/down, power |
| `text("hello")` | mengetik teks (lewat ADB hanya huruf Latin) |

### Aplikasi dan selebihnya

| | |
|---|---|
| `foreground()` | paket aplikasi yang sedang di layar |
| `game_open()` | apakah game dari manifes sedang di layar |
| `start_app()` / `stop_app()` | jalankan/tutup game (hanya paket dari `game.packages`) |
| `clipboard(text=None)` | papan klip (Astra Qt) |
| `push_file("data/save.json")` | sebuah file dari folder bot ke `/sdcard/Download` (izin `files`) |

## Vision: vision

```python
hit = vision.find(frame, "templates/play.png", threshold=0.85, region=(0, 0.5, 1, 0.5))
hits = vision.find_all(frame, "templates/coin.png", 0.9, max_results=20)
best = vision.find_any(frame, ["templates/ok.png", "templates/ok_pressed.png"])
```

- `Match`: `x, y, w, h, score, name`, `match.center`.
- `region` adalah `(x, y, w, h)` dalam piksel atau dalam pecahan: cari hanya di situ (lebih cepat dan tanpa salah temu).
  Pecahan adalah region yang keempat angkanya berada di 0..1 dan setidaknya satu di antaranya pecahan:
  `(0, 0.5, 1, 0.5)` adalah separuh bawah frame. Keempatnya sebagai bilangan bulat berarti piksel: `(0, 0, 1, 1)` adalah
  area 1×1 px. Mencampurnya ditolak (`(0, 0.5, 1920, 0.5)` adalah error).
- PNG transparan dicocokkan lewat bagiannya yang tidak tembus pandang: potong latarnya di editor gambar.
- Template menskalakan dirinya sendiri kalau manifes punya `screen.base_width/base_height`. Kalau tidak, pakai `scale=0.5`.
  Skalanya mengikuti sisi **pendek** (ukuran antarmuka game mengikuti tinggi layar): tangkapan layar 2400×1080
  pada frame 1920×1080 bernilai 1.0, dan pada 2560×1440 bernilai 1.333. Kalau frame-nya punya rasio aspek lain
  dan tidak ada yang ditemukan pada skala itu, SDK melakukan satu lintasan terakhir dengan skala sisi panjang yang lama.
- `gray=True` mencari dalam gradasi abu-abu (lebih cepat, tidak peduli warna).

| Warna dan layar | |
|---|---|
| `find_color(frame, (B,G,R), tolerance=20, region=None)` | pusat dari piksel berwarna itu, atau `None` |
| `count_color(...)` | berapa banyak piksel seperti itu |
| `color_near(frame, point, (B,G,R), tolerance)` | apakah warna di titik itu cukup mirip? |
| `bar_fill(frame, region, (B,G,R))` | seberapa penuh bar HP/MP: 0..1 |
| `diff(a, b, region)` / `changed(a, b)` | apakah layarnya berubah |

Warna di OpenCV adalah **B, G, R**, bukan RGB.

Untuk teks, pasang pustaka OCR mana pun (`rapidocr`, misalnya).

## Perkakas Astra Qt: self.app

| | Izin |
|---|---|
| `profile_keys()` | `app.profile` — tombol-tombol dari profil kontrol game |
| `press_key("Q")` | `app.profile` — tekan seolah-olah dari papan ketik |
| `macros()`, `run_macro(id)` | `app.macros`; belum tersedia: Astra Qt 1.3.1 menjawab `unsupported` |
| `record("save_replay", seconds=30)` | `app.record` — simpan beberapa detik video terakhir |
| `ai_ask("Ada apa di layar?")` | `app.ai`; belum tersedia: Astra Qt 1.3.1 menjawab `unsupported` |
| `hud([{"kind": "box", "x":.., "y":.., "w":.., "h":.., "text": "mob"}])` | `app.ui` — bentuk di atas jendela ponsel |
| `notify("Selesai", "100 terkumpul")` | — notifikasi di baki sistem |

Di `astra-bot run` semuanya (kecuali `notify` dan `hud`) menjawab `CallError("unsupported")`: periksalah di Astra Qt.

## Tombol dan mouse: self.keys, self.mouse

Sebuah bot bisa bermain dengan tombol yang sama seperti manusia: dengan tombol dan gerakan mouse, bukan koordinat. Letak setiap
tombol di layar ditulis di sebuah **tata letak**. Itu adalah profil kontrol Astra Qt biasa: tempatkan tombolnya di editor
(Ctrl+Shift+K) dan taruh file profilnya di folder bot.

```json
"permissions": ["app.profile"],
"layout": "layout.json"
```

```python
self.keys.press("Q")                    # tekan lalu lepas
self.keys.hold("W", 1.5)                # tahan satu setengah detik
with self.keys.held("W", "Shift"):      # tahan selama blok ini berjalan
    self.mouse.move(400, 0)             # dan putar kamera ke kanan pada saat yang sama
    self.mouse.click("left")            # tombol mouse: left, right, middle, back, forward
self.mouse.move(0, -150, ms=300)        # mulus ke atas dalam 0.3 s
```

- Tanpa `layout`, yang dipakai adalah profil yang dipilih pengguna di halaman “Controls” (Kontrol), tetapi hanya pada perangkat “Phone in Astra
  Qt” (Ponsel di Astra Qt). Dengan tata letaknya sendiri, bot tidak bergantung pada apa yang pengguna tetapkan ke tombol dan bekerja di perangkat mana pun.
- `self.keys.names` — tombol-tombol dari tata letak beserta labelnya, `self.keys.source` — `"bot"` atau `"user"`, `self.keys.reload()`
  membacanya ulang.
- `mouse.move(dx, dy)`: `dx` ke kanan, `dy` ke bawah. Satuannya adalah satu piksel gerakan mouse di jendela ponsel selebar 1920 piksel
  pada sensitivitas 1.0. Sensitivitas, DPI, ukuran jendela, dan apakah jendelanya aktif tidak berpengaruh: satu perintah berarti
  putaran yang sama persis. Tanpa `ms` kecepatannya 3750 satuan per detik.
- Tombol dan mouse adalah sentuhan, jadi hal yang sama berlaku untuknya: jeda, “Stop”, aplikasi lain di layar, batas 120
  gerakan per detik. Semua yang ditahan dilepaskan di akhir blok, setelah sebuah error, dan saat bot berhenti.
- Yang didukung: tombol biasa, tekan ganda dan tekan berkali-kali, sapuan, joystick, arah pandang mouse, dan tombol Android (pada ponsel di
  Astra Qt hanya Back dan Home). Bidik (`KMT_AIM`) dan makro hanya bekerja di profil milik pengguna.
- Di emulator lewat ADB hanya ada satu jari: tombol dan arah pandang pada saat bersamaan menghasilkan `CallError("busy")`.
- Tata letak bukan izin untuk bermain curang: bidik otomatis dan anti-recoil di mode kompetitif dilarang oleh
  [aturan](07-rules.md), dan bot seperti itu tidak akan diterima di katalog.

Bot yang siap pakai ada di `examples/keys-demo`, dan tidak butuh ponsel. `self.app.press_key()` yang lama tetap seperti semula.

## Panel: self.ui

```python
self.panel = (self.ui.panel("main", "Clicker")
              .toggle("farm", "Farm", True)
              .slider("speed", "Jeda, dtk", 1.0, min=0.2, max=5.0, step=0.1)
              .button("reset", "Reset")
              .log("log", 6))
self.panel.show()                       # False — host ini tidak menggambar panel, bot tetap jalan
self.panel.append("log", "putaran 12")  # satu baris ke log panel
self.sleep(self.panel["speed"])         # nilai slider-nya
```

Penekanan dan perubahan tiba di `on_ui(event)`: `event.panel`, `event.id`, `event.event` (`change` atau
`click`), `event.value`. Butuh izin `app.ui`. Rinciannya: [panel bot](09-ui.md).

## Error

`CallError.code`: `bad_params`, `not_permitted`, `not_foreground`, `rate_limited` (lebih dari 30 aksi per
detik), `paused`, `device_lost`, `timeout`, `unsupported`, `internal`. `DeviceLost` berarti ponselnya
terputus. Exception yang tidak ditangani menghentikan bot dengan kode keluar 1 dan traceback lengkap di log.
