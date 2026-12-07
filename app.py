import csv
import io
import os
from functools import wraps

from flask import (Flask, Response, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import scraper

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-kunci-rahasia-ini")
db.init_db()

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_HASH = generate_password_hash(os.environ.get("ADMIN_PASS", "kelompok9"))

status_scrape = {"berjalan": False, "pesan": "Belum pernah dijalankan"}


def wajib_login(fn):
    @wraps(fn)
    def bungkus(*a, **kw):
        if not session.get("login"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return bungkus


@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("login"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        if (request.form.get("username") == ADMIN_USER
                and check_password_hash(ADMIN_HASH, request.form.get("password", ""))):
            session["login"] = True
            return redirect(url_for("dashboard"))
        flash("Username atau password salah.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@wajib_login
def dashboard():
    q = request.args.get("q", "").strip()
    tipe = request.args.get("tipe", "")
    user = request.args.get("user", "").strip()
    halaman = max(int(request.args.get("hal", 1) or 1), 1)
    per = 25
    rows, total = db.cari(q, tipe, user, halaman, per)
    jml_hal = max((total + per - 1) // per, 1)
    return render_template(
        "dashboard.html", rows=rows, total=total, ringkas=db.ringkasan(),
        teraktif=db.user_teraktif(), q=q, tipe=tipe, user=user,
        halaman=halaman, jml_hal=jml_hal, status=status_scrape)


@app.route("/export")
@wajib_login
def export():
    rows, _ = db.cari(request.args.get("q", ""), request.args.get("tipe", ""),
                      request.args.get("user", ""), semua=True)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "tipe", "user_id", "judul", "teks", "url", "skor", "tanggal",
                "parent_id", "post_id", "jml_komentar", "link_hn", "diambil_pada"])
    for r in rows:
        w.writerow([r[k] for k in r.keys() if k != "dihapus_pada"])
    data = "\ufeff" + out.getvalue()
    return Response(data, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=data_hn.csv"})


@app.route("/scrape", methods=["POST"])
@wajib_login
def scrape():
    if status_scrape["berjalan"]:
        flash("Scraping masih berjalan, tunggu sampai selesai.")
        return redirect(url_for("dashboard"))

    jumlah = min(max(int(request.form.get("jumlah", 10) or 10), 1), 30)
    kategori = request.form.get("kategori", "top")
    if kategori not in scraper.KATEGORI:
        kategori = "top"

    status_scrape.update(berjalan=True, pesan="Scraping sedang berjalan...")
    try:
        n = scraper.main(jumlah=jumlah, kategori=kategori, perbarui_lama=3)
        pesan = f"Selesai: {jumlah} post baru + 3 update lama ({n} total item diproses)."
        status_scrape["pesan"] = pesan
        flash(pesan)
    except Exception as e:
        pesan = f"Gagal scraping: {e}"
        status_scrape["pesan"] = pesan
        flash(pesan)
    finally:
        status_scrape["berjalan"] = False

    return redirect(url_for("dashboard"))


# --- RUTE HISTORY TERHAPUS & PULIHKAN ---

@app.route("/hapus/<int:item_id>", methods=["POST"])
@wajib_login
def hapus(item_id):
    db.hapus_item(item_id)
    flash(f"Item #{item_id} dipindahkan ke riwayat terhapus.")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/hapus-semua", methods=["POST"])
@wajib_login
def hapus_semua():
    db.hapus_semua()
    flash("Semua data dipindahkan ke riwayat terhapus.")
    return redirect(url_for("dashboard"))


@app.route("/history")
@wajib_login
def history():
    halaman = max(int(request.args.get("hal", 1) or 1), 1)
    per = 25
    rows, total = db.daftar_terhapus(halaman, per)
    jml_hal = max((total + per - 1) // per, 1)
    return render_template("history.html", rows=rows, total=total,
                           halaman=halaman, jml_hal=jml_hal)


@app.route("/pulihkan/<int:item_id>", methods=["POST"])
@wajib_login
def pulihkan(item_id):
    db.pulihkan_item(item_id)
    flash(f"Item #{item_id} berhasil dipulihkan ke dashboard.")
    return redirect(url_for("history"))


@app.route("/pulihkan-semua", methods=["POST"])
@wajib_login
def pulihkan_semua():
    db.pulihkan_semua()
    flash("Semua data berhasil dipulihkan ke dashboard.")
    return redirect(url_for("history"))


@app.route("/hapus-permanen/<int:item_id>", methods=["POST"])
@wajib_login
def hapus_permanen(item_id):
    db.hapus_permanen(item_id)
    flash(f"Item #{item_id} dihapus permanen.")
    return redirect(url_for("history"))


@app.route("/kosongkan-history", methods=["POST"])
@wajib_login
def kosongkan_history():
    db.kosongkan_history()
    flash("Semua riwayat terhapus dikosongkan permanen.")
    return redirect(url_for("history"))


@app.route("/status")
@wajib_login
def status():
    return jsonify(status_scrape)


if __name__ == "__main__":
    app.run(debug=False, port=5000)
