"""Vyťahovanie údajov z textu inzerátu (rok, km, STK, motor...)."""
import re
import unicodedata


def bez_diakritiky(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def cislo(text):
    """'1 599 €' -> 1599"""
    if text is None:
        return None
    m = re.search(r"\d[\d\s\.\u00a0]*", str(text))
    if not m:
        return None
    digits = re.sub(r"[^\d]", "", m.group(0))
    return int(digits) if digits else None


def najdi_cenu(text):
    m = re.search(r"(\d{1,3}(?:[\s\u00a0\.]\d{3})+|\d{2,6})\s*(?:€|eur\b|,-)", text or "", re.I)
    return cislo(m.group(1)) if m else None


def najdi_rok(text):
    t = text or ""
    m = re.search(r"(?:r\.?\s*v\.?|rok(?:\s+výroby|\s+vyroby)?|rv|r\.|výroba|vyroba|vyrobene|vyrobené)\s*[:\-]?\s*"
                  r"(?:\d{1,2}\s*[/\.]\s*)?((?:19[89]\d|20[0-3]\d))", t, re.I)
    if m:
        return int(m.group(1))
    from datetime import datetime
    teraz = datetime.now().year
    for m in re.finditer(r"\b(?:\d{1,2}/)?((?:19[89]\d|20[0-3]\d))\b(?!\s*(?:km|cm|ccm|€|eur|kw))", t, re.I):
        pred = t[max(0, m.start() - 25):m.start()].lower()
        if re.search(r"stk|\btk\b|\bek\b|emis|platn|nádrž|nadrz|do\s*$", pred):
            continue
        r = int(m.group(1))
        if r <= teraz:
            return r
    return None


def najdi_km(text):
    t = (text or "").replace("\u00a0", " ")
    # 207 490 km / 207.490 km / 207490km
    for m in re.finditer(r"(\d{1,3}(?:[ \.]\d{3})+|\d{4,7})\s*(?:km|kilometr)", t, re.I):
        n = cislo(m.group(1))
        if n and 1000 <= n <= 900000:
            return n
    # 212 tis. km / 212 tkm / 212tis
    m = re.search(r"(\d{2,3})\s*(?:tis\.?|tisíc|tisic|tkm|xxx)\s*(?:km)?", t, re.I)
    if m:
        return int(m.group(1)) * 1000
    m = re.search(r"najazden\w*\s*[:\-]?\s*(\d{1,3}(?:[ \.]\d{3})+|\d{4,7})", t, re.I)
    if m:
        n = cislo(m.group(1))
        if n and 1000 <= n <= 900000:
            return n
    return None


def najdi_motor(text):
    t = text or ""
    objem = None
    m = re.search(r"(?<![\d\.,])([0-4][\.,]\d)\s*(?:l\b|i\b|mpi|16v|8v|benz|htp|fsi|tsi|vvt|cvvt|dohc|sohc|ecotec|lpg|\b)", t, re.I)
    if m:
        objem = m.group(1).replace(",", ".")
    else:
        # objem v cm³, napr. „1396 cm³“ alebo „1598 ccm“ → 1.4 / 1.6
        m = re.search(r"(?<!\d)(\d{3,4})\s*(?:cm3|cm³|ccm|cm\^3|kubik)", t, re.I)
        if m and 600 <= int(m.group(1)) <= 4000:
            objem = f"{int(m.group(1)) / 1000:.1f}"
    kw = None
    # „77,20 kW“ = 77 kW (nie 20); berieme celé číslo pred desatinnou čiarkou
    for m in re.finditer(r"(?<![\d\.,])(\d{2,3})(?:[\.,]\d{1,2})?\s*kw\b", t, re.I):
        if 25 <= int(m.group(1)) <= 300:
            kw = m.group(1)
            break
    if not kw:
        m = re.search(r"(?<![\d\.,])(\d{2,3})\s*(?:ps|hp|koní|koni|konskych|k\.s\.)\b", t, re.I)
        if m and 35 <= int(m.group(1)) <= 400:
            kw = str(round(int(m.group(1)) * 0.7355))
    casti = []
    if objem:
        casti.append(objem)
    if kw:
        casti.append(f"{kw} kW")
    return ", ".join(casti) if casti else None


def najdi_pohon(text):
    t = bez_diakritiky(text)
    if re.search(r"\blpg\b|benzin\s*\+\s*plyn|\bna plyn\b|\bplyn\b|\+ ?plyn|plynom", t):
        return "benzín + LPG"
    if re.search(r"plug[- ]?in", t):
        return "plug-in hybrid"
    if re.search(r"\bhybrid", t):
        return "hybrid"
    if re.search(r"elektromobil|elektromotor|\bev\b|plne elektrick|100\s*% elektr|elektricke auto|elektro auto|\bbev\b", t):
        return "elektro"
    return None


def je_lpg_hybrid_elektro(text):
    t = bez_diakritiky(text)
    if re.search(r"(bez|odmontovan\w*|odstranen\w*|demontovan\w*|vymontovan\w*)\s+(lpg|plyn)", t) or \
            re.search(r"(lpg|plyn)\w*\s+(bol[oa]?\s+|je\s+)?(odmontovan|odstranen|demontovan|vymontovan)", t):
        # LPG bolo odstránené – nie je to auto na plyn
        if not re.search(r"\blpg\b.{0,40}(funkcn|platn|zapisan)", t):
            return False
    return najdi_pohon(text) is not None


def najdi_prevodovku(text):
    t = bez_diakritiky(text)
    if re.search(r"automat|dsg|tiptronic|cvt|\bat\b", t):
        return "automat"
    m = re.search(r"(\d)\s*-?\s*(?:st\.?|stupn\w*|rychlost\w*)\s*(?:manual|prevod)|manual\w*\s*(\d)\s*-?\s*st|\bm(\d)\b", t)
    if m:
        st = next(g for g in m.groups() if g)
        return f"manuál {st}-st."
    if re.search(r"manual|manuál|rucna|ručná", t):
        return "manuál"
    return None


def _datum_po(slovo, text):
    m = re.search(slovo + r"[^\n]{0,25}?(\d{1,2}\s*[\./]\s*\d{1,2}\s*[\./]\s*(?:20)?\d{2}\b|"
                  r"\d{1,2}\s*[/\.\-]\s*(?:20)?\d{2}\b|20\d{2}\b)", text, re.I)
    if not m:
        return None
    casti = re.findall(r"\d+", m.group(1))
    if len(casti) == 3:          # 28. 08. 2027 -> 08/2027
        mes, rok = casti[1], casti[2]
    elif len(casti) == 2:        # 10/2027, 8.2027, 07/27
        mes, rok = casti
    else:
        return casti[0]
    rok = "20" + rok if len(rok) == 2 else rok
    return f"{int(mes):02d}/{rok}" if 1 <= int(mes) <= 12 else rok


def najdi_stk_ek(text):
    t = text or ""
    stk = _datum_po(r"\b(?:STK|TK)\b", t)
    ek = _datum_po(r"\b(?:EK|emisn\w*|emisie)\b", t)
    if not stk and re.search(r"nov[áa]\s+(?:stk|tk)", t, re.I):
        stk = "nová"
    if not ek and re.search(r"nov[áa]\s+(?:ek|emisn)", t, re.I):
        ek = "nová"
    if not stk and re.search(r"\b(?:stk|tk)\b[^.\n]{0,20}(?:neplatn|prepadnut|chyba|nema)", t, re.I):
        stk = "neplatná"
    if not ek and re.search(r"\bek\b[^.\n]{0,20}(?:neplatn|prepadnut|nema|potrebn)", t, re.I):
        ek = "neplatná"
    return stk, ek


ZAVADY = [
    (r"nepojazdn", "nepojazdné"),
    (r"po[sš]koden\w* motor|motor\w* po[sš]koden|zadret|klepe|klepanie", "problém s motorom"),
    (r"havarovan|po havarii|po nehode|bur[aá]?n", "havarované / po nehode"),
    (r"hrdz|kor[oó]z", "hrdza / korózia"),
    (r"prevodovk\w*[^.\n]{0,25}(zle|chyb|piskot|hucí|huci|nejde|nefunk)", "problém s prevodovkou"),
    (r"spojk\w*[^.\n]{0,25}(zle|chyb|prekluz|preklz|na vymenu|treba|vymenit|nezabera|slabo|smrdi)|(treba|potrebuje|bude treba)[^.\n]{0,20}spojk", "spojka na výmenu"),
    (r"dočasne vyraden|docasne vyraden|odhl[aá]sen|vyraden\w* z evidencie", "dočasne vyradené / odhlásené"),
    (r"(stk|ek)[^.\n]{0,15}(prepadnut|neplatn)|prepadnut\w*\s+(stk|ek)", "prepadnutá STK/EK"),
    (r"nefunk", "niečo nefunguje (pozri popis)"),
    (r"svieti (check|kontrolk)|check engine|kontrolka motora", "svieti kontrolka"),
    (r"chyba|závad|zavad|treba (vymeni|opravi|spravi)", "uvedené chyby (pozri popis)"),
    (r"bez dokladov|bez tp|bez techni", "bez dokladov"),
]


def najdi_zavady(text):
    povodny = bez_diakritiky(text)
    # "bez hrdze", "žiadne chyby", "nemá závady" nie sú chyby
    t = re.sub(r"\b(bez|ziadn\w*|nema\w*|nijak\w*)\s+(\w+[\s,\.;]*){1,2}", " ", povodny)
    najdene = []
    for vzor, popis in ZAVADY:
        zdroj = povodny if popis == "bez dokladov" else t
        if re.search(bez_diakritiky(vzor), zdroj) and popis not in najdene:
            najdene.append(popis)
    return najdene


ZENSKE_MUZSKE_VYNIMKY = {"nikola", "luka", "sasa", "saša", "jirka", "honza", "misa", "miša", "ilja", "kuba"}


def odhadni_pohlavie(meno):
    """Odhad z mena predajcu: 'žena', 'muž', 'firma' alebo None."""
    if not meno:
        return None
    m = meno.strip()
    low = bez_diakritiky(m)
    if re.search(r"s\.?\s?r\.?\s?o|a\.\s?s\.|auto|car|motor|servis|bazar|bazár|predaj|group|trade|\d", low) or \
            (m.isupper() and len(m) > 3 and " " not in m):
        return "firma"
    slova = [s for s in re.split(r"[\s\.\-_]+", low) if s]
    if not slova:
        return None
    if any(s.endswith("ova") or s.endswith("ska") or s.endswith("cka") for s in slova[1:]):
        return "žena"
    prve = slova[0]
    if prve in ZENSKE_MUZSKE_VYNIMKY:
        return None
    if len(prve) >= 3 and prve.endswith("a"):
        return "žena"
    if len(prve) >= 3 and prve.isalpha():
        return "muž"
    return None
