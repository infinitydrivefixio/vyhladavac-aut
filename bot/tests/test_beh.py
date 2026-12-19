"""Celý beh bota naprázdno – weby nahradené vzorkami."""
import json
import os
from bot import main as m
from bot import geo

F = os.path.join(os.path.dirname(__file__), "fixtures")
ZOZNAM = open(os.path.join(F, "bazos_zoznam.html"), encoding="utf-8").read()
DETAIL = open(os.path.join(F, "bazos_detail.html"), encoding="utf-8").read()


def test_cely_beh(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "CARS_JSON", str(tmp_path / "cars.json"))
    monkeypatch.setattr(m, "STAV_JSON", str(tmp_path / "stav.json"))
    monkeypatch.setattr(geo, "CACHE_SUBOR", str(tmp_path / "geo.json"))
    monkeypatch.setattr(geo.Geokoder, "najdi", lambda self, miesto, psc=None: (49.2231, 18.7394))
    def stiahni(self, url, params=None):
        self.pocet += 1
        if "/inzerat/198354386" in url:
            return DETAIL
        if "/inzerat/198484017" in url:
            return DETAIL.replace("198354386", "198484017").replace("Opel Meriva 1.4 Benzin-LPG", "Skoda Fabia 1.4 LPG") \
                .replace("https://auto.bazos.sk/opel/", "https://auto.bazos.sk/skoda/").replace("AUTOPP", "Peter")
        if "auto.bazos.sk" in url:
            return ZOZNAM.replace("Ďalšia", "") if url.endswith("/") else None
        return None
    monkeypatch.setattr(m.Web, "stiahni", stiahni)
    monkeypatch.setattr(m.Web.__init__, "__defaults__", ((0, 0),))
    data = m.Beh(plne=True, upozornenia=False).spusti()
    ids = [a["id"] for a in data["auta"]]
    assert set(ids) == {"bazos-198354386", "bazos-198484017"}, ids
    meriva = next(a for a in data["auta"] if a["id"] == "bazos-198354386")
    assert meriva["km_od_ba"] and meriva["farba"] in ("zlta", "oranzova")
    assert meriva["model"]["model"].startswith("Opel Meriva")
    assert meriva["pohlavie"] == "firma"
    r = data["report"]
    assert any(z["nazov"] == "Bazoš.sk" and z["ok"] for z in r["zdroje"])
    assert r["vyradene"]
    # druhý beh: nič nové, nič sa nestratí
    data2 = m.Beh(plne=False, upozornenia=False).spusti()
    assert {a["id"] for a in data2["auta"]} == set(ids)
    assert data2["report"]["nove_teraz"] == 0
    json.dumps(data2, ensure_ascii=False)
