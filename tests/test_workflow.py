import unittest
from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

import app as aplikacija
from models import Activity, ActivityType, Payroll, Post, PostMedia, User, db


# Proverava tok rada u privremenoj test bazi.
class WorkflowTest(unittest.TestCase):
    # Priprema naloge, cene i objavu sa slikom.
    def setUp(self):
        with patch.object(aplikacija, "mysql_url", return_value="sqlite:///:memory:"):
            self.app = aplikacija.create_app()
        self.app.config["TESTING"] = True
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        clan = User(first_name="Ana", last_name="Test", email="ana@example.test",
                    username="ana", password_hash="test", role="clan")
        menadzer = User(first_name="Milan", last_name="Test", email="m@example.test",
                       username="m", password_hash="test", role="menadzer")
        admin = User(first_name="Admin", last_name="Test", email="a@example.test",
                     username="a", password_hash="test", role="administrator")
        db.session.add_all([clan, menadzer, admin,
                            ActivityType(name=aplikacija.IMAGE_ACTIVITY, amount=Decimal("1200"), valid_from=date.today()),
                            ActivityType(name=aplikacija.VIDEO_ACTIVITY, amount=Decimal("2000"), valid_from=date.today())])
        db.session.flush()
        objava = Post(member_id=clan.id, title="Test", text="Opis", network="instagram", status="poslata")
        db.session.add(objava)
        db.session.flush()
        db.session.add(PostMedia(post_id=objava.id, storage_name="slika.jpg", original_name="slika.jpg",
                                 mime_type="image/jpeg", size_bytes=10))
        db.session.commit()
        self.clan, self.menadzer, self.admin, self.objava = clan.id, menadzer.id, admin.id, objava.id
        self.client = self.app.test_client()

    # Zatvara test bazu.
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    # Postavlja korisnika u sesiju test klijenta.
    def prijavi(self, user_id):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id

    # Proverava da prihvaćena slika daje jednu naknadu i ulazi u obračun.
    def test_slikovna_objava_i_obracun(self):
        self.prijavi(self.menadzer)
        putanja = f"/menadzer/objave/{self.objava}"
        self.client.post(putanja, data={"decision": "odobrena"})
        self.client.post(putanja, data={"decision": "odobrena"})
        self.assertEqual(Activity.query.count(), 1)
        self.assertEqual(Activity.query.one().activity_type.name, aplikacija.IMAGE_ACTIVITY)
        self.prijavi(self.admin)
        self.client.post("/obracuni/novi", data={"member_id": self.clan, "month": date.today().strftime("%Y-%m")})
        obracun = Payroll.query.one()
        self.assertEqual(len(obracun.items), 1)
        self.assertIn(b"1200.00", self.client.get(f"/obracuni/{obracun.id}").data)

    # Proverava da video ima prednost kada objava sadrži i sliku.
    def test_video_sa_slikom(self):
        db.session.add(PostMedia(post_id=self.objava, storage_name="video.mp4", original_name="video.mp4",
                                 mime_type="video/mp4", size_bytes=20))
        db.session.commit()
        self.prijavi(self.menadzer)
        self.client.post(f"/menadzer/objave/{self.objava}", data={"decision": "odobrena"})
        self.assertEqual(Activity.query.count(), 1)
        self.assertEqual(Activity.query.one().activity_type.name, aplikacija.VIDEO_ACTIVITY)

    # Proverava da dorada i odbijanje ne stvaraju aktivnost.
    def test_dorada_i_odbijanje(self):
        self.prijavi(self.menadzer)
        putanja = f"/menadzer/objave/{self.objava}"
        self.client.post(putanja, data={"decision": "na_doradi", "comment": "Ispravite naslov"})
        self.client.post(putanja, data={"decision": "odobrena"})
        self.assertEqual(db.session.get(Post, self.objava).status, "na_doradi")
        self.prijavi(self.clan)
        self.client.post(f"/objave/{self.objava}/izmena", data={"title": "Novo", "text": "Opis", "network": "instagram"})
        self.prijavi(self.menadzer)
        self.client.post(putanja, data={"decision": "odbijena", "comment": "Nije prihvaćeno"})
        self.assertEqual(Activity.query.count(), 0)

    # Proverava obavezan prilog i dostupnost naknade.
    def test_nedostaje_prilog_ili_naknada(self):
        self.prijavi(self.clan)
        self.client.post("/objave/nova", data={"title": "Nova", "text": "Opis", "network": "instagram"})
        self.assertEqual(Post.query.count(), 1)
        db.session.delete(ActivityType.query.filter_by(name=aplikacija.IMAGE_ACTIVITY).one())
        db.session.commit()
        self.prijavi(self.menadzer)
        self.client.post(f"/menadzer/objave/{self.objava}", data={"decision": "odobrena"})
        self.assertEqual(Activity.query.count(), 0)
        self.assertEqual(db.session.get(Post, self.objava).status, "poslata")
        self.prijavi(self.clan)
        self.assertEqual(self.client.get("/obracuni").status_code, 403)


if __name__ == "__main__":
    unittest.main()
