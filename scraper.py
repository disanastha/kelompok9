import argparse
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

from database import init_db, simpan_banyak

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


def main(jumlah=20, kategori="top", pekerja=8, jeda=0.3):
    init_db()
    ids = ambil_json(KATEGORI[kategori])
    if not ids:
        log("Tidak bisa mengambil daftar post. Cek koneksi internet.")
        return 0
    ids = ids[:jumlah]
    log(f"Mulai scraping {len(ids)} post ({kategori})")
    total = 0
    with ThreadPoolExecutor(max_workers=pekerja) as pool:
        for n, pid in enumerate(ids, 1):
            jml = scrape_post(pid, pool)
            total += jml
            log(f"({n}/{len(ids)}) post {pid}: {jml} item tersimpan")
            time.sleep(jeda)
    log(f"Selesai. Total {total} item tersimpan.")
    return total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Scraper Hacker News")
    p.add_argument("--jumlah", type=int, default=20, help="jumlah post (default 20)")
    p.add_argument("--kategori", choices=KATEGORI.keys(), default="top")
    a = p.parse_args()
    main(a.jumlah, a.kategori)