"""Flask entry point and business rules for the club publishing workflow."""

import os
from pathlib import Path
from uuid import uuid4
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from models import Activity, ActivityType, Payroll, PayrollItem, Post, PostMedia, User, db

NETWORKS = {"facebook", "instagram", "x", "linkedin", "tiktok"}
POST_STATUSES = {"nacrt", "poslata", "na_doradi", "odobrena", "odbijena", "objavljena"}
ACTIVITY_STATUSES = {"na_cekanju", "odobrena", "odbijena"}
MAX_MEDIA_COUNT = 5
MAX_MEDIA_BYTES = 25 * 1024 * 1024


# Priprema adresu MySQL baze iz podešavanja okruženja.
def mysql_url():
    """Build the URL safely even when a password contains special characters."""
    # Koristi potpunu adresu baze kada je podešena.
    if os.environ.get("DATABASE_URL"):
        url = make_url(os.environ["DATABASE_URL"])
        # Proverava da adresa vodi do MySQL baze.
        if url.get_backend_name() != "mysql":
            raise ValueError("DATABASE_URL mora koristiti MySQL.")
        return url.set(drivername="mysql+pymysql")
    return URL.create(
        "mysql+pymysql", username=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=os.environ.get("MYSQL_DATABASE", "objave_db"),
        query={"charset": "utf8mb4"},
    )


# Proverava tip i veličinu svakog medijskog priloga.
def inspect_uploads():
    """Check file signatures and sizes before writing any media to disk."""
    uploads = []
    # Prolazi kroz zapise i obrađuje svaki izabrani element.
    for file in request.files.getlist("media"):
        # Preskače prazno polje za prilog.
        if not file or not file.filename:
            continue
        header = file.stream.read(16)
        file.stream.seek(0, os.SEEK_END)
        size = file.stream.tell()
        file.stream.seek(0)
        # Prepoznaje format slike ili videa po početnim bajtovima.
        if header.startswith(b"\xff\xd8\xff"):
            extension, mime = "jpg", "image/jpeg"
        # Prepoznaje format slike ili videa po početnim bajtovima.
        elif header.startswith(b"\x89PNG\r\n\x1a\n"):
            extension, mime = "png", "image/png"
        # Proverava WebP oznaku u zaglavlju.
        elif header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            extension, mime = "webp", "image/webp"
        # Proverava oznaku MP4 datoteke.
        elif header[4:8] == b"ftyp":
            extension, mime = "mp4", "video/mp4"
        # Prepoznaje format slike ili videa po početnim bajtovima.
        elif header.startswith(b"\x1a\x45\xdf\xa3"):
            extension, mime = "webm", "video/webm"
        # Nastavlja obradu prema ishodu prethodnog bloka.
        else:
            raise ValueError("Dozvoljeni su JPEG, PNG, WebP, MP4 i WebM fajlovi.")
        # Odbija prilog koji prelazi dozvoljenu veličinu.
        if size > MAX_MEDIA_BYTES:
            raise ValueError("Jedan fajl može imati najviše 25 MB.")
        name = secure_filename(file.filename)[:200] or f"medij.{extension}"
        uploads.append((file, name, extension, mime, size))
    return uploads


# Podešava Flask aplikaciju, bazu i rute.
def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key-change-before-deployment"),
        SQLALCHEMY_DATABASE_URI=mysql_url(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        MAX_CONTENT_LENGTH=64 * 1024 * 1024,
    )
    # Primeni dodatna podešavanja ako su prosleđena.
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)
    media_dir = Path(app.instance_path) / "media"
    db.init_app(app)


    # Prikazuje početnu stranicu.
    @app.get("/")
    def index():
        return render_template("landing.html")

    # Pravi tabele baze.
    @app.cli.command("init-db")
    def init_db():
        db.create_all()

    return app


app = create_app()
