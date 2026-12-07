import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "data.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS items (
                id           INTEGER PRIMARY KEY,
                tipe         TEXT NOT NULL,
                user_id      TEXT,
                judul        TEXT,
                teks         TEXT,
                url          TEXT,
                skor         INTEGER,
                tanggal      TEXT,
                parent_id    INTEGER,
                post_id      INTEGER,
                jml_komentar INTEGER,
                link_hn      TEXT,
                diambil_pada TEXT,
                dihapus_pada TEXT
            )
            """
        )
        # Tambah kolom dihapus_pada otomatis jika data.db lama belum punya
        kolom = [r["name"] for r in db.execute("PRAGMA table_info(items)").fetchall()]
        if "dihapus_pada" not in kolom:
            db.execute("ALTER TABLE items ADD COLUMN dihapus_pada TEXT")

        db.execute("CREATE INDEX IF NOT EXISTS idx_tipe ON items(tipe)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_user ON items(user_id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_post ON items(post_id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_dihapus ON items(dihapus_pada)")


def ambil_post_ids():
    with get_db() as db:
        rows = db.execute("SELECT id FROM items WHERE tipe = 'post'").fetchall()
        return {r["id"] for r in rows}


def ambil_post_lama(limit=5):
    with get_db() as db:
        rows = db.execute(
            """
            SELECT id FROM items
            WHERE tipe = 'post' AND dihapus_pada IS NULL
            ORDER BY diambil_pada ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [r["id"] for r in rows]


def simpan_banyak(rows):
    if not rows:
        return
    with get_db() as db:
        db.executemany(
            """
            INSERT OR REPLACE INTO items
            (id, tipe, user_id, judul, teks, url, skor, tanggal, parent_id,
             post_id, jml_komentar, link_hn, diambil_pada, dihapus_pada)
            VALUES (:id, :tipe, :user_id, :judul, :teks, :url, :skor, :tanggal,
                    :parent_id, :post_id, :jml_komentar, :link_hn, :diambil_pada, NULL)
            """,
            rows,
        )


def ringkasan():
    with get_db() as db:
        q = lambda sql: db.execute(sql).fetchone()[0]
        return {
            "total": q("SELECT COUNT(*) FROM items WHERE dihapus_pada IS NULL"),
            "post": q("SELECT COUNT(*) FROM items WHERE tipe='post' AND dihapus_pada IS NULL"),
            "komentar": q("SELECT COUNT(*) FROM items WHERE tipe='komentar' AND dihapus_pada IS NULL"),
            "user": q("SELECT COUNT(DISTINCT user_id) FROM items WHERE dihapus_pada IS NULL"),
            "terakhir": q("SELECT MAX(diambil_pada) FROM items WHERE dihapus_pada IS NULL"),
            "terhapus": q("SELECT COUNT(*) FROM items WHERE dihapus_pada IS NOT NULL"),
        }


def user_teraktif(limit=5):
    with get_db() as db:
        return db.execute(
            """SELECT user_id, COUNT(*) AS jumlah FROM items
               WHERE user_id IS NOT NULL AND dihapus_pada IS NULL
               GROUP BY user_id ORDER BY jumlah DESC LIMIT ?""",
            (limit,),
        ).fetchall()


def cari(q="", tipe="", user="", halaman=1, per_halaman=25, semua=False):
    where, params = ["dihapus_pada IS NULL"], []
    if q:
        where.append("(judul LIKE ? OR teks LIKE ?)")
        params += [f"%{q}%", f"%{q}%"]
    if tipe in ("post", "komentar"):
        where.append("tipe = ?")
        params.append(tipe)
    if user:
        where.append("user_id = ?")
        params.append(user)
    cond = " AND ".join(where)
    with get_db() as db:
        total = db.execute(f"SELECT COUNT(*) FROM items WHERE {cond}", params).fetchone()[0]
        sql = f"SELECT * FROM items WHERE {cond} ORDER BY tanggal DESC"
        if not semua:
            sql += " LIMIT ? OFFSET ?"
            params += [per_halaman, (halaman - 1) * per_halaman]
        return db.execute(sql, params).fetchall(), total


# --- FITUR HAPUS & PULIHKAN HISTORY ---

def hapus_item(item_id):
    waktu = datetime.now().isoformat(timespec="seconds")
    with get_db() as db:
        row = db.execute("SELECT tipe FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return
        if row["tipe"] == "post":
            db.execute(
                "UPDATE items SET dihapus_pada = ? WHERE (id = ? OR post_id = ?) AND dihapus_pada IS NULL",
                (waktu, item_id, item_id),
            )
        else:
            db.execute(
                "UPDATE items SET dihapus_pada = ? WHERE id = ? AND dihapus_pada IS NULL",
                (waktu, item_id),
            )


def hapus_semua():
    waktu = datetime.now().isoformat(timespec="seconds")
    with get_db() as db:
        db.execute("UPDATE items SET dihapus_pada = ? WHERE dihapus_pada IS NULL", (waktu,))


def daftar_terhapus(halaman=1, per_halaman=25):
    with get_db() as db:
        total = db.execute("SELECT COUNT(*) FROM items WHERE dihapus_pada IS NOT NULL").fetchone()[0]
        rows = db.execute(
            """
            SELECT * FROM items
            WHERE dihapus_pada IS NOT NULL
            ORDER BY dihapus_pada DESC, tanggal DESC
            LIMIT ? OFFSET ?
            """,
            (per_halaman, (halaman - 1) * per_halaman),
        ).fetchall()
        return rows, total


def pulihkan_item(item_id):
    with get_db() as db:
        row = db.execute("SELECT tipe, post_id FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return
        if row["tipe"] == "post":
            db.execute("UPDATE items SET dihapus_pada = NULL WHERE id = ? OR post_id = ?", (item_id, item_id))
        else:
            db.execute("UPDATE items SET dihapus_pada = NULL WHERE id = ?", (item_id,))


def pulihkan_semua():
    with get_db() as db:
        db.execute("UPDATE items SET dihapus_pada = NULL WHERE dihapus_pada IS NOT NULL")


def hapus_permanen(item_id):
    with get_db() as db:
        row = db.execute("SELECT tipe FROM items WHERE id = ?", (item_id,)).fetchone()
        if not row:
            return
        if row["tipe"] == "post":
            db.execute("DELETE FROM items WHERE id = ? OR post_id = ?", (item_id, item_id))
        else:
            db.execute("DELETE FROM items WHERE id = ?", (item_id,))


def kosongkan_history():
    with get_db() as db:
        db.execute("DELETE FROM items WHERE dihapus_pada IS NOT NULL")
