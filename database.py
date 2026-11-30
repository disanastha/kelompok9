import sqlite3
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
                id          INTEGER PRIMARY KEY,
                tipe        TEXT NOT NULL,
                user_id     TEXT,
                judul       TEXT,
                teks        TEXT,
                url         TEXT,
                skor        INTEGER,
                tanggal     TEXT,
                parent_id   INTEGER,
                post_id     INTEGER,
                jml_komentar INTEGER,
                link_hn     TEXT,
                diambil_pada TEXT
            )
            """
        )
        db.execute("CREATE INDEX IF NOT EXISTS idx_tipe ON items(tipe)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_user ON items(user_id)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_post ON items(post_id)")


def simpan_banyak(rows):
    if not rows:
        return
    with get_db() as db:
        db.executemany(
            """
            INSERT OR REPLACE INTO items
            (id, tipe, user_id, judul, teks, url, skor, tanggal, parent_id,
             post_id, jml_komentar, link_hn, diambil_pada)
            VALUES (:id, :tipe, :user_id, :judul, :teks, :url, :skor, :tanggal,
                    :parent_id, :post_id, :jml_komentar, :link_hn, :diambil_pada)
            """,
            rows,
        )


def ringkasan():
    with get_db() as db:
        q = lambda sql: db.execute(sql).fetchone()[0]
        return {
            "total": q("SELECT COUNT(*) FROM items"),
            "post": q("SELECT COUNT(*) FROM items WHERE tipe='post'"),
            "komentar": q("SELECT COUNT(*) FROM items WHERE tipe='komentar'"),
            "user": q("SELECT COUNT(DISTINCT user_id) FROM items"),
            "terakhir": db.execute("SELECT MAX(diambil_pada) FROM items").fetchone()[0],
        }


def user_teraktif(limit=5):
    with get_db() as db:
        return db.execute(
            """SELECT user_id, COUNT(*) AS jumlah FROM items
               WHERE user_id IS NOT NULL GROUP BY user_id
               ORDER BY jumlah DESC LIMIT ?""",
            (limit,),
        ).fetchall()


def cari(q="", tipe="", user="", halaman=1, per_halaman=25, semua=False):
    where, params = ["1=1"], []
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