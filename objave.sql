-- MySQL 8.0.16+. Uvoz u novu, praznu bazu.
CREATE DATABASE IF NOT EXISTS baza_app CHARACTER SET utf8mb4;
USE baza_app;

-- Čuva naloge i njihove uloge.
CREATE TABLE korisnik (
  id_korisnika VARCHAR(32) PRIMARY KEY,
  ime VARCHAR(50) NOT NULL,
  prezime VARCHAR(50) NOT NULL,
  email VARCHAR(120) NOT NULL UNIQUE,
  korisnicko_ime VARCHAR(50) NOT NULL UNIQUE,
  lozinka_hash VARCHAR(255) NOT NULL,
  uloga VARCHAR(20) NOT NULL DEFAULT 'clan',
  aktivan BOOLEAN NOT NULL DEFAULT TRUE,
  INDEX ix_korisnik_uloga (uloga),
  CONSTRAINT ck_uloga CHECK (uloga IN ('administrator','menadzer','clan'))
) ENGINE=InnoDB;

-- Čuva objave, autore i odluke menadžera.
CREATE TABLE objava (
  id_objave VARCHAR(32) PRIMARY KEY,
  id_clana VARCHAR(32) NOT NULL,
  naslov VARCHAR(200) NOT NULL,
  tekst TEXT NOT NULL,
  mreza VARCHAR(20) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'nacrt',
  id_menadzera VARCHAR(32) NULL,
  komentar TEXT NULL,
  datum_kreiranja DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_objava_clan (id_clana),
  INDEX ix_objava_status (status),
  INDEX ix_objava_datum (datum_kreiranja),
  CONSTRAINT ck_mreza CHECK (mreza IN ('facebook','instagram','x','linkedin','tiktok')),
  CONSTRAINT ck_status_objave CHECK (status IN ('nacrt','poslata','na_doradi','odobrena','odbijena','objavljena')),
  CONSTRAINT fk_objava_clan FOREIGN KEY (id_clana) REFERENCES korisnik(id_korisnika),
  CONSTRAINT fk_objava_menadzer FOREIGN KEY (id_menadzera) REFERENCES korisnik(id_korisnika)
) ENGINE=InnoDB;

-- Povezuje datoteke sa objavama.
CREATE TABLE medij_objave (
  id_medija VARCHAR(32) PRIMARY KEY,
  id_objave VARCHAR(32) NOT NULL,
  naziv_skladista VARCHAR(80) NOT NULL UNIQUE,
  izvorni_naziv VARCHAR(200) NOT NULL,
  mime_tip VARCHAR(40) NOT NULL,
  velicina_bajtova BIGINT NOT NULL,
  INDEX ix_medij_objave (id_objave),
  CONSTRAINT fk_medij_objava FOREIGN KEY (id_objave) REFERENCES objava(id_objave) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Čuva vrste aktivnosti i istoriju cena.
CREATE TABLE tip_aktivnosti (
  id_tipa VARCHAR(32) PRIMARY KEY,
  naziv VARCHAR(100) NOT NULL,
  iznos DECIMAL(10,2) NOT NULL,
  vazi_od DATE NOT NULL,
  UNIQUE KEY uq_naziv_vazenje (naziv, vazi_od),
  CONSTRAINT ck_iznos CHECK (iznos >= 0)
) ENGINE=InnoDB;

-- Evidentira rad člana i status potvrde.
CREATE TABLE aktivnost (
  id_aktivnosti VARCHAR(32) PRIMARY KEY,
  id_clana VARCHAR(32) NOT NULL,
  id_tipa VARCHAR(32) NOT NULL,
  id_objave VARCHAR(32) NULL,
  datum DATE NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'na_cekanju',
  INDEX ix_aktivnost_clan (id_clana),
  INDEX ix_aktivnost_datum (datum),
  INDEX ix_aktivnost_status (status),
  CONSTRAINT ck_status_aktivnosti CHECK (status IN ('na_cekanju','odobrena','odbijena')),
  CONSTRAINT fk_aktivnost_clan FOREIGN KEY (id_clana) REFERENCES korisnik(id_korisnika),
  CONSTRAINT fk_aktivnost_tip FOREIGN KEY (id_tipa) REFERENCES tip_aktivnosti(id_tipa),
  CONSTRAINT fk_aktivnost_objava FOREIGN KEY (id_objave) REFERENCES objava(id_objave)
) ENGINE=InnoDB;

-- Čuva mesečni obračun i njegov status.
CREATE TABLE obracun (
  id_obracuna VARCHAR(32) PRIMARY KEY,
  id_clana VARCHAR(32) NOT NULL,
  mesec DATE NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'nacrt',
  UNIQUE KEY uq_clan_mesec (id_clana, mesec),
  CONSTRAINT ck_status_obracuna CHECK (status IN ('nacrt','odobren','isplacen')),
  CONSTRAINT ck_prvi_dan CHECK (DAYOFMONTH(mesec) = 1),
  CONSTRAINT fk_obracun_clan FOREIGN KEY (id_clana) REFERENCES korisnik(id_korisnika)
) ENGINE=InnoDB;

-- Povezuje svaku plaćenu aktivnost sa jednim obračunom.
CREATE TABLE stavka_obracuna (
  id_aktivnosti VARCHAR(32) PRIMARY KEY,
  id_obracuna VARCHAR(32) NOT NULL,
  INDEX ix_stavka_obracun (id_obracuna),
  CONSTRAINT fk_stavka_aktivnost FOREIGN KEY (id_aktivnosti) REFERENCES aktivnost(id_aktivnosti),
  CONSTRAINT fk_stavka_obracun FOREIGN KEY (id_obracuna) REFERENCES obracun(id_obracuna)
) ENGINE=InnoDB;

DELIMITER $$
-- Sprečava promenu istorijske cene.
CREATE TRIGGER cena_pre_izmene BEFORE UPDATE ON tip_aktivnosti FOR EACH ROW
BEGIN
  IF NEW.iznos <> OLD.iznos THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Dodajte novu cenu sa datumom vazenja';
  END IF;
END$$

-- Proverava da aktivnost pripada članu i mesecu nacrta.
CREATE TRIGGER stavka_pre_unosa BEFORE INSERT ON stavka_obracuna FOR EACH ROW
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM obracun o JOIN aktivnost a ON a.id_clana = o.id_clana
    WHERE o.id_obracuna = NEW.id_obracuna AND a.id_aktivnosti = NEW.id_aktivnosti
      AND o.status = 'nacrt' AND a.status = 'odobrena'
      AND YEAR(a.datum) = YEAR(o.mesec) AND MONTH(a.datum) = MONTH(o.mesec)
  ) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Aktivnost nije dozvoljena u obracunu';
  END IF;
END$$

-- Sprečava promenu postojeće stavke.
CREATE TRIGGER stavka_pre_izmene BEFORE UPDATE ON stavka_obracuna FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Stavku nije moguce menjati';
END$$

-- Štiti stavke zaključenog obračuna.
CREATE TRIGGER stavka_pre_brisanja BEFORE DELETE ON stavka_obracuna FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM obracun WHERE id_obracuna = OLD.id_obracuna AND status <> 'nacrt') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Obracun je zakljucan';
  END IF;
END$$

-- Štiti aktivnost koja je već u obračunu.
CREATE TRIGGER aktivnost_pre_izmene BEFORE UPDATE ON aktivnost FOR EACH ROW
BEGIN
  IF EXISTS (SELECT 1 FROM stavka_obracuna WHERE id_aktivnosti = OLD.id_aktivnosti) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Aktivnost je vec u obracunu';
  END IF;
END$$

-- Dozvoljava samo redosled odobrenja i isplate.
CREATE TRIGGER obracun_pre_izmene BEFORE UPDATE ON obracun FOR EACH ROW
BEGIN
  IF NOT ((OLD.status = 'nacrt' AND NEW.status = 'odobren')
       OR (OLD.status = 'odobren' AND NEW.status = 'isplacen'))
     OR NEW.id_clana <> OLD.id_clana OR NEW.mesec <> OLD.mesec THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nedozvoljena promena obracuna';
  END IF;
END$$

-- Sprečava brisanje zaključenog obračuna.
CREATE TRIGGER obracun_pre_brisanja BEFORE DELETE ON obracun FOR EACH ROW
BEGIN
  IF OLD.status <> 'nacrt' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Obracun je zakljucan';
  END IF;
END$$
DELIMITER ;
