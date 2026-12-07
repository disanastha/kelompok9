import argparse
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

from database import ambil_post_ids, ambil_post_lama, init_db, simpan_banyak

BASE = "https://hacker-news.firebaseio.com/v0"
KATEGORI = {
    "top": "topstories",
    "new": "newstories",
    "best": "beststories",
    "ask": "askstories",
    "show": "showstories",
}
HEADERS = {"User-Agent": "kelompok9-hn-harvester/1.0 (Tugas STI)"}
session = requests.Session()
session.headers.update(HEADERS)


def log(pesan):
    print(f"[{datetime.now():%H:%M:%S}] {pesan}", flush=True)


def ambil_json(path, percobaan=3):
    for i in range(percobaan):
        try:
            r = session.get(f"{BASE}/{path}.json", timeout=15)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            if i == percobaan - 1:
                log(f"Gagal mengambil {path}: {e}")
                return None
            time.sleep(1.5 * (i + 1))


def bersihkan_html(teks):
    if not teks:
        return None
    teks = re.sub(r"<p>", "\n\n", teks)
    teks = re.sub(r"<[^>]+>", "", teks)
    return html.unescape(teks).strip()


def ubah_item(item, tipe, post_id):
    if not item or item.get("deleted") or item.get("dead"):
        return None
    return {
        "id": item["id"],
        "tipe": tipe,
        "user_id": item.get("by"),
        "judul": item.get("title"),
        "teks": bersihkan_html(item.get("text")),
        "url": item.get("url"),
        "skor": item.get("score"),
        "tanggal": datetime.fromtimestamp(item["time"]).isoformat(timespec="seconds"),
        "parent_id": item.get("parent"),
        "post_id": post_id,
        "jml_komentar": item.get("descendants"),
        "link_hn": f"https://news.ycombinator.com/item?id={item['id']}",
        "diambil_pada": datetime.now().isoformat(timespec="seconds"),
    }


def scrape_post(post_id, pool):
    post = ambil_json(f"item/{post_id}")
    baris = ubah_item(post, "post", post_id)
    if not baris:
        return 0
    hasil = [baris]

    level = post.get("kids", [])
    while level:
        items = list(pool.map(lambda i: ambil_json(f"item/{i}"), level))
        level_berikut = []
        for it in items:
            b = ubah_item(it, "komentar", post_id)
            if b:
                hasil.append(b)
                level_berikut += it.get("kids", [])
        level = level_berikut

    simpan_banyak(hasil)
    return len(hasil)


def main(jumlah=20, kategori="top", pekerja=5, jeda=0.2, perbarui_lama=3):
    init_db()
    ids = ambil_json(KATEGORI[kategori])
    if not ids:
        log("Tidak bisa mengambil daftar post. Cek koneksi internet.")
        return 0

    sudah_ada = ambil_post_ids()

    # 1. Cari sejumlah `jumlah` post BARU yang belum ada di database
    ids_baru = [pid for pid in ids if pid not in sudah_ada][:jumlah]

    # 2. Ambil beberapa post LAMA untuk diperbarui skor & komentarnya
    ids_update = [pid for pid in ambil_post_lama(perbarui_lama) if pid not in ids_baru]

    target_ids = ids_baru + ids_update
    log(
        f"Mulai scraping {len(ids_baru)} post baru + "
        f"{len(ids_update)} update post lama ({kategori})"
    )

    total = 0
    with ThreadPoolExecutor(max_workers=pekerja) as pool:
        for n, pid in enumerate(target_ids, 1):
            label = "BARU" if pid in ids_baru else "UPDATE"
            jml = scrape_post(pid, pool)
            total += jml
            log(f"({n}/{len(target_ids)}) [{label}] post {pid}: {jml} item tersimpan")
            time.sleep(jeda)

    log(f"Selesai. Total {total} item diproses ({len(ids_baru)} post baru).")
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Scraper Hacker News")
    p.add_argument("--jumlah", type=int, default=20, help="jumlah post baru (default 20)")
    p.add_argument("--kategori", choices=KATEGORI.keys(), default="top")
    p.add_argument("--update-lama", type=int, default=3, help="jumlah post lama yang di-refresh")
    a = p.parse_args()
    main(a.jumlah, a.kategori, perbarui_lama=a.update_lama)
