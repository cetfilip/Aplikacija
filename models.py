"""Relacione tabele aplikacije. Ključevi su tekstualni identifikatori."""

from datetime import datetime
from uuid import uuid4

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, UniqueConstraint

db = SQLAlchemy()


# Generiše jedinstveni tekstualni identifikator.
def novi_id():
    return uuid4().hex


# Definiše primarni ključ tipa VARCHAR.
def primarni_kljuc(naziv):
    return db.Column(naziv, db.String(32), primary_key=True, default=novi_id)


# Definiše tekstualni strani ključ i vezu sa tabelom.
def strani_kljuc(naziv, tabela, *, nullable=False, ondelete="RESTRICT", index=False):
    return db.Column(naziv, db.String(32), db.ForeignKey(tabela, ondelete=ondelete),
                     nullable=nullable, index=index)


# Čuva naloge i korisničke uloge.
class User(db.Model):
    __tablename__ = "korisnik"

    id = primarni_kljuc("id_korisnika")
    first_name = db.Column("ime", db.String(50), nullable=False)
    last_name = db.Column("prezime", db.String(50), nullable=False)
    email = db.Column("email", db.String(120), unique=True, nullable=False)
    username = db.Column("korisnicko_ime", db.String(50), unique=True, nullable=False)
    password_hash = db.Column("lozinka_hash", db.String(255), nullable=False)
    role = db.Column(
        "uloga",
        db.Enum("clan", "menadzer", "administrator", name="uloga_korisnika", validate_strings=True),
        nullable=False, default="clan", server_default="clan", index=True
    )
    active = db.Column("aktivan", db.Boolean, nullable=False, default=True)

    __table_args__ = (CheckConstraint("uloga IN ('administrator','menadzer','clan')", name="ck_uloga"),)

    # Spaja ime i prezime korisnika.
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"


# Čuva sadržaj i status objave.
class Post(db.Model):
    __tablename__ = "objava"

    id = primarni_kljuc("id_objave")
    member_id = strani_kljuc("id_clana", "korisnik.id_korisnika", index=True)
    title = db.Column("naslov", db.String(200), nullable=False)
    text = db.Column("tekst", db.Text, nullable=False)
    network = db.Column("mreza", db.String(20), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="nacrt", index=True)
    manager_id = strani_kljuc("id_menadzera", "korisnik.id_korisnika", nullable=True)
    comment = db.Column("komentar", db.Text)
    created_at = db.Column("datum_kreiranja", db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    member = db.relationship("User", foreign_keys=[member_id])
    manager = db.relationship("User", foreign_keys=[manager_id])
    media = db.relationship("PostMedia", back_populates="post", cascade="all, delete-orphan", order_by="PostMedia.id")

    __table_args__ = (
        CheckConstraint("mreza IN ('facebook','instagram','x','linkedin','tiktok')", name="ck_mreza"),
        CheckConstraint("status IN ('nacrt','poslata','na_doradi','odobrena','odbijena')", name="ck_status_objave"),
    )


# Povezuje medijski prilog sa objavom.
class PostMedia(db.Model):
    __tablename__ = "medij_objave"

    id = primarni_kljuc("id_medija")
    post_id = strani_kljuc("id_objave", "objava.id_objave", ondelete="CASCADE", index=True)
    storage_name = db.Column("naziv_skladista", db.String(80), nullable=False, unique=True)
    original_name = db.Column("izvorni_naziv", db.String(200), nullable=False)
    mime_type = db.Column("mime_tip", db.String(40), nullable=False)
    size_bytes = db.Column("velicina_bajtova", db.BigInteger, nullable=False)
    post = db.relationship("Post", back_populates="media")


# Čuva vrstu aktivnosti i cenu od datuma važenja.
class ActivityType(db.Model):
    __tablename__ = "tip_aktivnosti"

    id = primarni_kljuc("id_tipa")
    name = db.Column("naziv", db.String(100), nullable=False)
    amount = db.Column("iznos", db.Numeric(10, 2), nullable=False)
    valid_from = db.Column("vazi_od", db.Date, nullable=False)

    __table_args__ = (
        UniqueConstraint("naziv", "vazi_od", name="uq_naziv_vazenje"),
        CheckConstraint("iznos >= 0", name="ck_iznos"),
    )


# Evidentira naknadu za pojedinačni prilog prihvaćene objave.
class Activity(db.Model):
    __tablename__ = "aktivnost"

    id = primarni_kljuc("id_aktivnosti")
    type_id = strani_kljuc("id_tipa", "tip_aktivnosti.id_tipa")
    media_id = strani_kljuc("id_medija", "medij_objave.id_medija")
    activity_date = db.Column("datum", db.Date, nullable=False, index=True)
    activity_type = db.relationship("ActivityType")
    media = db.relationship("PostMedia")
    __table_args__ = (UniqueConstraint("id_medija", name="uq_aktivnost_medij"),)

    # Vraća objavu kojoj prilog pripada.
    @property
    def post(self):
        return self.media.post


# Predstavlja mesečni obračun jednog člana.
class Payroll(db.Model):
    __tablename__ = "obracun"

    id = primarni_kljuc("id_obracuna")
    member_id = strani_kljuc("id_clana", "korisnik.id_korisnika")
    month = db.Column("mesec", db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="nacrt")
    member = db.relationship("User")

    __table_args__ = (
        UniqueConstraint("id_clana", "mesec", name="uq_clan_mesec"),
        CheckConstraint("status IN ('nacrt','odobren','isplacen')", name="ck_status_obracuna"),
    )


# Povezuje obračun sa aktivnošću koja se plaća.
class PayrollItem(db.Model):
    __tablename__ = "stavka_obracuna"

    activity_id = db.Column("id_aktivnosti", db.String(32), db.ForeignKey("aktivnost.id_aktivnosti", ondelete="RESTRICT"), primary_key=True)
    payroll_id = strani_kljuc("id_obracuna", "obracun.id_obracuna", index=True)
    activity = db.relationship("Activity")
    payroll = db.relationship("Payroll", backref=db.backref("items", lazy="select"))
