# HN Harvester

Aplikasi web berbasis Python dan Flask untuk mengambil (*scraping*) data berita teratas beserta komentar dari **Hacker News** (`news.ycombinator.com`). Data hasil pengambilan disimpan ke database lokal SQLite dan ditampilkan lewat dashboard sederhana yang dilengkapi halaman login.

Dibuat untuk memenuhi tugas kelompok mata kuliah **Sistem dan Teknik Informasi**.

## Anggota Kelompok 9
1. **Nabila Rahayu Rosdiana Putri** (`@rdianap`) – Tampilan HTML (`templates/login.html`, `templates/dashboard.html`)
2. **Disa Nastha Gesiya** (`@disanastha`) – Scraper, Database SQLite & Flask (`scraper.py`, `database.py`, `app.py`, `requirements.txt`)
3. **Winana Sasya Nurlaela** (`@winanasasya11`) – CSS Styling, Pengujian & Dokumentasi (`static/style.css`, `README.md`, Laporan)

## Fitur
- Mengambil data *Top Stories* dan komentar dari API publik Hacker News (judul, URL, `user_id`, isi komentar tanpa tag HTML, skor, dan waktu posting).
- Menyimpan data ke file database SQLite (`data.db`) agar tidak hilang saat aplikasi ditutup.
- Halaman login untuk membatasi akses masuk ke dashboard (https://hnscraping.pythonanywhere.com/).
- Dashboard untuk melihat daftar data, mencari kata kunci tertentu, dan menjalankan ulang proses scraping langsung dari browser.

## Susunan File
```text
kelompok9/
├── app.py                  # Routing Flask (login, logout, dashboard)
├── database.py             # Setup tabel SQLite (data.db) & cek login
├── scraper.py              # Script ambil & bersihkan data dari API Hacker News
├── data.db                 # File database SQLite lokal
├── requirements.txt        # Daftar library yang dipakai
├── static/
│   └── style.css           # File CSS untuk tampilan web
└── templates/
    ├── login.html          # Halaman login
    └── dashboard.html      # Halaman utama dashboard
