import os
from bot.sources import bazos
F = os.path.join(os.path.dirname(__file__), "fixtures")

def test_zoznam():
    z = bazos.parsuj_zoznam(open(os.path.join(F, "bazos_zoznam.html"), encoding="utf-8").read())
    assert [a["id"] for a in z] == ["bazos-198354386", "bazos-198450328", "bazos-198484017"]
    m = z[0]
    assert m["cena"] == 1599 and m["miesto"] == "Poprad" and m["psc"] == "058 01"
    assert m["fotky"][0].startswith("https://www.bazos.sk/img/1t/386/")
    assert m["top"] and m["datum"] == "19.12.2026"
    assert z[1]["miesto"] == "Česká republika"
    assert bazos.ma_dalsiu_stranu(open(os.path.join(F, "bazos_zoznam.html"), encoding="utf-8").read())

def test_detail():
    url = "https://auto.bazos.sk/inzerat/198354386/opel-meriva-14-benzin-lpg.php"
    d = bazos.parsuj_detail(open(os.path.join(F, "bazos_detail.html"), encoding="utf-8").read(), url)
    assert d["kategoria"] == "opel"
    assert d["predajca"] == "AUTOPP"
    assert (d["lat"], d["lon"]) == (49.055223, 20.297928)
    assert d["miesto"] == "Poprad" and d["cena"] == 1599
    assert len(d["fotky"]) == 2 and all("/img/1t/" not in f for f in d["fotky"])
    assert "207 490 km" in d["popis"]
