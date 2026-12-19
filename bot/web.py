"""Sťahovanie stránok – slušne, s pauzami, aby nás weby neblokovali."""
import random
import time

import requests

HLAVICKY = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "sk-SK,sk;q=0.9,cs;q=0.8,en;q=0.5",
}


class Web:
    def __init__(self, pauza=(1.0, 2.2)):
        self.s = requests.Session()
        self.s.headers.update(HLAVICKY)
        self.pauza = pauza
        self.posledne = 0.0
        self.pocet = 0
        self.chyby = []

    def stiahni_binarne(self, url, referer=None):
        """Stiahne obrázok. Vráti bajty alebo None."""
        cakaj = 0.25 - (time.time() - self.posledne)
        if cakaj > 0:
            time.sleep(cakaj)
        hlavicky = {"Accept": "image/avif,image/webp,image/*,*/*;q=0.8"}
        if referer:
            hlavicky["Referer"] = referer
        for pokus in range(2):
            try:
                r = self.s.get(url, headers=hlavicky, timeout=25)
                self.posledne = time.time()
                if r.status_code == 200 and r.content:
                    return r.content
                if r.status_code in (403, 404, 410):
                    return None
            except requests.RequestException:
                pass
            time.sleep(2)
        return None

    def stiahni(self, url, params=None):
        cakaj = random.uniform(*self.pauza) - (time.time() - self.posledne)
        if cakaj > 0:
            time.sleep(cakaj)
        for pokus in range(3):
            try:
                r = self.s.get(url, params=params, timeout=25)
                self.posledne = time.time()
                self.pocet += 1
                if r.status_code == 200:
                    r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
                    return r.text
                if r.status_code in (403, 429):
                    self.chyby.append(f"{url} – web nás zablokoval (kód {r.status_code})")
                    return None
                if r.status_code == 404:
                    return None
            except requests.RequestException as e:
                if pokus == 2:
                    self.chyby.append(f"{url} – nedá sa pripojiť ({type(e).__name__})")
            time.sleep(3 * (pokus + 1))
        return None
