import csv
import io
import os
import threading
from functools import wraps

from flask import (Flask, Response, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
import scraper

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ganti-kunci-rahasia-ini")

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
        w.writerow([r[k] for k in r.keys()])
    data = "\ufeff" + out.getvalue()
    return Response(data, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=data_hn.csv"})


def _jalankan(jumlah, kategori):
    status_scrape.update(berjalan=True, pesan="Scraping sedang berjalan...")
    try:
        n = scraper.main(jumlah, kategori)
        status_scrape["pesan"] = f"Selesai: {n} item tersimpan."
    except Exception as e:
        status_scrape["pesan"] = f"Gagal: {e}"
    finally:
        status_scrape["berjalan"] = False


@app.route("/scrape", methods=["POST"])
@wajib_login
def scrape():
    if status_scrape["berjalan"]:
        flash("Scraping masih berjalan, tunggu sampai selesai.")
        return redirect(url_for("dashboard"))
    jumlah = min(max(int(request.form.get("jumlah", 10) or 10), 1), 100)
    kategori = request.form.get("kategori", "top")
    if kategori not in scraper.KATEGORI:
        kategori = "top"
    threading.Thread(target=_jalankan, args=(jumlah, kategori), daemon=True).start()
    flash(f"Scraping {jumlah} post ({kategori}) dimulai. Muat ulang halaman beberapa saat lagi.")
    return redirect(url_for("dashboard"))


@app.route("/status")
@wajib_login
def status():
    return jsonify(status_scrape)


if __name__ == "__main__":
    db.init_db()
    app.run(debug=False, port=5000)