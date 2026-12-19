"""Upozornenia na iPhone/Android cez appku ntfy (zadarmo) a voliteľne cez Telegram."""
import os

import requests

NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
APP_URL = os.environ.get("APP_URL", "").rstrip("/")


def _odkaz(auto=None):
    if not APP_URL:
        return auto["url"] if auto else None
    return f"{APP_URL}/#auto/{auto['id']}" if auto else f"{APP_URL}/"


def _ntfy(titulok, sprava, klik=None, obrazok=None, tagy=None, priorita=3):
    if not NTFY_TOPIC:
        return False
    data = {"topic": NTFY_TOPIC, "title": titulok, "message": sprava, "priority": priorita}
    if klik:
        data["click"] = klik
    if obrazok and obrazok.startswith("http"):
        data["attach"] = obrazok
    if tagy:
        data["tags"] = tagy
    try:
        r = requests.post(NTFY_SERVER, json=data, timeout=20)
        return r.ok
    except requests.RequestException:
        return False


def _telegram(text, obrazok=None):
    if not (TELEGRAM_TOKEN and TELEGRAM_CHAT):
        return False
    try:
        if obrazok and obrazok.startswith("http"):
            r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto",
                              data={"chat_id": TELEGRAM_CHAT, "photo": obrazok, "caption": text[:1000]}, timeout=20)
            if r.ok:
                return True
        r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                          data={"chat_id": TELEGRAM_CHAT, "text": text, "disable_web_page_preview": "true"}, timeout=20)
        return r.ok
    except requests.RequestException:
        return False


def uvitanie(pocet):
    """Jednorazová správa, keď sa upozornenia prvýkrát zapnú."""
    return _ntfy("Upozornenia fungujú ✅",
                 f"Odteraz ti príde správa pri každom novom aute. Teraz je v appke {pocet} áut.",
                 klik=_odkaz(), tagy=["car"], priorita=4)


def popis_auta(a):
    riadky = [f"{a['cena']} € · {a.get('miesto') or 'miesto neuvedené'}"
              + (f" · {a['km_od_ba']} km od BA" if a.get("km_od_ba") is not None else "")]
    udaje = [str(x) for x in (a.get("rok"), f"{a['km']:,} km".replace(",", " ") if a.get("km") else None,
                              a.get("pohon")) if x]
    if udaje:
        riadky.append(", ".join(udaje))
    if a.get("zavady"):
        riadky.append("⚠ " + ", ".join(a["zavady"]))
    return "\n".join(riadky)


def nove_auto(a):
    text = popis_auta(a)
    foto = a.get("foto_notifikacia") or (a.get("fotky") or [None])[0]
    ok1 = _ntfy(f"🚗 {a['nazov']}", text, klik=_odkaz(a), obrazok=foto,
                tagy=["new"], priorita=4)
    ok2 = _telegram(f"🚗 Nové auto: {a['nazov']}\n{text}\n{_odkaz(a)}", foto)
    return ok1 or ok2


def prehlad(auta, nove_pocet):
    najlacnejsie = sorted(auta, key=lambda x: x.get("cena") or 99999)[:3]
    riadky = [f"{len(auta)} áut do 2 000 €" + (f", z toho {nove_pocet} nových od minulého prehľadu" if nove_pocet else "")]
    for a in najlacnejsie:
        riadky.append(f"• {a['nazov']} – {a['cena']} €, {a.get('miesto') or '?'}")
    text = "\n".join(riadky)
    ok1 = _ntfy("📋 Prehľad áut", text, klik=_odkaz(), tagy=["clipboard"], priorita=3)
    ok2 = _telegram(f"📋 Prehľad áut\n{text}\n{_odkaz() or ''}")
    return ok1 or ok2


def chyba(text):
    _ntfy("⚠️ Bot na autá má problém", text, klik=_odkaz(), priorita=2)
    _telegram(f"⚠️ Bot na autá má problém\n{text}")
