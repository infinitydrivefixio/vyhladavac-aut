"""Vytvorí ukážkové dáta pre appku (len na predvedenie dizajnu, kým bot prvýkrát nebeží)."""
import json
import os
from datetime import datetime, timedelta, timezone

from .spracuj import obohat

TU = os.path.dirname(__file__)
teraz = datetime.now(timezone.utc)

AUTA = [
    dict(iid="198555919", nazov="Škoda Felicia 1.3 MPI - LPG", cena=900, miesto="Prešov", psc="080 05", lat=48.9984, lon=21.2339,
         predajca="Marek", popis="TK: 28. 08. 2027\nEK: 18. 09. 2027\nNajazdených kilometrov: 195 000 km\nRok výroby: 1997\nNáhon: predný\nVýkon: 50 kW\nPrevodovka: 5-stupňová\nPočet dverí: 5\nKaroséria: hatchback\nPalivo: benzín + LPG",
         fotky=["ukazka/198555919.jpg"], hod=1),
    dict(iid="198523934", nazov="Škoda Fabia 1 hatchback 1.4MPI + LPG", cena=850, miesto="Považská Bystrica", psc="017 01", lat=49.1153, lon=18.4482,
         predajca="Jana Kováčová", popis="Predám päťdverovú Škodu Fabia v striebornej farbe. Fábiu som kúpil mame na zdokonalenie v jazdení pred cca 5 rokmi. Auto dostalo vždy čo bolo treba. Na LPG lacné vozenie – cca 6–7 €/100 km. Cena prispôsobená stavu. STK/EK 10/2027.",
         fotky=["ukazka/198523934.jpg"], hod=3),
    dict(iid="198354386", nazov="Opel Meriva 1.4 Benzin-LPG", cena=1599, miesto="Poprad", psc="058 01", lat=49.055223, lon=20.297928,
         predajca="AUTOPP", popis="Opel Meriva 1.4 Benzín + LPG | 66 kW | Manuál\nPredám Opel Meriva 1.4 s kombinovaným pohonom benzín + LPG s novou nádržou. Praktické a priestranné 5-miestne auto.\nRok výroby: 11/2005\nNajazdené: 207 490 km\nObjem motora: 1364 cm³\nPrevodovka: manuálna\nManuálna klimatizácia, zadné parkovacie senzory",
         fotky=["ukazka/198354386-1.jpg", "ukazka/198354386-2.jpg"], hod=26),
    dict(iid="198484017", nazov="Skoda Fabia 1.4 LPG", cena=799, miesto="Žilina", psc="013 11", lat=49.2231, lon=18.7394,
         predajca="Peter", popis="Predám Škoda Fabia 1,4 LPG, r.v. 2001, STK do 8.2027, 334000 km, v zachovalom stave, el. servo, centrál, bez hrdze, plne pojazdná, LPG oficiálne zapísané v TP, napriek kilometrom ide perfektne, pred cca pol rokom robená GO motora a montované nové LPG.",
         fotky=["ukazka/198484017.jpg"], hod=50),
    dict(iid="198453339", nazov="Škoda Fabia 1.2 HTP LPG", cena=1300, miesto="Prešov", psc="082 12", lat=48.99, lon=21.25,
         predajca="Lucia", popis="Predám Škodu Fabiu 1.2 HTP LPG rok 2008, 197000 km, el. okná, klíma, centrál, lacné vozenie, STK platné do 07/27, nové brzdy, zadné tlmiče.",
         fotky=["ukazka/198453339.jpg"], hod=70),
    dict(iid="198456760", nazov="Citroën C5 1.8 16V + LPG", cena=750, miesto="Levice", psc="936 01", lat=48.2163, lon=18.6075,
         predajca="Ján Novák", popis="Predám Citroën C5 1.8 16V benzín + LPG. Auto je pojazdné a vhodné ako lacné auto na každý deň, do práce alebo ako druhé auto.\nMotor: 1.8 16V benzín + LPG\nPrevodovka: manuál\nKaroséria: sedan",
         fotky=["ukazka/198456760.jpg"], hod=75),
]


def main():
    out = []
    for x in AUTA:
        a = dict(id=f"bazos-{x['iid']}", zdroj="Bazoš.sk", url=f"https://auto.bazos.sk/inzerat/{x['iid']}/.php",
                 nazov=x["nazov"], cena=x["cena"], miesto=x["miesto"], psc=x["psc"], lat=x["lat"], lon=x["lon"],
                 predajca=x["predajca"], popis=x["popis"], fotky=x["fotky"],
                 telefon="skrytý – zobrazí sa v inzeráte",
                 prvy_krat=(teraz - timedelta(hours=x["hod"])).isoformat(timespec="seconds"),
                 datum=(teraz - timedelta(hours=x["hod"])).strftime("%-d.%-m.%Y"))
        a["nove"] = x["hod"] < 12
        out.append(obohat(a))
    data = {"ukazka": True, "aktualizovane": teraz.isoformat(timespec="seconds"), "auta": out,
            "report": {"rezim": "ukážka", "stiahnute_stranky": 0, "chyby": [],
                       "zdroje": [{"nazov": "Bazoš.sk", "ok": True, "najdene": 6, "poznamka": "6 hľadaných výrazov"},
                                  {"nazov": "Autobazar.sk", "ok": True, "najdene": 0, "poznamka": "LPG + benzín"},
                                  {"nazov": "Autobazar.eu", "ok": True, "najdene": 0, "poznamka": "LPG, hybrid, elektro"}],
                       "vyradene": {"nechcený model (octavia)": 14, "veľké auto / SUV / kombi / dodávka": 22,
                                    "nie je auto (diely/dopyt)": 31, "mimo Slovenska": 40}}}
    cesta = os.path.join(TU, "..", "docs", "data", "cars.json")
    with open(cesta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("ukážka uložená:", len(out), "áut")


if __name__ == "__main__":
    main()
