# Klub komunikacije

Flask veb-aplikacija za slanje i pregled objava na društvenim mrežama, evidenciju rada članova i obračun mesečnih naknada. Namenjena je članovima tima, menadžerima i administratoru kluba.

## Šta aplikacija radi

- Član pravi nalog, sastavlja objavu, dodaje medijske priloge i šalje je menadžeru. Ako dobije zahtev za doradu, može izmeniti objavu, ukloniti ili dodati priloge i ponovo je poslati. Nacrt, vraćena ili odbijena objava može se obrisati.
- Menadžer pregleda sadržaj, odobrava ga, vraća na doradu uz komentar ili odbija uz komentar. Pregled može da filtrira po statusu.
- Svaka objava ima opis i najmanje jednu sliku ili video. Prihvatanjem se za svaki prilog automatski evidentira zasebna aktivnost. Naknade za slike i video se sabiraju. Datum aktivnosti je datum prihvatanja. Objava poslata na doradu ili odbijena objava ne stvara naknadu.
- Administrator pravi mesečni obračun od evidentiranih aktivnosti izabranog člana i meseca koje još nisu obračunate. Python sabira naknade stavki pomoću `Decimal` vrednosti.
- Administrator dodaje cene po slici i po videu sa datumom važenja. Pri prihvatanju se za svaki prilog bira tada važeća cena. Ranije aktivnosti zadržavaju svoju cenu. Objavljivanje na mreži nema posebnu naknadu.

## Poslovni procesi i ER model

Izabrani obim obuhvata glavne procese iz dostavljenih dijagrama:

| Materijal | Realizacija | Tabele |
|---|---|---|
| Proces 1 - kreiranje i slanje objave | Forma za članove, medijski prilozi, status slanja, pregled i brisanje dozvoljenih objava | `korisnik`, `objava`, `medij_objave` |
| Proces 2 - pregled pristiglih objava | Lista i filter, odluka menadžera, komentar i zahtev za doradu | `objava`, `korisnik` |
| Proces 3 - evidencija rada i naknada | Automatska evidencija prihvaćenih objava, kreiranje obračuna i izračun zbira iz stavki | `aktivnost`, `tip_aktivnosti`, `obracun`, `stavka_obracuna` |
| Proces 4 - nalozi i uloge | Registracija člana, prijava i ograničavanje funkcija prema ulozi | `korisnik` |

ER model je primenjen kroz potrebne entitete i veze. Primarni i strani ključevi koriste `VARCHAR(32)`. Aplikacija generiše identifikatore pomoću UUID vrednosti. Nazivi kolona u MySQL bazi su na srpskom, bez dijakritika. Strani ključevi štite povezane podatke. Zadržani su cenovnik aktivnosti i istorija važenja cena. Python računa ukupnu naknadu iz cena povezanih aktivnosti pri prikazu obračuna. Jedinstveno ograničenje sprečava dupli obračun člana za isti mesec, a primarni ključ stavke sprečava isplatu aktivnosti više puta.

Slike i video datoteke čuvaju se u `instance/media/`, a MySQL sadrži samo podatke o prilogu i vezu sa objavom. Dozvoljeni su JPEG, PNG, WebP, AVIF, MP4 i WebM: do 5 priloga, 25 MB po fajlu i 64 MB po slanju. Prilozi su dostupni prijavljenom autoru, menadžeru i administratoru.

Tok se završava prihvatanjem sadržaja spremnog za objavu. Stvarno objavljivanje na društvenim mrežama se ne evidentira i nema posebnu naknadu. Direktno objavljivanje preko API-ja, automatska obaveštenja i administratorski ekran za promenu uloga nisu deo ove verzije. Član se može registrovati, a početni menadžer i administrator dodaju se probnim podacima.

## Tehnologije

Kolona `uloga` koristi MySQL `ENUM` sa vrednostima `clan`, `menadzer` i `administrator`. Novi nalozi dobijaju ulogu `clan`.

- Python i Flask: server, forme, pristup po ulogama i poslovna pravila.
- SQLAlchemy i Flask-SQLAlchemy: relacioni modeli, strane veze i upiti.
- Jinja2 i HTML: prikaz podataka i forme.
- MySQL 8.0.16+ ili MariaDB 10.4+: baza `klub_komunikacije`, dostupna i iz phpMyAdmin-a. `objave.sql` sadrži šemu i zaštitu istorijskih cena i obračuna.
- PyMySQL: veza Flask aplikacije sa MySQL serverom.

## Pokretanje na Windows-u

Potrebni su Python 3.10 ili noviji i MySQL server. Ako koristite XAMPP, pokrenite MySQL i Apache, pa otvorite `http://localhost/phpmyadmin`.

1. U phpMyAdmin-u uvezite `objave.sql` preko kartice **Import**. Skripta pravi bazu `klub_komunikacije`, tabele i okidače. Koristite novu, praznu bazu. Za postojeću bazu prvo napravite rezervnu kopiju. Ako želite drugi naziv, promenite ga u redovima `CREATE DATABASE` i `USE` u kopiji skripte, pa postavite `MYSQL_DATABASE` na taj naziv.
2. Aplikacija podrazumevano koristi host `127.0.0.1`, port `3306`, korisnika `root`, praznu lozinku i bazu `klub_komunikacije`. Ako se vaši podaci razlikuju, podesite ih u PowerShell terminalu pre pokretanja:

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = "vas_izmenjeni_izraz"
$env:MYSQL_DATABASE = "klub_komunikacije"
```

Promenljiva `DATABASE_URL`, ako je postavljena, ima prednost nad ovim vrednostima. Podržan je MySQL URL oblika `mysql+pymysql://korisnik:lozinka@localhost/klub_komunikacije?charset=utf8mb4`.

Iz foldera projekta:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app app seed-demo
flask --app app run --debug
```

Otvorite `http://127.0.0.1:5000`. `seed-demo` dodaje probnog člana, menadžera, administratora i početnu naknadu. Komanda namerno ne menja bazu koja već ima korisnike. U phpMyAdmin-u izaberite `klub_komunikacije` da vidite tabele i nove zapise.

Probni nalozi:

| Uloga | Korisničko ime | Lozinka |
|---|---|---|
| Član | `ana` | `Clan2026!` |
| Menadžer | `menadzer` | `Menadzer2026!` |
| Administrator | `admin` | `Admin2026!` |

Ovo su samo lokalni probni nalozi. Ne koristiti ih na javno dostupnoj instalaciji.

Za rad van lokalnog razvoja podesite `SECRET_KEY` i korisnika baze sa potrebnim dozvolama. Folder `instance/` i lokalne konfiguracije nisu deo Git repozitorijuma. Pri premeštanju aplikacije sačuvajte i MySQL bazu i folder `instance/media/`.

## Provere

Pregled slučajeva za ručnu proveru i polje za stvarne rezultate nalazi se u [PROVERE.md](PROVERE.md). Rezultati koji nisu ručno provereni označeni su kao „nije provereno”; ne treba ih predstavljati kao uspešno proverene.

Automatske provere toka pokrenite komandom `python -m unittest discover -s tests -v`. Koriste privremenu SQLite bazu i ne menjaju MySQL podatke. MySQL šemu i okidače proverite u MySQL-u.

## Git, podela rada i AI

Git razvoj treba voditi kroz stvarne, smislene izmene i commitove. U ovaj folder su prvobitno stigli modeli, SQL šema i uputstva; istorija pre početka rada na aplikaciji nije rekonstruisana. Imena članova tima i podela zadataka nisu poznati iz dostavljenih fajlova i treba ih uneti pre predaje.

AI je korišćen kao pomoć za pregled uputstva i modela, predlog organizacije aplikacije, pisanje Flask ruta, Jinja šablona, CSS-a i projektne dokumentacije, kao i za razmatranje poslovnih pravila. Članovi tima treba da pregledaju i razumeju sav predati kod. Zaseban pregled AI pomoći treba dostaviti u `AI_statement_KlubKomunikacije.docx`.

## Struktura projekta

- `app.py` - Flask rute, validacija i pravila toka rada.
- `models.py` - relacione SQLAlchemy tabele.
- `templates/` - Jinja/HTML ekrani i forme.
- `static/style.css` - izgled stranica.
- `objave.sql` - MySQL šema za uvoz u phpMyAdmin.
- `poslovni procesi/` - izvorni projektni materijali.
