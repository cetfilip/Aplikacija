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

    # Prikazuje poruku kada slanje premaši dozvoljenu veličinu.
    @app.errorhandler(413)
    def upload_too_large(error):
        return render_template("upload_error.html"), 413

    # Uklanja datoteke priloga sa diska.
    def remove_files(names):
        # Prolazi kroz zapise i obrađuje svaki izabrani element.
        for name in names:
            # Izvršava obradu uz hvatanje grešaka.
            try:
                (media_dir / name).unlink(missing_ok=True)
            # Obrađuje grešku i sprečava prekid aplikacije.
            except OSError:
                app.logger.exception("Nije moguće ukloniti medij %s", name)

    # Čuva objavu i priloge i uklanja datoteke ako čuvanje ne uspe.
    def save_post(post, uploads, removed_media=()):
        """Commit post and media metadata together; clean files on failure."""
        written = []
        removed_names = [item.storage_name for item in removed_media]
        # Izvršava obradu uz hvatanje grešaka.
        try:
            db.session.add(post)
            db.session.flush()
            # Priprema folder kada postoje novi prilozi.
            if uploads:
                media_dir.mkdir(parents=True, exist_ok=True)
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for file, name, extension, mime, size in uploads:
                stored = f"{uuid4().hex}.{extension}"
                written.append(stored)
                file.save(str(media_dir / stored))
                db.session.add(PostMedia(post_id=post.id, storage_name=stored,
                                         original_name=name, mime_type=mime, size_bytes=size))
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for item in removed_media:
                db.session.delete(item)
            db.session.commit()
        # Obrađuje grešku i sprečava prekid aplikacije.
        except (OSError, SQLAlchemyError):
            db.session.rollback()
            remove_files(written)
            app.logger.exception("Čuvanje objave nije uspelo")
            flash("Objava nije sačuvana. Pokušajte ponovo.", "error")
            return False
        remove_files(removed_names)
        return True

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

    # Prima novu objavu i njene priloge.
    @app.route("/objave/nova", methods=["GET", "POST"])
    @roles_required("clan")
    def new_post():
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            text = request.form.get("text", "").strip()
            network = request.form.get("network", "")
            # Proverava naslov, tekst i izabranu društvenu mrežu.
            if not title or len(title) > 200 or not text or network not in NETWORKS:
                flash("Unesite naslov (do 200 znakova), tekst i ispravnu društvenu mrežu.", "error")
            # Nastavlja obradu prema ishodu prethodnog bloka.
            else:
                # Izvršava obradu uz hvatanje grešaka.
                try:
                    uploads = inspect_uploads()
                    # Proverava ograničenje broja medijskih priloga.
                    if len(uploads) > MAX_MEDIA_COUNT:
                        raise ValueError("Objava može imati najviše 5 medijskih priloga.")
                # Obrađuje grešku i sprečava prekid aplikacije.
                except ValueError as error:
                    flash(str(error), "error")
                # Nastavlja obradu prema ishodu prethodnog bloka.
                else:
                    post = Post(member_id=session["user_id"], title=title, text=text, network=network, status="poslata")
                    # Preusmerava korisnika nakon uspešnog čuvanja objave.
                    if save_post(post, uploads):
                        flash("Objava je poslata menadžeru na pregled.", "success")
                        return redirect(url_for("index"))
        return render_template("post_form.html", post=None)

    # Omogućava autoru da doradi vraćenu objavu.
    @app.route("/objave/<post_id>/izmena", methods=["GET", "POST"])
    @roles_required("clan")
    def edit_post(post_id):
        post = db.get_or_404(Post, post_id)
        # Proverava da li objava čeka odluku.
        if post.member_id != session["user_id"] or post.status not in {"nacrt", "na_doradi"}:
            abort(403)
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            text = request.form.get("text", "").strip()
            network = request.form.get("network", "")
            # Proverava naslov, tekst i izabranu društvenu mrežu.
            if not title or len(title) > 200 or not text or network not in NETWORKS:
                flash("Proverite naslov, tekst i izabranu društvenu mrežu.", "error")
            # Nastavlja obradu prema ishodu prethodnog bloka.
            else:
                # Izvršava obradu uz hvatanje grešaka.
                try:
                    uploads = inspect_uploads()
                    remove_ids = set(request.form.getlist("remove_media"))
                    removed = [item for item in post.media if item.id in remove_ids]
                    # Proverava da izabrani prilozi pripadaju objavi.
                    if len(removed) != len(remove_ids):
                        raise ValueError("Izabran je nevažeći medijski prilog.")
                    # Proverava ograničenje broja medijskih priloga.
                    if len(post.media) - len(removed) + len(uploads) > MAX_MEDIA_COUNT:
                        raise ValueError("Objava može imati najviše 5 medijskih priloga.")
                # Obrađuje grešku i sprečava prekid aplikacije.
                except (ValueError, TypeError) as error:
                    message = str(error)
                    # Zamenjuje tehničku grešku razumljivom porukom.
                    if "invalid literal" in message or not message:
                        message = "Proverite medijske priloge."
                    flash(message, "error")
                # Nastavlja obradu prema ishodu prethodnog bloka.
                else:
                    post.title, post.text, post.network = title, text, network
                    post.status, post.comment = "poslata", None
                    # Preusmerava korisnika nakon uspešnog čuvanja objave.
                    if save_post(post, uploads, removed):
                        flash("Izmenjena objava je ponovo poslata na pregled.", "success")
                        return redirect(url_for("index"))
        return render_template("post_form.html", post=post)

    # Briše dozvoljenu objavu i njene priloge.
    @app.post("/objave/<post_id>/obrisi")
    @roles_required("clan")
    def delete_post(post_id):
        post = db.get_or_404(Post, post_id)
        # Proverava da li objava čeka odluku.
        if post.member_id != session["user_id"] or post.status not in {"nacrt", "na_doradi", "odbijena"}:
            abort(403)
        # Proverava da objava nema povezane aktivnosti pre brisanja.
        if Activity.query.filter_by(post_id=post.id).first():
            flash("Objava povezana sa evidencijom rada ne može da se obriše.", "error")
        # Nastavlja obradu prema ishodu prethodnog bloka.
        else:
            names = [item.storage_name for item in post.media]
            db.session.delete(post)
            db.session.commit()
            remove_files(names)
            flash("Objava je obrisana.", "success")
        return redirect(url_for("index"))

    # Beleži da je autor objavio odobrenu objavu.
    @app.post("/objave/<post_id>/objavljena")
    @roles_required("clan")
    def mark_published(post_id):
        post = db.get_or_404(Post, post_id)
        # Proverava vlasništvo nad objavom.
        if post.member_id != session["user_id"] or post.status != "odobrena":
            abort(403)
        post.status = "objavljena"
        db.session.commit()
        flash("Objava je označena kao objavljena na mreži.", "success")
        return redirect(url_for("view_post", post_id=post.id))

    # Prikazuje prilog korisniku sa pravom pristupa.
    @app.get("/mediji/<media_id>")
    @roles_required("clan", "menadzer", "administrator")
    def post_media(media_id):
        item = db.get_or_404(PostMedia, media_id)
        user = signed_in_user()
        # Sprečava člana da pristupi tuđoj objavi ili prilogu.
        if user.role == "clan" and item.post.member_id != user.id:
            abort(403)
        response = send_from_directory(media_dir, item.storage_name, mimetype=item.mime_type, conditional=True)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "private, no-store"
        return response

    # Prikazuje objavu nakon provere pristupa.
    @app.get("/objave/<post_id>")
    @login_required
    def view_post(post_id):
        post = db.get_or_404(Post, post_id)
        user = signed_in_user()
        # Preusmerava korisnika ako nalog nije dostupan.
        if not user:
            return redirect(url_for("login"))
        # Sprečava člana da pristupi tuđoj objavi ili prilogu.
        if user.role == "clan" and post.member_id != user.id:
            abort(403)
        return render_template("post_detail.html", post=post)

    # Prikazuje i filtrira objave za pregled.
    @app.get("/menadzer/objave")
    @roles_required("menadzer", "administrator")
    def manager_posts():
        status = request.args.get("status", "").strip()
        query = Post.query
        # Primenuje filter samo za poznat status.
        if status in POST_STATUSES:
            query = query.filter_by(status=status)
        return render_template("manager_posts.html", posts=query.order_by(Post.created_at.desc()).all(), selected_status=status, statuses=sorted(POST_STATUSES))

    # Čuva odluku menadžera o objavi.
    @app.route("/menadzer/objave/<post_id>", methods=["GET", "POST"])
    @roles_required("menadzer", "administrator")
    def review_post(post_id):
        post = db.get_or_404(Post, post_id)
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            decision = request.form.get("decision", "")
            comment = request.form.get("comment", "").strip()
            # Proverava da li objava čeka odluku.
            if post.status not in {"poslata", "na_doradi"}:
                flash("Ova objava trenutno ne čeka odluku.", "error")
            # Proverava da li je izabrana dozvoljena odluka.
            elif decision not in {"odobrena", "na_doradi", "odbijena"}:
                flash("Izaberite važeću odluku.", "error")
            # Zahteva komentar pri vraćanju ili odbijanju objave.
            elif decision in {"na_doradi", "odbijena"} and not comment:
                flash("Za doradu ili odbijanje unesite komentar.", "error")
            # Nastavlja obradu prema ishodu prethodnog bloka.
            else:
                post.status, post.comment, post.manager_id = decision, comment or None, session["user_id"]
                db.session.commit()
                flash("Odluka je sačuvana.", "success")
                return redirect(url_for("manager_posts"))
        return render_template("post_detail.html", post=post, reviewing=True)

    # Proverava datum, cenu i vezu aktivnosti sa objavom.
    @app.route("/aktivnosti/nova", methods=["GET", "POST"])
    @roles_required("clan")
    def new_activity():
        types = ActivityType.query.filter(ActivityType.valid_from <= date.today()).order_by(ActivityType.name).all()
        posts = Post.query.filter_by(member_id=session["user_id"], status="objavljena").order_by(Post.created_at.desc()).all()
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            # Izvršava obradu uz hvatanje grešaka.
            try:
                type_id = request.form.get("type_id", "").strip()
                activity_date = date.fromisoformat(request.form.get("activity_date", ""))
                type_row = db.session.get(ActivityType, type_id)
                post_id = request.form.get("post_id") or None
                post = db.session.get(Post, post_id) if post_id else None
                # Proverava vrstu aktivnosti i dozvoljeni datum.
                if not type_row or type_row.valid_from > activity_date or activity_date > date.today():
                    raise ValueError("Izaberite važeći tip aktivnosti i datum koji nije u budućnosti.")
                effective_type = ActivityType.query.filter_by(name=type_row.name).filter(
                    ActivityType.valid_from <= activity_date
                ).order_by(ActivityType.valid_from.desc()).first()
                # Proverava da je cena važila na datum aktivnosti.
                if not effective_type or effective_type.id != type_row.id:
                    raise ValueError("Za izabrani datum izaberite cenu koja je tada važila.")
                # Proverava vlasništvo i status povezane objave.
                if post_id and (not post or post.member_id != session["user_id"] or post.status != "objavljena"):
                    raise ValueError("Povezana objava mora biti vaša i objavljena.")
                duplicate_query = Activity.query.filter_by(
                    member_id=session["user_id"], type_id=type_id, activity_date=activity_date
                )
                duplicate_query = duplicate_query.filter(Activity.post_id.is_(None)) if not post else duplicate_query.filter_by(post_id=post.id)
                # Sprečava ponovno evidentiranje iste aktivnosti.
                if duplicate_query.first():
                    raise ValueError("Ista aktivnost je već evidentirana za ovaj datum.")
                db.session.add(Activity(member_id=session["user_id"], type_id=type_id, post_id=post.id if post else None, activity_date=activity_date))
                db.session.commit()
                flash("Aktivnost je evidentirana i čeka potvrdu menadžera.", "success")
                return redirect(url_for("index"))
            # Obrađuje grešku i sprečava prekid aplikacije.
            except (ValueError, TypeError) as error:
                message = str(error)
                # Zamenjuje tehničku grešku razumljivom porukom.
                if not message or "Invalid isoformat string" in message or "invalid literal" in message:
                    message = "Proverite datum i tip aktivnosti."
                flash(message, "error")
        return render_template("activity_form.html", types=types, posts=posts)

    # Prikazuje aktivnosti koje tim evidentira.
    @app.get("/menadzer/aktivnosti")
    @roles_required("menadzer", "administrator")
    def manager_activities():
        activities = Activity.query.order_by(Activity.activity_date.desc()).all()
        return render_template("manager_activities.html", activities=activities)

    # Čuva odluku o potvrdi ili odbijanju aktivnosti.
    @app.post("/menadzer/aktivnosti/<activity_id>")
    @roles_required("menadzer", "administrator")
    def review_activity(activity_id):
        activity = db.get_or_404(Activity, activity_id)
        decision = request.form.get("decision", "")
        # Proverava da aktivnost još čeka odluku.
        if activity.status != "na_cekanju" or decision not in {"odobrena", "odbijena"}:
            flash("Aktivnost je već pregledana ili odluka nije ispravna.", "error")
        # Proverava da li je aktivnost već u obračunu.
        elif PayrollItem.query.filter_by(activity_id=activity.id).first():
            flash("Aktivnost već pripada obračunu i ne može se menjati.", "error")
        # Nastavlja obradu prema ishodu prethodnog bloka.
        else:
            activity.status = decision
            db.session.commit()
            flash("Odluka o aktivnosti je sačuvana.", "success")
        return redirect(url_for("manager_activities"))

    # Učitava naknade stavki i sabira ih u Pythonu.
    # Sabira naknade stavki obračuna u Pythonu.
    def payroll_total(payroll_id):
        iznosi = db.session.query(ActivityType.amount).join(
            Activity, Activity.type_id == ActivityType.id
        ).join(PayrollItem, PayrollItem.activity_id == Activity.id).filter(
            PayrollItem.payroll_id == payroll_id
        ).all()
        return sum((iznos for (iznos,) in iznosi), Decimal("0.00"))

    # Prikazuje obračune koje administrator može da pregleda.
    # Prikazuje obračune i računa ukupne naknade po članu.
    @app.get("/obracuni")
    @roles_required("administrator")
    def payroll_list():
        pay_rows = Payroll.query.order_by(Payroll.month.desc(), Payroll.id.desc()).all()
        # Učitava pojedinačne naknade za sve obračune.
        stavke = db.session.query(PayrollItem.payroll_id, ActivityType.amount).join(
            Activity, Activity.id == PayrollItem.activity_id
        ).join(ActivityType, ActivityType.id == Activity.type_id).all()
        # Sabira naknade po obračunu u Pythonu.
        totals = {row.id: Decimal("0.00") for row in pay_rows}
        # Priprema broj stavki za svaki obračun.
        broj_stavki = {row.id: 0 for row in pay_rows}
        # Prolazi kroz zapise i obrađuje svaki izabrani element.
        for payroll_id, iznos in stavke:
            totals[payroll_id] += iznos
            # Uvećava broj aktivnosti koje pripadaju obračunu.
            broj_stavki[payroll_id] += 1
        return render_template("payroll_list.html", pay_rows=pay_rows, totals=totals, broj_stavki=broj_stavki)

    # Administratoru omogućava da napravi obračun od odobrenih aktivnosti.
    @app.route("/obracuni/novi", methods=["GET", "POST"])
    @roles_required("administrator")
    def new_payroll():
        members = User.query.filter_by(role="clan", active=True).order_by(User.last_name, User.first_name).all()
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            # Izvršava obradu uz hvatanje grešaka.
            try:
                member_id = request.form.get("member_id", "").strip()
                month_text = request.form.get("month", "")
                month = date.fromisoformat(month_text + "-01") if len(month_text) == 7 else date.fromisoformat(month_text)
                member = db.session.get(User, member_id)
                first_day = month.replace(day=1)
                # Proverava da je izabrani korisnik aktivan član.
                if not member or member.role != "clan" or not member.active:
                    raise ValueError("Izaberite aktivnog člana.")
                # Proverava da je mesec dozvoljen i da datum označava prvi dan.
                if month.day != 1 or month > date.today().replace(day=1):
                    raise ValueError("Izaberite prvi dan ovog ili prethodnog meseca.")
                # Sprečava drugi obračun za istog člana i mesec.
                if Payroll.query.filter_by(member_id=member_id, month=first_day).first():
                    raise ValueError("Obračun za ovog člana i mesec već postoji.")
                payroll = Payroll(member_id=member_id, month=first_day, status="nacrt")
                db.session.add(payroll)
                db.session.flush()
                already_assigned = db.session.query(PayrollItem.activity_id)
                eligible = Activity.query.filter_by(member_id=member_id, status="odobrena").filter(
                    Activity.activity_date >= first_day,
                    Activity.activity_date < (first_day.replace(day=28) + timedelta(days=4)).replace(day=1),
                    ~Activity.id.in_(already_assigned),
                ).all()
                # Odbija prazan obračun kako bi se kasnije mogao napraviti za isti mesec.
                # Sprečava obračun bez odobrenih aktivnosti.
                if not eligible:
                    raise ValueError("Nema novih odobrenih aktivnosti za izabrani mesec.")
                # Povezuje odobrene aktivnosti sa novim obračunom.
                # Prolazi kroz zapise i obrađuje svaki izabrani element.
                for activity in eligible:
                    db.session.add(PayrollItem(activity_id=activity.id, payroll_id=payroll.id))
                db.session.commit()
                flash(f"Nacrt obračuna je napravljen za {len(eligible)} aktivnosti. Iznos se računa iz stavki.", "success")
                return redirect(url_for("payroll_detail", payroll_id=payroll.id))
            # Obrađuje grešku i sprečava prekid aplikacije.
            except (ValueError, TypeError) as error:
                db.session.rollback()
                message = str(error)
                # Zamenjuje tehničku grešku razumljivom porukom.
                if not message or "Invalid isoformat string" in message or "invalid literal" in message:
                    message = "Proverite člana i izabrani mesec."
                flash(message, "error")
        return render_template("payroll_form.html", members=members)

    # Prikazuje stavke i izračunatu naknadu obračuna.
    @app.get("/obracuni/<payroll_id>")
    @roles_required("administrator")
    def payroll_detail(payroll_id):
        payroll = db.get_or_404(Payroll, payroll_id)
        total = payroll_total(payroll.id)
        return render_template("payroll_detail.html", payroll=payroll, total=total)

    # Proverava dozvoljeni prelaz statusa obračuna.
    @app.post("/obracuni/<payroll_id>/status")
    @roles_required("administrator")
    def update_payroll_status(payroll_id):
        payroll = db.get_or_404(Payroll, payroll_id)
        decision = request.form.get("status", "")
        allowed = {"nacrt": {"odobren"}, "odobren": {"isplacen"}, "isplacen": set()}
        # Proverava da li je izabrana dozvoljena odluka.
        if decision not in allowed.get(payroll.status, set()):
            flash("Dozvoljen redosled je nacrt → odobren → isplaćen.", "error")
        # Proverava da obračun ima stavke pre odobrenja.
        elif decision == "odobren" and not payroll.items:
            flash("Prazan obračun ne može biti odobren.", "error")
        # Nastavlja obradu prema ishodu prethodnog bloka.
        else:
            payroll.status = decision
            db.session.commit()
            flash("Status obračuna je ažuriran.", "success")
        return redirect(url_for("payroll_detail", payroll_id=payroll.id))

    # Dodaje i prikazuje vrste aktivnosti sa važećim cenama.
    @app.route("/administrator/tipovi-aktivnosti", methods=["GET", "POST"])
    @roles_required("administrator")
    def activity_types():
        # Obrađuje podatke poslate kroz formu.
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            valid_text = request.form.get("valid_from", "")
            amount_text = request.form.get("amount", "").strip().replace(",", ".")
            # Izvršava obradu uz hvatanje grešaka.
            try:
                amount = Decimal(amount_text)
                valid_from = date.fromisoformat(valid_text)
                # Proverava naziv vrste aktivnosti i iznos naknade.
                if not name or len(name) > 100 or amount < 0 or not amount.is_finite():
                    raise ValueError("Naziv mora biti popunjen, a naknada nenegativna.")
                db.session.add(ActivityType(name=name, amount=amount, valid_from=valid_from))
                db.session.commit()
                flash("Dodat je tip aktivnosti. Stara cena ostaje nepromenjena.", "success")
                return redirect(url_for("activity_types"))
            # Obrađuje grešku i sprečava prekid aplikacije.
            except (ValueError, InvalidOperation, TypeError) as error:
                db.session.rollback()
                flash(str(error) or "Unesite ispravnu naknadu i datum.", "error")
            # Obrađuje grešku i sprečava prekid aplikacije.
            except IntegrityError:
                db.session.rollback()
                flash("Tip sa istim nazivom već postoji od tog datuma.", "error")
        types = ActivityType.query.order_by(ActivityType.name, ActivityType.valid_from.desc()).all()
        return render_template("activity_types.html", types=types)

    # Pravi tabele koje nedostaju u bazi.
    @app.cli.command("init-db")
    def init_db():
        """Create empty tables. Run once when setting up a local copy."""
        db.create_all()
        print("Tabele su napravljene.")

    # Dodaje probne naloge i vrste aktivnosti u praznu bazu.
    @app.cli.command("seed-demo")
    def seed_demo():
        """Add clearly marked demo accounts and activity types to an empty database."""
        db.create_all()
        # Sprečava ponovno dodavanje probnih naloga.
        if User.query.first():
            print("Baza već sadrži korisnike; probni podaci nisu dodati.")
            return
        demo_users = [
            ("Ana", "Članović", "ana@example.test", "ana", "clan", "Clan2026!"),
            ("Milan", "Menadžerović", "milan@example.test", "menadzer", "menadzer", "Menadzer2026!"),
            ("Admin", "Primerić", "admin@example.test", "admin", "administrator", "Admin2026!"),
        ]
        # Prolazi kroz zapise i obrađuje svaki izabrani element.
        for first, last, email, username, role, password in demo_users:
            db.session.add(User(first_name=first, last_name=last, email=email, username=username, role=role, password_hash=generate_password_hash(password)))
        db.session.add_all([
            ActivityType(name="Kreiranje objave", amount=Decimal("1200.00"), valid_from=date(2026, 1, 1)),
            ActivityType(name="Priprema vizuala", amount=Decimal("800.00"), valid_from=date(2026, 1, 1)),
            ActivityType(name="Vođenje kampanje", amount=Decimal("2000.00"), valid_from=date(2026, 1, 1)),
        ])
        db.session.commit()
        print("Dodati su probni nalozi i tri tipa aktivnosti. Lozinke su navedene u README-u.")

    return app

app = create_app()
