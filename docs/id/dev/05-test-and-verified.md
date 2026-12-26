# Bot uji dan bot terverifikasi

| | Uji | Terverifikasi |
|---|---|---|
| Bagaimana munculnya | "Bots → My bots → + Add bot" (Bot → Bot saya → Tambah bot) | dari katalog Astra, setelah peninjauan |
| Siapa yang bisa menjalankannya | hanya orang yang menambahkannya, di PC ini | semua orang yang punya akses ke bot itu di katalog |
| Lisensi | lisensi uji, dibuat di PC Anda, tanpa server Astra | dari server Astra |
| Perangkat sekaligus | 1 | sebanyak yang diizinkan ketentuan botnya |
| Di aplikasinya | lencana "TEST", sebuah peringatan sebelum dijalankan pertama kali | tanda "Verified by Astra" (Terverifikasi oleh Astra) |
| Bisa dijual | tidak | ya |

## Berapa banyak bot uji

| Paket langganan | Bot uji |
|---|---|
| tanpa langganan | bot uji tidak berjalan |
| Basic | 1 |
| Plus | 2 |
| Pro | 3 |
| Max | 5 |

Sebuah bot uji terikat pada akun dan PC Anda. Di PC lain Anda harus menambahkannya lagi, dan di sana bot itu akan
memakai satu tempat dari batasnya. `astra-bot run` tidak memeriksa paket langganan: itu perkakas pengembangan.

## Lisensi di dalam kode

Tidak ada yang perlu dilakukan: SDK menerima dan memeriksa lisensinya sendiri. Tanpa lisensi yang sah, bot berhenti
dengan kode keluar 2 (`no_licence`). Untuk memeriksa perilaku itu: `astra-bot run --no-ticket`.

Build terverifikasinya kami sendiri yang membangun dari kode sumber Anda. Build itu hanya menerima lisensi dari server Astra, jadi
build itu tidak bisa dijalankan sebagai bot uji untuk mengakali ketentuan katalog.
