# Klub komunikacije

Flask veb-aplikacija za slanje i pregled objava na društvenim mrežama, evidenciju rada članova i obračun mesečnih naknada. Namenjena je članovima tima, menadžerima i administratoru kluba.

## Šta aplikacija radi

- Član pravi nalog, sastavlja objavu, dodaje medijske priloge i šalje je menadžeru. Ako dobije zahtev za doradu, može izmeniti objavu, ukloniti ili dodati priloge i ponovo je poslati. Nacrt, vraćena ili odbijena objava može se obrisati dok nije povezana sa radnom aktivnošću.
- Menadžer pregleda sadržaj, odobrava ga, vraća na doradu uz komentar ili odbija uz komentar. Pregled može da filtrira po statusu.
- Član može ručno označiti odobrenu objavu kao objavljenu. Zatim evidentira aktivnost, po želji vezujući je za svoju objavljenu objavu. Menadžer potvrđuje ili odbija rad.
- Administrator pravi mesečni obračun od potvrđenih aktivnosti izabranog člana i meseca koje još nisu obračunate. Python sabira naknade stavki pomoću `Decimal` vrednosti.
- Administrator dodaje tipove aktivnosti i datume važenja naknada. Istorijska cena se ne prepravlja; promena cene se evidentira novim zapisom.

## Poslovni procesi i ER model

Izabrani obim obuhvata glavne procese iz dostavljenih dijagrama:

| Materijal | Realizacija | Tabele |
|---|---|---|
| Proces 1 — kreiranje i slanje objave | Forma za članove, medijski prilozi, status slanja, pregled i brisanje dozvoljenih objava | `korisnik`, `objava`, `medij_objave` |
| Proces 2 — pregled pristiglih objava | Lista i filter, odluka menadžera, komentar i zahtev za doradu | `objava`, `korisnik` |
| Proces 3 — evidencija rada i naknada | Unos aktivnosti, potvrda, kreiranje obračuna i izračun zbira iz stavki | `aktivnost`, `tip_aktivnosti`, `obracun`, `stavka_obracuna` |
| Proces 4 — nalozi i uloge | Registracija člana, prijava i ograničavanje funkcija prema ulozi | `korisnik` |

ER model je primenjen kroz potrebne entitete i veze. Primarni i strani ključevi koriste `VARCHAR(32)`. Aplikacija generiše identifikatore pomoću UUID vrednosti. Nazivi kolona u MySQL bazi su na srpskom, bez dijakritika. Strani ključevi štite povezane podatke. Zadržani su cenovnik aktivnosti i istorija važenja cena. Python računa ukupnu naknadu iz cena povezanih aktivnosti pri prikazu obračuna. Jedinstveno ograničenje sprečava dupli obračun člana za isti mesec, a primarni ključ stavke sprečava isplatu aktivnosti više puta.

Slike i video datoteke čuvaju se u `instance/media/`, a MySQL sadrži samo podatke o prilogu i vezu sa objavom. Dozvoljeni su JPEG, PNG, WebP, MP4 i WebM: do 5 priloga, 25 MB po fajlu i 64 MB po slanju. Prilozi su dostupni prijavljenom autoru, menadžeru i administratoru.

Direktno objavljivanje preko API-ja društvenih mreža, automatska obaveštenja i administratorski ekran za promenu uloga nisu deo ove verzije. Član se može registrovati, a početni menadžer i administrator dodaju se probnim podacima.

## Tehnologije

- Python i Flask: server, forme, pristup po ulogama i poslovna pravila.
- SQLAlchemy i Flask-SQLAlchemy: relacioni modeli, strane veze i upiti.
- Jinja2 i HTML: prikaz podataka i forme.
- MySQL 8.0.16+: baza `objave_db`, dostupna i iz phpMyAdmin-a. `objave.sql` sadrži šemu i zaštitu istorijskih cena i obračuna.
- PyMySQL: veza Flask aplikacije sa MySQL serverom.

## Pokretanje na Windows-u

Potrebni su Python 3.10 ili noviji i MySQL server. Ako koristite XAMPP, pokrenite MySQL i Apache, pa otvorite `http://localhost/phpmyadmin`.

1. U phpMyAdmin-u uvezite `objave.sql` preko kartice **Import**. Skripta pravi bazu `objave_db` i tabele. Koristite praznu bazu; postojeću bazu prvo sačuvajte. Ako želite da zadržite drugu bazu, promenite naziv u redovima `CREATE DATABASE` i `USE` u kopiji skripte, pa postavite `MYSQL_DATABASE` na taj naziv.
2. Ako već imate podatke iz prethodne verzije, napravite rezervnu kopiju i koristite novu praznu bazu. Postupak prenosa je opisan ispod.
3. Aplikacija podrazumevano koristi host `127.0.0.1`, port `3306`, korisnika `root`, praznu lozinku i bazu `objave_db`. Ako se vaši podaci razlikuju, podesite ih u PowerShell terminalu pre pokretanja:

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = "vas_izmenjeni_izraz"
$env:MYSQL_DATABASE = "objave_db"
```

Promenljiva `DATABASE_URL`, ako je postavljena, ima prednost nad ovim vrednostima. Podržan je MySQL URL oblika `mysql+pymysql://korisnik:lozinka@localhost/objave_db?charset=utf8mb4`.

Iz foldera projekta:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app app init-db
flask --app app seed-demo
flask --app app run --debug
```

Otvorite `http://127.0.0.1:5000`. `init-db` pravi nedostajuće tabele u postojećoj bazi, a `seed-demo` dodaje probnog člana, menadžera, administratora i tipove aktivnosti. Komanda namerno ne menja bazu koja već ima korisnike. Za SQL okidače koristite uvoz `objave.sql`; samo `init-db` ih ne pravi. U phpMyAdmin-u izaberite `objave_db` da vidite tabele i nove zapise.

Probni nalozi:

| Uloga | Korisničko ime | Lozinka |
|---|---|---|
| Član | `ana` | `Clan2026!` |
| Menadžer | `menadzer` | `Menadzer2026!` |
| Administrator | `admin` | `Admin2026!` |

Ovo su samo lokalni probni nalozi. Ne koristiti ih na javno dostupnoj instalaciji.

Za rad van lokalnog razvoja podesite `SECRET_KEY` i korisnika baze sa potrebnim dozvolama. Folder `instance/` i lokalne konfiguracije nisu deo Git repozitorijuma. Pri premeštanju aplikacije sačuvajte i MySQL bazu i folder `instance/media/`.

## Prenos postojeće baze

Za prethodnu verziju aplikacije sa kolonama `id`, `first_name`, `member_id` i ostalim engleskim nazivima pripremljena je skripta `migrations/prenesi_bazu.py`. U kopiji `objave.sql` promenite naziv baze u redovima `CREATE DATABASE` i `USE`, pa uvezite tu kopiju u phpMyAdmin. Izvorna baza ostaje sačuvana.

U PowerShell terminalu postavite adrese izvora i prazne ciljne baze, pa pokrenite prenos.

```powershell
$env:IZVORNA_BAZA_URL = "mysql+pymysql://root@127.0.0.1/objave_db"
$env:CILJNA_BAZA_URL = "mysql+pymysql://root@127.0.0.1/objave_db_nova"
python -m migrations.prenesi_bazu
$env:MYSQL_DATABASE = "objave_db_nova"
```

Skripta pravi nove identifikatore i prenosi veze između redova. Medijske datoteke ostaju u `instance/media/`. Ako je postavljen `DATABASE_URL`, uskladite ga sa ciljnom bazom. Za drugačiju izvornu ER šemu skripta zahteva prilagođavanje.

## Provere

Pregled slučajeva za ručnu proveru i polje za stvarne rezultate nalazi se u [PROVERE.md](PROVERE.md). Rezultati koji nisu ručno provereni označeni su kao „nije provereno”; ne treba ih predstavljati kao uspešno proverene.

## Git, podela rada i AI

Git razvoj treba voditi kroz stvarne, smislene izmene i commitove. U ovaj folder su prvobitno stigli modeli, SQL šema i uputstva; istorija pre početka rada na aplikaciji nije rekonstruisana. Imena članova tima i podela zadataka nisu poznati iz dostavljenih fajlova i treba ih uneti pre predaje.

AI je korišćen kao pomoć za pregled uputstva i modela, predlog organizacije aplikacije, pisanje Flask ruta, Jinja šablona, CSS-a i projektne dokumentacije, kao i za razmatranje poslovnih pravila. Članovi tima treba da pregledaju i razumeju sav predati kod. Zaseban pregled AI pomoći treba dostaviti u `AI_statement_KlubKomunikacije.docx`.

## Struktura projekta

- `app.py` — Flask rute, validacija i pravila toka rada.
- `models.py` — relacione SQLAlchemy tabele.
- `templates/` — Jinja/HTML ekrani i forme.
- `static/style.css` — izgled stranica.
- `objave.sql` — MySQL šema za uvoz u phpMyAdmin.
- `migrations/prenesi_bazu.py` — prenos prethodne verzije u novu MySQL šemu.
- `poslovni procesi/` i `predavanja/` — izvorni projektni materijali.
