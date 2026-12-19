"""Test filtrov na skutočných názvoch inzerátov z Bazoša (19. 12. 2026)."""
from bot import filters
from bot.extract import najdi_km, najdi_rok, najdi_stk_ek, najdi_zavady, odhadni_pohlavie, je_lpg_hybrid_elektro

def vyradene(nazov, popis="", miesto="Bratislava", cena=1500, rok=None, karoseria=None):
    for d in (filters.zla_cena(cena), filters.zahranicie(miesto), filters.nie_je_auto(nazov),
              filters.nechcem(nazov, popis), filters.zly_typ(nazov, karoseria),
              filters.splatkova_cena(nazov + " " + popis, rok), filters.nie_lpg(nazov + " " + popis)):
        if d:
            return d
    return None

def test_prejdu():
    for n, p in [("Opel Meriva 1.4 Benzin-LPG", ""), ("✅ ŠKODA FABIA 1.2 HTP - LPG ✅", ""),
                 ("Škoda Fabia 1 hatchback 1.4MPI + LPG", ""), ("Skoda Fabia 1.4 LPG", ""),
                 ("Citröen c5", "Citroën C5 1.8 16V + lpg"), ("Hyundai ix20 +LPG", ""),
                 ("Chevrolet Aveo LPG", ""), ("Toyota Prius 1.5 hybrid", ""),
                 ("Opel Corsa 1.2 16V Cosmo 2014, Benzín + LPG, 101 000 km, 63 kW, M 5-st., POŠKODENÝ MOTOR", ""),
                 ("Kia Ceed 1.4 CVVT lpg", "")]:
        assert vyradene(n, p) is None, (n, vyradene(n, p))

def test_vyradene():
    pripady = [
        ("Škoda octavia ll facelift BENZÍN +LPG", "nechcený"),
        ("Kia Ceed 1.6 CVVT benzin/lpg", "nechcený"),
        ("Škoda Fabia combi 1.2 HTP LPG", "nechcený"),
        ("LPG renault CLIO 3", "nechcený"),
        ("Megane 1.6 LPG combi", "nechcený"),
        ("Ford C-MAX Ghia 1.8 BENZÍN + PLYN 92kw", "nechcený"),
        ("Volvo V50 1.8 Momentum 2005, LPG+Benzín", "nechcený"),
        ("Peugeot 307 Kombi LPG+Benzin, STK 3/28", "veľké"),
        ("KIA sportage 2.0l benzín 104kw benzín LPG", "veľké"),
        ("Citroen Berlingo 1.6i 16V 80kW LPG klima", "veľké"),
        ("Mercedes e280 4x4 LPG", "veľké"),
        ("Motor 1,2 44kw Typ: CGP top stav komplet", "nie je auto"),
        ("Riadiace jednotky, moduly hlavne BMW", "nie je auto"),
        ("VYMENIM Renault Master alebo Opel Movano", "nechcený"),
        ("Volkswagen Sharan 4motion vr6 (150kw) + LPG", "veľké"),
        ("Ford Focus 1.6 benzín + LPG", "nechcený"),
        ("Opel Astra H 1.6 16V LPG", "nechcený"),
        ("Audi A4 1.8T LPG", "nechcený"),
        ("Dacia Logan 1.4 MPI LPG", "nechcený"),
        ("Passat B5 1.8 lpg", "nechcený"),
    ]
    for n, ocak in pripady:
        d = vyradene(n)
        assert d and ocak in d, (n, d)

def test_mimo_sk_a_cena():
    assert vyradene("Mercedes ML 320 benzín+LPG", miesto="Česká republika")
    assert vyradene("Škoda Fabia 1.4 LPG", cena=250)
    assert vyradene("Škoda Fabia 1.4 LPG", cena=2500)

def test_splatky():
    t = "ŠKODA Kodiaq 1.5 TSi LPG ⭐TOP AKCIA = STAČÍ MAŤ 1.899€ + SPLÁTKA MAX 265€ MESAČNE"
    assert filters.splatkova_cena(t, None)
    assert filters.splatkova_cena("Ford Kuga FHEV hybrid", 2026)

def test_nechcem_motor_v_popise():
    # Astra bez objemu v názve, 1.6 je v popise -> preč
    assert filters.nechcem("Opel Astra LPG", "motor 1.6 16V, 74 kW")
    # Astra 1.4 v názve, v popise sa spomína 1.6 inde -> ostáva
    assert filters.nechcem("Opel Astra 1.4 LPG", "predtým som mal 1.6") is None

def test_lpg_detekcia():
    assert je_lpg_hybrid_elektro("Predám auto benzín + plyn")
    assert not je_lpg_hybrid_elektro("plynulý chod motora, plynový pedál")
    assert not je_lpg_hybrid_elektro("elektrické okná, klíma")
    assert not je_lpg_hybrid_elektro("LPG bolo odstránené, jazdí na benzín")

def test_extrakcia():
    assert najdi_km("Najazdené: 207 490 km") == 207490
    assert najdi_km("cca 154tis km") == 154000
    assert najdi_rok("r.v. 2001, STK do 8.2027") == 2001
    assert najdi_rok("STK/EK 10/2027") is None
    assert najdi_stk_ek("TK: 28. 08. 2027 ✅ EK: 18. 09. 2027") == ("08/2027", "09/2027")
    assert najdi_stk_ek("Stk ek do 2028/7") [0] is not None
    assert "hrdza / korózia" not in najdi_zavady("v zachovalom stave, bez hrdze, plne pojazdná")
    assert "nepojazdné" in najdi_zavady("Auto je nepojazdné, má poškodenú riadiacu jednotku.")
    assert odhadni_pohlavie("Jana Kováčová") == "žena"
    assert odhadni_pohlavie("Peter") == "muž"
    assert odhadni_pohlavie("AUTOPP") == "firma"


def test_vykon_a_objem():
    from bot import extract
    assert extract.najdi_motor("Objem motora: 1396 cm³ (1.4 CVVT) Výkon: 77,20 kW") == "1.4, 77 kW"
    assert extract.najdi_motor("1598 ccm, 74kw") == "1.6, 74 kW"
    assert extract.najdi_motor("motor 1,4 75 PS") == "1.4, 55 kW"


def test_vymenena_spojka_nie_je_chyba():
    from bot import extract
    assert extract.najdi_zavady("Novo vymenená kompletná spojka, spojka zaberá perfektne") == []
    assert "spojka na výmenu" in extract.najdi_zavady("spojka prekĺzava")


def test_nechcene_modely_od_filipa():
    from bot import filters
    assert filters.nechcem("Mercedes Benz C200 benzin+lpg")
    assert filters.nechcem("Altea XL")
    assert filters.nechcem("Kia Magentis 2.0L 106kw +LPG")
    assert filters.nechcem("Mercedes CLK 200 Cupe")
    assert filters.nechcem("Mazda 6 GY")
    assert filters.nechcem("Predam Mercedes-Benz", "Predam Mercedes-Benz W 208, CLK-200, 2L benzin")
    assert filters.nechcem("PREDÁM BENZÍN PLYN", "PREDÁM TÚTO OCTAVIU PLNE POJAZDNU")
    assert filters.nechcem("Škoda Felícia 1.3")
    assert filters.nechcem("Predam VW Golf 1.6 benzin+Lpg")
    assert not filters.nechcem("VW Golf 1.4 16V LPG")
    assert not filters.nechcem("Mazda 3 1.6")
    assert not filters.nechcem("Mercedes A 1.6 plyn benzín")
