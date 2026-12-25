#!/usr/bin/env python3
"""Aggiorna mix-lista.js e le copertine mix-cop-*.webp da mixcloud.com/hempermusic.
Lo lancia ogni giorno GitHub (.github/workflows/mix.yml). Serve "cwebp" (pacchetto webp).
Se Mixcloud non risponde o l'elenco e' vuoto non cambia niente."""
import hashlib, json, os, re, subprocess, sys, tempfile, urllib.request
from urllib.parse import urlparse

UTENTE = "hempermusic"
FILE = "mix-lista.js"
QUI = os.path.dirname(os.path.abspath(__file__))

def scarica(url, massimo):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(r, timeout=30) as f:
        dati = f.read(massimo + 1)
    if len(dati) > massimo:
        raise ValueError("file troppo grande: " + url)
    return dati

def durata(s):
    o, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{o}:{m:02}:{s:02}" if o else f"{m}:{s:02}"

def leggi_vecchi():
    try:
        t = open(os.path.join(QUI, FILE), encoding="utf8").read()
        return {m["feed"]: m for m in json.loads(t[t.index("["):t.rindex("]") + 1])}
    except (OSError, ValueError):
        return {}

def copertina(url, nome):
    if urlparse(url).scheme != "https" or not urlparse(url).hostname.endswith(".mixcloud.com"):
        raise ValueError("indirizzo copertina inatteso: " + url)
    with tempfile.TemporaryDirectory() as d:
        sorgente, uscita = os.path.join(d, "a"), os.path.join(d, "b.webp")
        open(sorgente, "wb").write(scarica(url, 15_000_000))
        subprocess.run(["cwebp", "-quiet", "-q", "78", "-resize", "800", "800", sorgente, "-o", uscita], check=True)
        open(os.path.join(QUI, nome), "wb").write(open(uscita, "rb").read())

def main():
    dati = json.loads(scarica(f"https://api.mixcloud.com/{UTENTE}/cloudcasts/?limit=100", 5_000_000)).get("data") or []
    if not dati:
        sys.exit("Mixcloud non ha dato nessun mix: non cambio niente")
    vecchi, lista = leggi_vecchi(), []
    for c in sorted(dati, key=lambda c: c["created_time"], reverse=True):
        feed = c["key"]
        if not feed.startswith(f"/{UTENTE}/"):
            continue
        slug = feed.strip("/").split("/")[-1]
        pulito = re.sub(r"[^a-z0-9-]", "", slug.lower())
        if pulito != slug:
            pulito += "-" + hashlib.sha1(slug.encode()).hexdigest()[:6]
        nome = f"mix-cop-{pulito}.webp"
        foto = c["pictures"].get("1024wx1024h") or c["pictures"]["extra_large"]
        v = vecchi.get(feed)
        if not v or v.get("foto") != foto or not os.path.exists(os.path.join(QUI, nome)):
            try:
                copertina(foto, nome)
                print("copertina:", nome)
            except Exception as e:      # il mix si aggiunge lo stesso, con la foto di sempre
                print("copertina non riuscita:", nome, e)
                if not os.path.exists(os.path.join(QUI, nome)):
                    nome, foto = "mix-hemper-live-web.webp", ""
                elif v:
                    foto = v.get("foto", "")
        lista.append({"feed": feed, "titolo": re.sub(r"\s+-\s+", " – ", c["name"]).strip(),
                      "durata": durata(int(c["audio_length"])), "cop": nome, "foto": foto})
    testo = ("/* Elenco dei mix, dal piu' recente. Lo scrive da solo aggiorna-mix.py: non modificarlo a mano. */\n"
             "window.MIX_SITO = " + json.dumps(lista, ensure_ascii=False, indent=1) + ";\n")
    p = os.path.join(QUI, FILE)
    if os.path.exists(p) and open(p, encoding="utf8").read() == testo:
        print("nessuna novita'")
        return
    open(p, "w", encoding="utf8").write(testo)
    print("mix in elenco:", len(lista))

main()
