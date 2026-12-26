# Ruang kerja: hero, antrean, riwayat, rekaman

Anda butuh **Astra Qt 1.5.0** dan **SDK 1.3.0**. Anda menjelaskan botnya lewat data di `astra-bot.json`, dan penggunanya yang mengendalikannya
di dalam Astra Qt: sebuah bot tidak punya jendela, halaman web, maupun server sendiri. Aturan protokolnya yang persis ada di
[WORKSPACE.md](../../en/WORKSPACE.md), dan contoh yang siap pakai ada di `examples/workspace-demo`.

## Apa yang didapat pengguna

| Tab | Dari mana asalnya |
|---|---|
| "Overview" (Ringkasan) | semua bot punya: progresnya, frame-nya, latensinya, pratinjau dengan area Anda, field `status_fields` |
| "Heroes" (Hero; atau nama Anda sendiri untuk tab ini) | `workspace.collections` + `self.collections[...].update()` |
| "Queue" (Antrean) | `workspace.series` + `self.series` |
| "Settings" (Pengaturan) | `settings`, semua bot punya |
| "Images" (Gambar) | `icon`, `cover`, gambar hero dan mode; pengguna boleh mengganti gambar mana pun |
| "History" (Riwayat) | sesi-sesinya dimiliki semua bot, pertandingannya berasal dari `self.series` |
| "Journal" (Jurnal), "Recordings" (Rekaman) | semua bot punya, tanpa perlu kode |

## Bot terpendek dengan antrean

```python
from astra_bot import Bot, run

class Arena(Bot):
    def loop(self):
        job = self.series.next()              # menunggu saat dijeda; None — targetnya tercapai atau antreannya habis
        if job is None:
            return False
        self.open_hero(job.hero)              # kode Anda: pilih job.hero dan mode job.mode
        self.find_match()                     # pencariannya; kalau dibatalkan — cukup return, pertandingannya belum dimulai
        with self.series.match(job, id=self.read_match_id()) as match:
            while (result := self.see_result()) is None:
                self.play_step(job)
            match.result(result, trophies=self.see_trophies())

if __name__ == "__main__":
    run(Arena)
```

```json
"workspace": {
  "version": 1,
  "collections": [ { "id": "heroes", "title": "Hero", "singular": "hero", "source": "data/heroes.json",
    "fields": [ { "key": "level", "label": "Level", "type": "int", "role": "level" },
                { "key": "trophies", "label": "Trofi", "type": "int", "role": "trophies" } ] } ],
  "series": { "collection": "heroes", "goals": ["matches", "wins", "trophies", "time"] }
}
```

## Aplikasinya yang menghitung pertandingan

- `self.series.next()` — "siapa yang dimainkan berikutnya". Ia memeriksa targetnya, antreannya, jeda setelah pertandingan, dan pencocokannya.
- `with self.series.match(job, id=...)` — awal dan akhir satu pertandingan. `id` harus unik untuk setiap pertandingan: nomor pertarungan dari
  gamenya, atau `run-number`. Tanpa `id`, SDK akan membuatnya sendiri, tetapi pertandingan yang sama ini tidak bisa dilanjutkan setelah botnya crash.
- `match.result("win" | "loss" | "draw" | "unknown", trophies=8)`. Layar hasilnya terlihat selama banyak frame: kirim sebanyak
  yang Anda mau, yang dihitung tetap satu. Tidak dikenali — katakan `"unknown"` dengan jujur: serinya berhenti, dan pengguna menetapkan hasilnya sendiri.
- `match.result(...)` dan `report(...)` mengembalikan jawaban aplikasinya: `counted`, `duplicate`, `conflict` (hasil lain sudah
  tercatat), `goal_reached`, `hold`, `progress`.
- `match.cancel("device_lost")` — pertandingannya gagal dan tidak dihitung. Kalau Anda keluar dari `with` lewat sebuah error atau lewat "Stop" (Berhenti), SDK yang membatalkannya sendiri.
- Keluar dari `with` tanpa hasil dan tanpa pembatalan sama saja dengan `"unknown"`.
- `self.series.report(id, result)` — kirim hasilnya belakangan, misalnya untuk pertandingan yang terputus pada sesi sebelumnya
  (`self.series.open_match`).

## Hero

```python
self.collections["heroes"].update({"ember": {"level": 9, "trophies": 512}}, source="screen")
```

Kirim hanya apa yang sudah Anda baca. Field yang tidak diketahui apa pun ditampilkan aplikasinya sebagai tanda hubung, bukan sebagai nol. Jumlah pertandingan
dan rasio kemenangan dihitung aplikasinya dari riwayat.

## Profil perilaku

```python
class Arena(Bot):
    profiles = {"calm": CalmStyle, "bold": BoldStyle}   # kelas-kelas biasa milik bot
    def play_step(self, job):
        self.behaviour().step(self)                     # objek profil yang dipilih untuk pertandingan ini
```

Objeknya dibuat sekali per sesi: `CalmStyle()`, atau `CalmStyle(bot)` kalau konstruktornya butuh botnya. Di manifes,
`workspace.profiles` memuat `id` yang sama. Aplikasinya hanya meneruskan `id`-nya: itu tidak bisa dipakai untuk memuat atau menjalankan
kode milik orang lain.

## Area pengenalan dan aksi

```python
self.regions([{"label": "bola", "x": .41, "y": .30, "w": .05, "h": .08, "score": .93}])   # terlihat di "Overview"

def on_action(self, action):                 # sebuah tombol dari workspace.actions
    if action.id == "scan_heroes":
        return f"Hero yang terbaca: {self.scan()}"   # pengguna akan melihat teks ini
```

Kotaknya hilang sendiri setelah 1.5 s (`ttl_ms`). `regions()` mengembalikan `False` kalau set ini dilewati: terlalu banyak per detik.

## Dua jari sekaligus

```python
with self.device.finger(0, (0.2, 0.75)) as move, self.device.finger(1, (0.85, 0.75)) as aim:
    move.move((0.25, 0.70))
    aim.move((0.80, 0.60))
```

Keluar dari `with` melepaskan jarinya bahkan saat terjadi error, dan saat dijeda, saat "Stop", serta saat perangkatnya hilang, aplikasinya
sendiri yang melakukannya. Jeda di tengah jalan: SDK menunggu lalu meletakkan jarinya lagi pada `move` berikutnya. Anda butuh ponsel atau emulator
yang terbuka di Astra Qt, atau layar demo; lewat ADB polos hanya satu jari yang bekerja. Gerakan: sampai 120 per detik untuk semuanya bersama-sama.

Kalau aplikasi lain menutupi gamenya (sebuah panggilan, sebuah notifikasi), SDK menunggu gamenya kembali dan tidak menekan apa pun.

Frame dan jari boleh berada di thread yang berbeda: frame yang lambat tidak menahan sentuhannya.

## Lebih dari empat frame per detik

`"screen": { "max_fps": 15 }` di manifes, sampai 30. Minta sebanyak yang bisa Anda proses. Laju sebenarnya dan latensinya
ditampilkan di "Overview". Pada layar yang diam, ponselnya tidak mengirim frame baru: frame terakhir tiba 150–500 ms kemudian.

## Tanpa ponsel: layar demo

Pilih perangkat "Demo screen" (Layar demo) atau jalankan `astra-bot run . --demo --goal matches:10`. Dengan skenario Anda sendiri
(`workspace.demo`), ini sebuah game sederhana: layar, tombol, stik, hasil pertandingan. Periksa di sana semua yang sulit ditemui secara
langsung: `"results": ["win", "unknown", "lost", "cancel"]`, tombol "Minimise the game" (Kecilkan gamenya) dan "Disconnect" (Putuskan sambungan), ukuran 1600×900, 1600×896, 1920×1080.

## Jaringan saraf di dalam .venv Anda sendiri

Astra Qt menjalankan bot dari `.venv` di dalam foldernya kalau `.venv` itu ada. Python yang tertanam (3.12, numpy, OpenCV, SDK) kemudian tidak ikut berperan.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install astraqt-sdk onnxruntime-directml
```

| Python | onnxruntime-directml |
|---|---|
| 3.11, 3.12, 3.13, 3.14 | 1.24.4 |
| 3.10 | 1.23.0 |

- Pasang **hanya satu** paket: `onnxruntime-directml` dan `onnxruntime` saling menimpa. CPU ada di keduanya.
- `import onnxruntime` sebelum `numpy`, `cv2`, dan `astra_bot`: pustakanya mencari `DirectML.dll` miliknya sendiri di sebelahnya.
- DirectML butuh `enable_mem_pattern = False` dan mode sekuensial.
- Cadangannya adalah kode yang sama dengan provider lain:

```python
import onnxruntime as ort

def session(path):
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    for providers in (["DmlExecutionProvider", "CPUExecutionProvider"], ["CPUExecutionProvider"]):
        try:
            return ort.InferenceSession(path, options, providers=providers)
        except Exception:                      # tidak ada kartu grafis dengan DirectX 12, atau memorinya sedang sibuk
            continue
    raise RuntimeError("model tidak termuat, baik di kartu grafis maupun di prosesor")
```

Muat modelnya di `on_start`: bot punya 20 detik untuk `ready`, jadi jangan di level modul. `.venv` tidak cocok untuk
katalog: bot terverifikasi berjalan di Python yang tertanam, jadi sepakati dulu pustakanya dengan kami.

## Di mana datanya disimpan

- `self.data_dir` — folder bot, tulis apa pun yang Anda mau ke dalamnya.
- Riwayat, antrean, gambar pengganti, jurnal, dan daftar rekaman adalah milik aplikasinya dan disimpan terpisah; bot
  tidak melihatnya. Pembaruan bot tidak menyentuhnya. Tidak ada satu pun dari itu yang dikirim ke mana-mana.
- Nilai `secret` disimpan terenkripsi, dan jurnalnya menampilkan `•••` sebagai gantinya.
