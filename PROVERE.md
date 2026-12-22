# Evidencija provera

Za svaku ručnu proveru upisati stvarni rezultat i status nakon izvršavanja.

| Oznaka | Koraci | Očekivani rezultat | Stvarni rezultat | Status |
|---|---|---|---|---|
| OBJ-01 | Član pošalje ispravnu objavu. | Objava čeka pregled menadžera. | Nije provereno. | Nije provereno |
| OBJ-02 | Član pošalje objavu bez naslova. | Unos se odbija. | Nije provereno. | Nije provereno |
| OBJ-03 | Menadžer traži doradu bez komentara. | Odluka se odbija. | Nije provereno. | Nije provereno |
| OBJ-04 | Menadžer traži doradu uz komentar, član izmeni i ponovo pošalje objavu. | Objava ponovo čeka pregled. | Nije provereno. | Nije provereno |
| OBJ-05 | Član otvori tuđu objavu. | Pristup se odbija. | Nije provereno. | Nije provereno |
| OBJ-06 | Menadžer odbije objavu uz komentar. | Nema evidentirane aktivnosti ni naknade. | Nije provereno. | Nije provereno |
| MED-01 | Član pošalje JPEG i MP4 uz objavu. | Prilozi su dostupni autoru i timu za pregled. | Nije provereno. | Nije provereno |
| MED-02 | Član pošalje nedozvoljen ili prevelik fajl. | Slanje se odbija. | Nije provereno. | Nije provereno |
| AKT-01 | Menadžer prihvati objavu sa slikom ili videom. | Nastaje jedna aktivnost sa odgovarajućom cenom i datumom prihvatanja. | Nije provereno. | Nije provereno |
| AKT-04 | Objava ima i sliku i video. | Koristi se video naknada. | Nije provereno. | Nije provereno |
| AKT-02 | Ponovi zahtev za prihvatanje iste objave. | Ne nastaje druga aktivnost. | Nije provereno. | Nije provereno |
| AKT-03 | Pokuša prihvatanje bez važeće naknade. | Objava ostaje na pregledu, bez aktivnosti. | Nije provereno. | Nije provereno |
| OBR-01 | Administrator napravi obračun za člana i mesec sa aktivnostima. | Nastaje nacrt sa odgovarajućim stavkama. | Nije provereno. | Nije provereno |
| OBR-02 | Ponovi kreiranje obračuna za isti mesec i člana. | Duplikat se odbija. | Nije provereno. | Nije provereno |
| OBR-03 | Pregleda više stavki obračuna. | Python sabira naknade pomoću Decimal vrednosti. | Nije provereno. | Nije provereno |
| CEN-01 | Administrator unese negativnu naknadu. | Unos se odbija. | Nije provereno. | Nije provereno |
| CEN-02 | Administrator doda novu cenu sa novim datumom. | Ranije aktivnosti zadržavaju prethodnu cenu. | Nije provereno. | Nije provereno |
| NAL-01 | Član otvori administratorski obračun. | Pristup se odbija. | Nije provereno. | Nije provereno |

## Poznata ograničenja

- Objavljivanje na društvenim mrežama i automatska obaveštenja nisu deo aplikacije.
- Stvarne rezultate ručnih provera treba uneti nakon rada sa MySQL bazom.
