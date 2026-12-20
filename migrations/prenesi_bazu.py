"""Prenos podataka iz prethodne verzije aplikacije u praznu novu MySQL bazu."""

import os
from uuid import uuid4

from sqlalchemy import MetaData, create_engine, inspect, select
from sqlalchemy.engine import make_url



# Stari naziv tabele, novi naziv primarnog ključa i parovi kolona.
KOLONE = {
    "korisnik": ("id_korisnika", {
        "ime": "first_name", "prezime": "last_name", "email": "email",
        "korisnicko_ime": "username", "lozinka_hash": "password_hash",
        "uloga": "role", "aktivan": "active",
    }),
    "objava": ("id_objave", {
        "naslov": "title", "tekst": "text", "mreza": "network",
        "status": "status", "datum_kreiranja": "created_at",
    }),
    "medij_objave": ("id_medija", {
        "naziv_skladista": "storage_name", "izvorni_naziv": "original_name",
        "mime_tip": "mime_type", "velicina_bajtova": "size_bytes",
    }),
    "tip_aktivnosti": ("id_tipa", {"naziv": "name", "iznos": "amount", "vazi_od": "valid_from"}),
    "aktivnost": ("id_aktivnosti", {"datum": "activity_date", "status": "status"}),
    "obracun": ("id_obracuna", {"mesec": "month", "status": "status"}),
}

VEZE = {
    "objava": {"id_clana": ("member_id", "korisnik"), "id_menadzera": ("manager_id", "korisnik")},
    "medij_objave": {"id_objave": ("post_id", "objava")},
    "aktivnost": {"id_clana": ("member_id", "korisnik"), "id_tipa": ("type_id", "tip_aktivnosti"),
                  "id_objave": ("post_id", "objava")},
    "obracun": {"id_clana": ("member_id", "korisnik")},
}


# Prenosi podatke i veze u novu MySQL šemu.
def prenesi():
    izvor_url = make_url(os.environ["IZVORNA_BAZA_URL"])
    cilj_url = make_url(os.environ["CILJNA_BAZA_URL"])
    # Proverava da adresa vodi do MySQL baze.
    if izvor_url.get_backend_name() != "mysql" or cilj_url.get_backend_name() != "mysql":
        raise ValueError("Obe adrese moraju koristiti MySQL.")
    # Sprečava prenos u istu bazu.
    if not izvor_url.database or izvor_url.database == cilj_url.database:
        raise ValueError("Izvorna i ciljna baza moraju imati različite nazive.")
    izvor = create_engine(izvor_url.set(drivername="mysql+pymysql"))
    cilj = create_engine(cilj_url.set(drivername="mysql+pymysql"))
    # Izvršava obradu uz hvatanje grešaka.
    try:
        stare = MetaData()
        stare.reflect(bind=izvor)
        obavezne = set(KOLONE) - {"medij_objave"} | {"stavka_obracuna"}
        # Proverava uslov za nastavak obrade u ovom delu programa.
        if not obavezne.issubset(stare.tables):
            raise ValueError("Izvor nema sve tabele prethodne verzije aplikacije.")
        # Otvara vezu ili resurs za trajanje ove obrade.
        with izvor.connect() as veza, cilj.begin() as odrediste:
            nove = MetaData()
            nove.reflect(bind=odrediste)
            potrebne = set(KOLONE) | {"stavka_obracuna"}
            # Proverava uslov za nastavak obrade u ovom delu programa.
            if not potrebne.issubset(nove.tables):
                raise ValueError("Prvo uvezite novu SQL šemu u ciljnu bazu.")
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for naziv in potrebne:
                # Proverava uslov za nastavak obrade u ovom delu programa.
                if odrediste.execute(select(nove.tables[naziv]).limit(1)).first():
                    raise ValueError("Ciljna baza mora biti prazna.")
            mapirani = {}
            statusi = []
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for naziv, (novi_pk, polja) in KOLONE.items():
                mapirani[naziv] = {}
                # Proverava uslov za nastavak obrade u ovom delu programa.
                if naziv not in stare.tables:
                    continue
                # Prolazi kroz zapise i obrađuje svaki izabrani element.
                for red in veza.execute(select(stare.tables[naziv])).mappings():
                    novi = uuid4().hex
                    mapirani[naziv][red["id"]] = novi
                    zapis = {novi_pk: novi, **{novo: red[staro] for novo, staro in polja.items()}}
                    # Prolazi kroz zapise i obrađuje svaki izabrani element.
                    for novo, (staro, tabela) in VEZE.get(naziv, {}).items():
                        vrednost = red[staro]
                        zapis[novo] = None if vrednost is None else mapirani[tabela][vrednost]
                    # Proverava uslov za nastavak obrade u ovom delu programa.
                    if naziv == "obracun":
                        statusi.append((novi, zapis["status"]))
                        zapis["status"] = "nacrt"
                    odrediste.execute(nove.tables[naziv].insert().values(**zapis))
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for red in veza.execute(select(stare.tables["stavka_obracuna"])).mappings():
                odrediste.execute(nove.tables["stavka_obracuna"].insert().values(
                    id_aktivnosti=mapirani["aktivnost"][red["activity_id"]],
                    id_obracuna=mapirani["obracun"][red["payroll_id"]],
                ))
            obracuni = nove.tables["obracun"]
            # Prolazi kroz zapise i obrađuje svaki izabrani element.
            for identifikator, status in statusi:
                # Proverava uslov za nastavak obrade u ovom delu programa.
                if status in ("odobren", "isplacen"):
                    odrediste.execute(obracuni.update().where(obracuni.c.id_obracuna == identifikator).values(status="odobren"))
                # Proverava uslov za nastavak obrade u ovom delu programa.
                if status == "isplacen":
                    odrediste.execute(obracuni.update().where(obracuni.c.id_obracuna == identifikator).values(status="isplacen"))
        print("Prenos je završen. Izvorna baza je sačuvana.")
    # Završava obradu i oslobađa resurse.
    finally:
        izvor.dispose()
        cilj.dispose()


# Proverava uslov za nastavak obrade u ovom delu programa.
if __name__ == "__main__":
    prenesi()
