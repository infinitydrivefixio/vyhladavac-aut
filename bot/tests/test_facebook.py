import json
from datetime import datetime, timezone
from bot.sources import facebook_muse

def test_nacitaj(tmp_path, monkeypatch):
    subor = tmp_path / "fb.json"
    teraz = datetime.now(timezone.utc).isoformat()
    subor.write_text(json.dumps({"posledny_email": teraz, "auta": [
        {"url": "https://www.facebook.com/marketplace/item/1234567890/", "nazov": "Škoda Fabia 1.4 LPG", "cena": 1200,
         "miesto": "Trnava", "popis": "benzín + LPG, STK 2027", "fotky": ["https://scontent.example/a.jpg"], "prijate": teraz},
        {"url": "https://www.facebook.com/marketplace/item/999/", "nazov": "Staré", "cena": 900, "prijate": "2020-01-01T00:00:00+00:00"},
    ]}), encoding="utf-8")
    monkeypatch.setattr(facebook_muse, "SUBOR", str(subor))
    auta, ok, _ = facebook_muse.nacitaj()
    assert ok and list(auta) == ["fb-1234567890"]
    a = auta["fb-1234567890"]
    assert a["zdroj"] == facebook_muse.NAZOV and a["fotky"] and a["cena"] == 1200
