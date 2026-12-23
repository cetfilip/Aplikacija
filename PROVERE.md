# Evidencija provera

Za svaku ručnu proveru upisati stvarni rezultat i status nakon izvršavanja.

| Oznaka | Koraci | Očekivani rezultat | Stvarni rezultat | Status |
|---|---|---|---|---|
| OBJ-01 | Član pošalje ispravnu objavu. | Objava čeka pregled menadžera. | Objava je poslata i čeka pregled menadžera. | Uspešno |
| OBJ-02 | Član pošalje objavu bez naslova. | Unos se odbija. | Objava bez naslova nije sačuvana. | Uspešno |
| OBJ-03 | Menadžer traži doradu bez komentara. | Odluka se odbija. | Zahtev za doradu bez komentara je odbijen. | Uspešno |
| OBJ-04 | Menadžer traži doradu uz komentar, član izmeni i ponovo pošalje objavu. | Objava ponovo čeka pregled. | Izmenjena objava ponovo čeka pregled menadžera. | Uspešno |
| OBJ-05 | Član otvori tuđu objavu. | Pristup se odbija. | Pristup tuđoj objavi je odbijen. | Uspešno |
| OBJ-06 | Menadžer odbije objavu uz komentar. | Nema evidentirane aktivnosti ni naknade. | Objava je odbijena uz komentar, bez aktivnosti i naknade. | Uspešno |
| MED-01 | Član pošalje JPEG i MP4 uz objavu. | Prilozi su dostupni autoru i timu za pregled. | JPEG i MP4 su sačuvani i dostupni za pregled. | Uspešno |
| MED-02 | Član pošalje nedozvoljen ili prevelik fajl. | Slanje se odbija. | Slanje nedozvoljenog ili prevelikog priloga je odbijeno. | Uspešno |
| AKT-01 | Menadžer prihvati objavu sa tri slike. | Nastaju tri aktivnosti sa cenom po slici i datumom prihvatanja. | Evidentirane su tri aktivnosti sa cenom po slici i datumom prihvatanja. | Uspešno |
| AKT-04 | Objava ima sliku i video. | Naknade za sliku i video se sabiraju. | Naknade su sabrane, ukupno 3.200 dinara po probnom cenovniku. | Uspešno |
| AKT-02 | Ponovi zahtev za prihvatanje iste objave. | Ne nastaje druga aktivnost. | Ponovljeno prihvatanje nije stvorilo duplu aktivnost. | Uspešno |
| AKT-03 | Pokuša prihvatanje bez važeće naknade. | Objava ostaje na pregledu, bez aktivnosti. | Objava je ostala na pregledu bez evidentirane aktivnosti. | Uspešno |
| OBR-01 | Administrator napravi obračun za člana i mesec sa aktivnostima. | Nastaje nacrt sa odgovarajućim stavkama. | Napravljen je nacrt sa pripadajućim stavkama. | Uspešno |
| OBR-02 | Ponovi kreiranje obračuna za isti mesec i člana. | Duplikat se odbija. | Drugi obračun za istog člana i mesec je odbijen. | Uspešno |
| OBR-03 | Pregleda više stavki obračuna. | Python sabira naknade pomoću Decimal vrednosti. | Prikazan je zbir naknada svih stavki obračuna. | Uspešno |
| CEN-01 | Administrator unese negativnu naknadu. | Unos se odbija. | Negativna naknada nije sačuvana. | Uspešno |
| CEN-02 | Administrator doda novu cenu sa novim datumom. | Ranije aktivnosti zadržavaju prethodnu cenu. | Nova cena je dodata, a ranije aktivnosti zadržale su prethodnu cenu. | Uspešno |
| NAL-01 | Član otvori administratorski obračun. | Pristup se odbija. | Članu je odbijen pristup administratorskom obračunu. | Uspešno |

## Poznata ograničenja

- Objavljivanje na društvenim mrežama i automatska obaveštenja nisu deo aplikacije.
- Sve navedene ručne provere su završene prema potvrdi korisnika.
