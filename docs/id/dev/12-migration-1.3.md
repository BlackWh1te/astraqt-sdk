# Pindah ke SDK 1.3.0

## Dari SDK 1.2.0

Anda tidak harus mengubah kodenya: bot tanpa field `workspace` bekerja seperti sebelumnya. Periksa hal-hal ini.

| Dulu | Sekarang |
|---|---|
| `device.touch` menjawab `unsupported` | sekarang bekerja: 10 jari pada ponsel di Astra Qt dan di layar demo, 1 lewat ADB |
| sampai 40 pengaturan | sampai 120; di atas 40 — tetapkan `"min_host": "1.5.0"` |
| templat membesar mengikuti sisi panjang layar | sekarang mengikuti sisi pendek, seperti antarmuka gimnya sendiri; jika tidak ada yang ditemukan, cara lama juga dicoba |
| sentuhan bekerja di `on_stop` | masih bekerja selama bot tidak punya `workspace`. Dengan `workspace`, "Stop" langsung menutup masukannya, dan `on_stop` tinggal dipakai untuk menyimpan data |

Paketnya kini bernama `astraqt-sdk`; di kode tetap ditulis `from astra_bot import ...` dan perintahnya tetap `astra-bot`.
Hapus dulu yang lama: keduanya menaruh file di folder yang sama, dan menghapus yang lama belakangan akan merusak yang baru.

```powershell
pip uninstall astra-bot
pip install astraqt-sdk
```

Urutan perpindahannya: SDK baru → `astra-bot check .` → tambahkan `workspace` → periksa
di layar demo → periksa di ponsel. Tetapkan `"min_host": "1.5.0"` kalau bot Anda tidak ada gunanya tanpa tab-tab baru itu.

Astra Qt 1.4.2 dan yang lebih lama tidak mengenal `workspace` maupun `min_host`: keduanya tetap menjalankan botnya. Jadi periksa juga di dalam botnya (contoh untuk bot dengan antrean, `workspace.series`):

```python
def on_start(self):
    if not self.series.available:
        self.log.error("Butuh Astra Qt 1.5.0 atau lebih baru")
        self.stop()
```

## Dari kontroler eksternal (jendela Anda sendiri atau panel web)

| Di kontroler | Di Astra Qt |
|---|---|
| halaman web dengan tombol "Start" (Mulai) dan "Stop" (Berhenti) | bagian atas ruang kerja, tanpa perlu kode |
| daftar karakter beserta potretnya | `workspace.collections`, gambarnya ada di dalam paket; pengguna boleh menggantinya dengan milik sendiri |
| penghitung kemenangan dan kekalahan | buang saja: dengan `self.series`, aplikasinya yang mencatat skornya |
| file berisi statistik | "History" (Riwayat) → "Import…" (Impor…): sebuah JSON dengan daftar `matches` (`id`, `result`, `hero`, `started_at`); mengimpornya lagi tidak membuat duplikat |
| pengaturan di file Anda sendiri | `settings` dengan `group`, `unit`, `depends_on`, `scopes` |
| pilihan strategi | `workspace.profiles` + `profiles = {...}` di kelas botnya |
| ADB dan `minitouch` Anda sendiri | `self.device.finger()`, izin `adb` tidak dibutuhkan |
| perekaman layar | tab "Recordings" (Rekaman), tanpa perlu kode |
| tangkapan jendela atau scrcpy | `self.device.frame()`, `screen.max_fps` sampai 30 |
| log di sebuah file | `self.log` |

Apa yang belum ada:

- tab Anda sendiri dengan tata letak sesuka hati: hanya koleksi, field, gambar, dan tombol dari skemanya;
- lebih dari 30 frame per detik, dan frame langsung di memori kartu grafis;
- suara game, papan klip, makro, dan pertanyaan ke AI dari dalam bot;
- beberapa perangkat untuk satu bot uji;
- rekaman yang presisinya lebih baik dari 2 detik: kalau aplikasi lain menutupi gamenya lalu hilang dalam 2 s, frame itu bisa masuk ke videonya;
- beberapa jari lewat ADB polos;
- bekerja di latar belakang saat Astra Qt ditutup.
