from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "video_site.db"
UPLOAD_FOLDER = BASE_DIR / "uploads"
ALLOWED_EXTENSIONS = {"mp4", "mov", "avi", "webm", "mkv"}

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key"
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 250 * 1024 * 1024  # 250MB


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_: Any) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            filename TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()
    db.close()


def current_user() -> sqlite3.Row | None:
    user_id = session.get("user_id")
    if not user_id:
        return None

    db = get_db()
    return db.execute("SELECT id, username FROM users WHERE id = ?", (user_id,)).fetchone()


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def home() -> str:
    db = get_db()
    videos = db.execute(
        """
        SELECT videos.id, videos.title, videos.filename, videos.created_at, users.username
        FROM videos
        INNER JOIN users ON videos.user_id = users.id
        ORDER BY videos.created_at DESC
        """
    ).fetchall()
    return render_template("index.html", user=current_user(), videos=videos)


@app.route("/register", methods=["GET", "POST"])
def register() -> str:
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("用户名和密码不能为空。", "error")
            return render_template("register.html")

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password)),
            )
            db.commit()
            flash("注册成功，请登录。", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("用户名已存在，请换一个。", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login() -> str:
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("登录成功。", "success")
            return redirect(url_for("home"))

        flash("用户名或密码错误。", "error")

    return render_template("login.html")


@app.route("/logout")
def logout() -> Any:
    session.clear()
    flash("你已退出登录。", "success")
    return redirect(url_for("home"))


@app.route("/upload", methods=["GET", "POST"])
def upload() -> Any:
    user = current_user()
    if not user:
        flash("请先登录再上传视频。", "error")
        return redirect(url_for("login"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        file = request.files.get("video")

        if not title:
            flash("视频标题不能为空。", "error")
            return render_template("upload.html", user=user)

        if not file or file.filename == "":
            flash("请选择要上传的视频文件。", "error")
            return render_template("upload.html", user=user)

        if not allowed_file(file.filename):
            flash("不支持的文件类型，仅支持 mp4/mov/avi/webm/mkv。", "error")
            return render_template("upload.html", user=user)

        filename = secure_filename(file.filename)
        destination = UPLOAD_FOLDER / filename

        counter = 1
        while destination.exists():
            stem = Path(filename).stem
            suffix = Path(filename).suffix
            destination = UPLOAD_FOLDER / f"{stem}_{counter}{suffix}"
            counter += 1

        file.save(destination)

        db = get_db()
        db.execute(
            "INSERT INTO videos (title, filename, user_id) VALUES (?, ?, ?)",
            (title, destination.name, user["id"]),
        )
        db.commit()

        flash("视频上传成功。", "success")
        return redirect(url_for("home"))

    return render_template("upload.html", user=user)


@app.route("/uploads/<path:filename>")
def uploaded_file(filename: str) -> Any:
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5001)
