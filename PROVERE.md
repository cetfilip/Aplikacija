# Evidencija provera

Popuniti „stvarni rezultat” nakon izvršene provere i pregledati bazu kada se očekuje da neuspešan zahtev ne ostavi promene. Trenutni statusi ispod su pošteno označeni kao „nije provereno”.

| Oznaka | Funkcionalnost i koraci | Očekivani rezultat | Stvarni rezultat | Status |
|---|---|---|---|---|
| OBJ-01 | Član popuni naslov, tekst i mrežu i pošalje objavu. | Objava se sačuva kao `poslata` i vidi se u listi menadžera. | Nije provereno. | Nije provereno |
| OBJ-02 | Pošalje formu bez naslova ili sa neispravnom mrežom. | Prikazuje se greška; ne nastaje objava. | Nije provereno. | Nije provereno |
| OBJ-03 | Menadžer vrati objavu na doradu bez komentara. | Odluka se odbija; status ostaje isti. | Nije provereno. | Nije provereno |
| OBJ-04 | Menadžer vrati objavu uz komentar; član je izmeni i ponovo pošalje. | Komentar se vidi, a objava se vraća na `poslata`. | Nije provereno. | Nije provereno |
| OBJ-05 | Član pokuša da otvori ili izmeni tuđu objavu. | Zahtev se odbija; zapis se ne menja. | Nije provereno. | Nije provereno |
| OBJ-06 | Član obriše svoju vraćenu ili odbijenu objavu bez aktivnosti. | Objava se briše. | Nije provereno. | Nije provereno |
| OBJ-07 | Pokuša brisanje objave povezane sa aktivnošću. | Brisanje se odbija; oba zapisa ostaju sačuvana. | Nije provereno. | Nije provereno |
| MED-01 | Član pošalje objavu sa JPEG slikom i MP4 videom. | Prilozi se čuvaju u `instance/media/`, redovi se vide u `medij_objave`, a menadžer vidi priloge. | Nije provereno. | Nije provereno |
| MED-02 | Pošalje nedozvoljen fajl, više od 5 priloga ili fajl veći od 25 MB. | Slanje se odbija; objava i prilozi se ne čuvaju. | Nije provereno. | Nije provereno |
| MED-03 | Autor pri doradi ukloni prilog i doda novi. | Uklonjeni red i fajl se brišu, novi prilog se prikazuje uz objavu. | Nije provereno. | Nije provereno |
| MED-04 | Drugi član otvori adresu tuđeg priloga. | Pristup se odbija. | Nije provereno. | Nije provereno |
| DB-01 | Pokrene aplikaciju sa podešenim MySQL serverom i sačuva objavu. | Novi redovi su vidljivi u phpMyAdmin-u u bazi `objave_db`. | Nije provereno. | Nije provereno |
| AKT-01 | Član prijavi aktivnost sa današnjim ili ranijim datumom i važećim tipom. | Aktivnost se čuva kao `na_cekanju`. | Nije provereno. | Nije provereno |
| AKT-02 | Pošalje prazan datum ili datum u budućnosti. | Unos se odbija; aktivnost se ne čuva. | Nije provereno. | Nije provereno |
| AKT-03 | Član poveže tuđu ili neobjavljenu objavu. | Unos se odbija; aktivnost se ne čuva. | Nije provereno. | Nije provereno |
| AKT-04 | Menadžer potvrdi aktivnost, pa pokuša drugu odluku nad istom stavkom. | Prvo odobrenje se čuva; duplirana promena se odbija. | Nije provereno. | Nije provereno |
| OBR-01 | Napravi obračun za člana i mesec sa potvrđenim aktivnostima. | Nastaje jedan nacrt; stavke sadrže samo prethodno neobračunate, potvrđene aktivnosti tog meseca. | Nije provereno. | Nije provereno |
| OBR-02 | Ponovo zatraži obračun za istog člana i mesec. | Duplikat se odbija jedinstvenim ograničenjem u bazi. | Nije provereno. | Nije provereno |
| OBR-03 | Pregleda ukupan iznos za više stavki i uporedi ga sa zbirom cena. | Python sabira pojedinačne naknade pomoću Decimal; ukupan iznos nije sačuvan kao duplirani podatak. | Nije provereno. | Nije provereno |
| OBR-04 | Pokuša odobravanje praznog obračuna. | Zahtev se odbija; status ostaje `nacrt`. | Nije provereno. | Nije provereno |
| OBR-05 | Doda istu aktivnost u drugi obračun. | Primarni ključ stavke odbija dupliranje. | Nije provereno. | Nije provereno |
| OBR-06 | Pokuša prelaz iz `isplacen` nazad u drugi status. | Zahtev se odbija; obračun ostaje zaključan. | Nije provereno. | Nije provereno |
| CEN-01 | Unese naknadu nula i negativnu naknadu. | Nula je dozvoljena; negativna se odbija. | Nije provereno. | Nije provereno |
| CEN-02 | Doda cenu sa istim nazivom i datumom važenja. | Duplikat se odbija jedinstvenim ograničenjem. | Nije provereno. | Nije provereno |
| CEN-03 | Promeni istorijsku cenu direktno u MySQL bazi. | Okidač baze odbija promenu; nova cena se dodaje novim zapisom. | Nije provereno. | Nije provereno |
| NAL-01 | Pokuša da otvori menadžersku stranu kao član. | Pristup se odbija. | Nije provereno. | Nije provereno |

## Poznata ograničenja

- Nisu dodati stvarno slanje na društvene mreže ili automatsko slanje obaveštenja.
- Radni tok se proverava unutar aplikacije; objavljivanje i isplata su evidentirani statusima, bez spoljne integracije.
- Potrebno je ručno popuniti stvarne rezultate provera pre predaje.
