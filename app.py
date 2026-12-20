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

    # Dostavlja prijavljenog korisnika i današnji datum šablonima.
    @app.context_processor
    def inject_user():
        user = db.session.get(User, session.get("user_id")) if session.get("user_id") else None
        today = date.today()
        return {"current_user": user, "today": today.isoformat(), "max_month": today.strftime("%Y-%m")}


    # Preusmerava neprijavljenog korisnika na prijavu.
    def login_required(view):
        # Proverava pristup pre pozivanja rute.
        @wraps(view)
        def wrapped(*args, **kwargs):
            # Proverava da li je korisnik prijavljen.
            if not session.get("user_id"):
                flash("Prijavite se da biste nastavili.", "info")
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped


    # Proverava da korisnik ima dozvoljenu ulogu.
    def roles_required(*roles):
        # Dodaje proveru uloge funkciji rute.
        def decorate(view):
            # Proverava pristup pre pozivanja rute.
            @wraps(view)
            @login_required
            def wrapped(*args, **kwargs):
                user = db.session.get(User, session.get("user_id"))
                # Proverava da li nalog postoji i da li je aktivan.
                if not user or not user.active:
                    session.clear()
                    flash("Nalog nije aktivan.", "error")
                    return redirect(url_for("login"))
                # Odbija pristup kada uloga nema dozvolu.
                if user.role not in roles:
                    abort(403)
                return view(*args, **kwargs)
            return wrapped
        return decorate


    # Učitava aktivnog korisnika iz sesije.
    def signed_in_user():
        user = db.session.get(User, session.get("user_id"))
        # Proverava da li nalog postoji i da li je aktivan.
        if not user or not user.active:
            session.clear()
            return None
        return user


    # Prikazuje pregled objava i aktivnosti prijavljenog korisnika.
    @app.get("/")
    def index():
        # Proverava da li je korisnik prijavljen.
        if not session.get("user_id"):
            return render_template("landing.html")
        user = signed_in_user()
        # Preusmerava korisnika ako nalog nije dostupan.
        if not user:
            return redirect(url_for("login"))
        query = Post.query
        # Ograničava pregled na podatke člana.
        if user.role == "clan":
            query = query.filter_by(member_id=user.id)
        posts = query.order_by(Post.created_at.desc()).limit(30).all()
        # Ograničava pregled na podatke člana.
        if user.role == "clan":
            activities = Activity.query.filter_by(member_id=user.id).order_by(Activity.activity_date.desc()).limit(10).all()
        # Nastavlja obradu prema ishodu prethodnog bloka.
        else:
            activities = Activity.query.order_by(Activity.activity_date.desc()).limit(10).all()
        # Broji prikazane objave i aktivnosti u Pythonu.
        return render_template("dashboard.html", posts=posts, activities=activities,
                               broj_objava=len(posts), broj_aktivnosti=len(activities))


    # Proverava podatke za prijavu i postavlja sesiju.
    @app.route("/prijava", methods=["GET", "POST"])
    def login():
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = User.query.filter_by(username=username).first()
            # Proverava nalog, aktivnost i lozinku pri prijavi.
            if user and user.active and check_password_hash(user.password_hash, password):
                session.clear()
                session["user_id"] = user.id
                flash(f"Dobro došli, {user.first_name}.", "success")
                return redirect(url_for("index"))
            flash("Korisničko ime ili lozinka nisu ispravni.", "error")
        return render_template("login.html")


    # Završava korisničku sesiju.
    @app.post("/odjava")
    def logout():
        session.clear()
        flash("Uspešno ste se odjavili.", "info")
        return redirect(url_for("index"))


    # Proverava podatke i pravi nalog člana.
    @app.route("/registracija", methods=["GET", "POST"])
    def register():
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            values = {key: request.form.get(key, "").strip() for key in ("first_name", "last_name", "email", "username")}
            password = request.form.get("password", "")
            # Proverava obavezna polja i dužinu lozinke.
            if not all(values.values()) or len(password) < 8:
                flash("Popunite sva polja. Lozinka mora imati najmanje 8 znakova.", "error")
            # Proverava uslov za nastavak obrade u ovom delu programa.
            elif "@" not in values["email"] or len(values["username"]) > 50:
                flash("Proverite format imejla i korisničkog imena.", "error")
            # Nastavlja obradu prema ishodu prethodnog bloka.
            else:
                user = User(**values, password_hash=generate_password_hash(password), role="clan")
                db.session.add(user)
                # Izvršava obradu uz hvatanje grešaka.
                try:
                    db.session.commit()
                    flash("Nalog je napravljen. Sada se možete prijaviti.", "success")
                    return redirect(url_for("login"))
                # Obrađuje grešku i sprečava prekid aplikacije.
                except IntegrityError:
                    db.session.rollback()
                    flash("Imejl ili korisničko ime već postoji.", "error")
        return render_template("register.html")


    # Pravi tabele koje nedostaju u bazi.
    @app.cli.command("init-db")
    def init_db():
        """Create empty tables. Run once when setting up a local copy."""
        db.create_all()
        print("Tabele su napravljene.")


    return app


app = create_app()
