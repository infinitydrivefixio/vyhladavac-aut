"""Doplní k inzerátu všetko, čo appka ukazuje: údaje z popisu, vzdialenosť, výhody/nevýhody, poznámky k modelu."""
import json
import os
import re
from datetime import datetime

from . import geo
from .extract import (bez_diakritiky, najdi_km, najdi_motor, najdi_pohon, najdi_prevodovku, najdi_rok,
                      najdi_stk_ek, najdi_zavady, odhadni_pohlavie)

_NOTES = None
FORUM_SUBOR = os.path.join(os.path.dirname(__file__), "forum_notes.json")


def poznamky_modelov():
    global _NOTES
    if _NOTES is None:
        with open(os.path.join(os.path.dirname(__file__), "model_notes.json"), encoding="utf-8") as f:
            _NOTES = json.load(f)
        # poznámky, ktoré nazbieral bot na fóra, majú prednosť pri texte „Čo hovoria majitelia“
        try:
            with open(FORUM_SUBOR, encoding="utf-8") as f:
                forum = json.load(f)
            for n in _NOTES:
                extra = forum.get(n["model"])
                if extra:
                    n["fora"] = extra.get("zhrnutie", n.get("fora"))
                    n["fora_zdroje"] = extra.get("zdroje", [])
        except (OSError, ValueError):
            pass
    return _NOTES


_GEN = None
_AUTA_INFO = None
_DIR = os.path.dirname(__file__)


def _nacitaj(nazov, prazdne):
    try:
        with open(os.path.join(_DIR, nazov), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return prazdne


def generacie():
    global _GEN, _AUTA_INFO
    if _GEN is None:
        _GEN = _nacitaj("generacie.json", [])
        _AUTA_INFO = _nacitaj("auta_info.json", {})
    return _GEN, _AUTA_INFO


def _objem_kw(motor):
    m = re.search(r"([0-4]\.\d)", motor or "")
    k = re.search(r"(\d{2,3}) kW", motor or "")
    return (float(m.group(1)) if m else None), (int(k.group(1)) if k else None)


def vseobecne_info(a):
    """Všeobecné informácie o modeli/generácii – oddelene od údajov z inzerátu."""
    gens, info = generacie()
    rucne = info.get(a.get("id"), {})
    gen = None
    if rucne.get("generacia"):
        gen = next((g for g in gens if g["id"] == rucne["generacia"]), None)
    if gen is None:
        t = bez_diakritiky(f"{a.get('nazov', '')} {(a.get('popis') or '')[:200]}")
        kand = [g for g in gens if re.search(g["vzor"], t) and not (g.get("nevzor") and re.search(g["nevzor"], t))]
        if a.get("rok"):
            kand = [g for g in kand if g["rok_od"] <= a["rok"] <= g["rok_do"]]
        if len(kand) == 1:
            gen = kand[0]
    if gen is None:
        return None
    objem, kw = _objem_kw(a.get("motor"))
    motory = [dict(x) for x in gen["benzin"]]
    zhoda = []
    def obj(x):
        mm = re.search(r"([0-9]\.[0-9])", x["motor"])
        return float(mm.group(1)) if mm else None
    if not objem and kw:
        zhoda = [x for x in motory if abs(x["kw"] - kw) <= 2]
    if objem:
        rovnaky = [x for x in motory if obj(x) is not None and abs(obj(x) - objem) < 0.06]
        if kw:
            zhoda = [x for x in rovnaky if abs(x["kw"] - kw) <= 2]
        if not zhoda and len(rovnaky) == 1:
            zhoda = rovnaky
        if not zhoda and not kw:
            zhoda = rovnaky
    # „1.4 MPI“ / „16V“ / „HTP“ v inzeráte zúži výber
    txt = bez_diakritiky(f"{a.get('nazov', '')} {a.get('popis') or ''}")
    for slovo in ("mpi", "16v", "htp", "8v", "12v", "tsi", "twinport"):
        if len(zhoda) > 1 and re.search(rf"(?<![a-z0-9]){slovo}(?![a-z0-9])", txt):
            uzsie = [x for x in zhoda if slovo in x["motor"].lower()]
            if uzsie:
                zhoda = uzsie
    for x in zhoda:
        x["tento"] = True
    if len(zhoda) == 1:
        z = zhoda[0]
        motor_text = f"{z['motor']} – {z['kw']} kW (≈ {z['ps']} k)" + (f", kód {z['kod']}" if z.get("kod") else "")
        isty = True
    elif zhoda:
        motor_text = "Jeden z týchto: " + ", ".join(f"{z['motor']} {z['kw']} kW" for z in zhoda)
        isty = False
    else:
        motor_text = None
        isty = False
    return {
        "id": gen["id"], "nazov": gen["nazov"], "generacia": gen["generacia"], "karoseria": gen.get("karoseria"),
        "benzin": motory, "nafta": gen.get("nafta"), "podobne": gen.get("podobne"), "zdroje": gen.get("zdroje", []),
        "motor": motor_text, "motor_isty": isty,
        "urcenie": rucne.get("urcenie") or ("podľa názvu a roku z inzerátu" if a.get("rok") else "podľa názvu z inzerátu"),
        "poznamka": rucne.get("poznamka"),
    }


def najdi_model(nazov, popis=""):
    t = bez_diakritiky(nazov)
    for n in poznamky_modelov():
        if re.search(n["vzor"], t):
            return n
    # skús aj začiatok popisu (keď je názov len „Predám“)
    t2 = bez_diakritiky((popis or "")[:200])
    for n in poznamky_modelov():
        if re.search(n["vzor"], t2):
            return n
    return None


def model_kluc(nazov):
    """'Opel Meriva 1.4 Benzin-LPG' -> 'opel meriva' (na skrývanie modelov v appke)"""
    slova = re.findall(r"[a-zA-ZáäčďéíĺľňóôŕšťúýžÁÄČĎÉÍĹĽŇÓÔŔŠŤÚÝŽ0-9\-']+", nazov or "")
    slova = [s for s in slova if bez_diakritiky(s) not in {"predam", "predám", "na", "predaj", "lpg", "benzin", "plyn"}]
    return bez_diakritiky(" ".join(slova[:2]))


def _rok_z_datumu(s):
    m = re.search(r"(20\d{2})\s*$", s or "")
    if not m:
        return None
    r = int(m.group(1))
    return r + 2000 if r < 100 else r


def obohat(a, geokoder=None):
    text = f"{a.get('nazov', '')}\n{a.get('popis') or a.get('popis_kratky') or ''}"
    a["rok"] = a.get("rok") or najdi_rok(text)
    a["km"] = a.get("km") or najdi_km(text)
    a["motor"] = a.get("motor") or najdi_motor(text)
    a["prevodovka"] = a.get("prevodovka") or najdi_prevodovku(text)
    a["pohon"] = najdi_pohon(text) or a.get("pohon")
    stk, ek = najdi_stk_ek(text)
    a["stk"], a["ek"] = a.get("stk") or stk, a.get("ek") or ek
    a["zavady"] = najdi_zavady(text)
    a["pohlavie"] = odhadni_pohlavie(a.get("predajca"))
    a["model_kluc"] = model_kluc(a.get("nazov"))

    if a.get("lat") is None and geokoder is not None:
        a["lat"], a["lon"] = geokoder.najdi(a.get("miesto"), a.get("psc"))
    a["km_od_ba"] = geo.km_od_domova(a.get("lat"), a.get("lon"))
    a["farba"] = geo.farba(a["km_od_ba"])

    m = najdi_model(a.get("nazov", ""), a.get("popis", ""))
    a["model"] = {k: m.get(k) for k in ("model", "prehlad", "vyhody", "nevyhody", "poruchy", "diely", "fora", "lpg",
                                        "zdroje", "aktualizovane") if m and m.get(k)} if m else None

    a["vseobecne"] = vseobecne_info(a)

    # výhody a nevýhody tohto konkrétneho inzerátu
    plus, minus = [], []
    teraz = datetime.now().year
    stk_rok = _rok_z_datumu(a["stk"]) if a.get("stk") and a["stk"] not in ("nová", "neplatná") else None
    if a.get("stk") == "nová" or (stk_rok and stk_rok >= teraz + 1):
        plus.append(f"Platná STK ({a['stk']})")
    elif a.get("stk") == "neplatná" or (stk_rok and stk_rok < teraz):
        minus.append("STK treba urobiť")
    if a.get("km") and a["km"] < 180000:
        plus.append(f"Na svoj vek menej km ({a['km']:,} km)".replace(",", " "))
    if a.get("km") and a["km"] > 300000:
        minus.append(f"Veľa najazdené ({a['km']:,} km)".replace(",", " "))
    t = bez_diakritiky(text)
    if re.search(r"(lpg|plyn)\w*[^.\n]{0,30}(zapisan|v tp|v technick)", t):
        plus.append("LPG zapísané v technickom preukaze")
    m2 = re.search(r"nadrz\w*[^.\n]{0,25}?(20[1-4]\d)", t)
    veta = ""
    if m2:
        zac = max(t.rfind(".", 0, m2.start()), t.rfind("\n", 0, m2.start())) + 1
        veta = t[zac:m2.end() + 40]
    if m2 and re.search(r"\bnov|menen|vymenen|montovan|osaden", veta):
        # rok, kedy bola nádrž nová/vymenená – platí 10 rokov
        do = int(m2.group(1)) + 10
        if do >= teraz + 2:
            plus.append(f"LPG nádrž vymenená {m2.group(1)} (platná do {do})")
        elif do <= teraz:
            minus.append(f"LPG nádrž treba vymeniť (platnosť {do})")
    elif m2:
        if int(m2.group(1)) >= teraz + 2:
            plus.append(f"LPG nádrž platná do {m2.group(1)}")
        elif int(m2.group(1)) <= teraz:
            minus.append(f"LPG nádrž treba vymeniť (platnosť {m2.group(1)})")
    if not any("nádrž vymenená" in x for x in plus) and re.search(r"nov\w* (lpg |plynov\w* )?nadrz|vymenen\w* (lpg |plyn\w* )?nadrz|nadrz\w* (bola )?(vy)?menen", t):
        plus.append("Nová LPG nádrž")
    if re.search(r"\b(1\.? ?majitel|prvy majitel)", t):
        plus.append("Prvý majiteľ")
    if re.search(r"servisn\w* knizk", t):
        plus.append("Servisná knižka")
    if re.search(r"klim", t):
        plus.append("Klimatizácia")
    if a.get("km_od_ba") is not None and a["km_od_ba"] <= 120:
        plus.append("Blízko Bratislavy")
    if a.get("km_od_ba") is not None and a["km_od_ba"] > 380:
        minus.append(f"Ďaleko – cca {a['km_od_ba']} km cesta")
    for z in a["zavady"]:
        minus.append(z[0].upper() + z[1:])
    a["vyhody_inzerat"] = plus
    a["nevyhody_inzerat"] = minus
    for k in ("_text",):
        a.pop(k, None)
    return a
