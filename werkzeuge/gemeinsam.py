"""Was mehrere Werkzeuge brauchen: Adresse von n8n, API-Aufruf, Ablage und die festen Listen.

Kein eigener Aufruf. Die Werkzeuge laufen mit python3 -I, das den Ordner des Skripts nicht in den
Suchpfad aufnimmt; jedes hängt ihn deshalb selbst an, bevor es dieses Modul importiert.
"""

import argparse
import http.client
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

ORDNER = Path(__file__).resolve().parent.parent
# Schlüssel und Kennungen der eigenen Instanz. Die Datenbank von n8n liegt im Docker-Volume, nicht hier.
DATEN = ORDNER / ".n8n-daten"
FRIST = 30  # Sekunden je Anfrage an n8n


def port() -> int:
    """Der Port steht nur in docker-compose.yml. Wer ihn dort ändert, ändert ihn für alle Werkzeuge."""
    datei = ORDNER / "docker-compose.yml"
    treffer = re.findall(r'^\s*-\s*"127\.0\.0\.1:(\d+):5678"', datei.read_text(encoding="utf-8"), re.MULTILINE)
    if len(treffer) != 1:
        raise SystemExit(f'{datei.name}: genau eine Zeile - "127.0.0.1:<Port>:5678" erwartet, gefunden: {len(treffer)}')
    return int(treffer[0])


ADRESSE = f"http://127.0.0.1:{port()}"
API = f"{ADRESSE}/api/v1"
WEBHOOK = f"{ADRESSE}/webhook/"

# ---------------------------------------------------------------- feste Listen

S, N, B, D = "string", "number", "boolean", "date"
TABELLEN = {
    "ereignisse": [
        ("ereignis_id", S), ("kontakt_id", S), ("quelle", S), ("quell_id", S),
        ("zeitpunkt", D), ("verfasser", S), ("sprache", S), ("text", S), ("hash", S),
        # sicherheit_status: leer (noch nicht geprüft), eine Kategorie oder GESCHEITERT. Als geprüft gilt ein
        # Ereignis nur mit sicherheit_geprueft_am; bei GESCHEITERT steht der Grund in sicherheit_begruendung.
        ("sicherheit_status", S), ("sicherheit_begruendung", S), ("sicherheit_auszug", S),
        ("sicherheit_geprueft_am", D), ("verarbeitet_am", D), ("entfernt_am", D),
    ],
    # Nachbildung der Termine im CRM: status Planned, Held oder Not Held; geloescht_am steht für den
    # Lösch-Webhook des CRM (eine REST-API liefert gelöschte Datensätze meist nicht mehr)
    "crm_meetings": [
        ("meeting_id", S), ("kontakt_id", S), ("zeitpunkt", D), ("status", S), ("titel", S),
        ("notizen", S), ("geaendert_am", D), ("geloescht_am", D),
    ],
    "kontakte": [
        ("kontakt_id", S), ("name", S), ("rolle", S), ("ort", S), ("markt", S),
        ("inhaber_rep", S), ("rep_sprache", S), ("einwilligung", B),
        # uebersicht_ereignisse: welche Ereignisse in welcher Fassung in der Übersicht stecken (JSON). Daran,
        # nicht an der Uhrzeit, erkennen die Abläufe 3 und 4, ob sie noch aktuell ist.
        ("naechster_termin", D), ("uebersicht", S), ("uebersicht_stand", D), ("uebersicht_termin", D),
        ("uebersicht_ereignisse", S),
        ("rueckmeldung", S), ("rueckmeldung_grund", S), ("rueckmeldung_am", D),
        ("uebersicht_gemeldet", B),
    ],
    "sicherheitshinweise": [
        # ereignis_id und hash zusammen: ein Hinweis je Fassung einer Nachricht
        ("ereignis_id", S), ("hash", S), ("kontakt_id", S), ("quelle", S), ("eingang", D),
        ("kategorie", S), ("begruendung", S), ("auszug", S), ("status", S),
    ],
    "laeufe": [
        ("ablauf", S), ("start", D), ("ende", D), ("kontakte", N), ("ereignisse", N),
        ("ergebnis", S),
    ],
    "alarme": [
        ("zeitpunkt", D), ("ablauf", S), ("art", S), ("prioritaet", S), ("meldung", S),
    ],
    "zustand": [("schluessel", S), ("wert", S)],
}

# Kategorien des Kontrollpunkts, alphabetisch wie im Prompt
KATEGORIEN = ("besondere_situation", "keine", "nebenwirkung", "produktbeschwerde", "unklar")
GESCHEITERT = "gescheitert"  # das Modell hat keine verwertbare Einordnung geliefert, ein Mensch muss ran

# Gründe der Rückmeldung mit ihrer Beschriftung auf der Kontaktseite
GRUENDE = {"stimmt_nicht": "Incorrect", "fehlt": "Something missing", "veraltet": "Outdated",
           "gehoert_nicht_hinein": "Shouldn't be in here"}
TICKET_ZEICHEN = 2000  # so viel einer Beschreibung speichert Ablauf 5


# ---------------------------------------------------------------- Kommandozeile und Ablage

def parser(beschreibung: str | None) -> argparse.ArgumentParser:
    """--help zeigt den Kopf des Skripts; unbekannte Optionen weist argparse mit Exit-Code 2 ab."""
    return argparse.ArgumentParser(description=beschreibung, formatter_class=argparse.RawDescriptionHelpFormatter,
                                   allow_abbrev=False)  # sonst zählt --ne als --neu


def ersetze(ziel: Path, text: str, rechte: int = 0o644) -> None:
    """Schreibt die Datei in einem Schritt neu: Ein Abbruch hinterlässt die alte Fassung oder keine."""
    ziel = ziel.resolve()
    fd, name = tempfile.mkstemp(dir=ziel.parent, prefix=f".{ziel.name}.", suffix=".neu")
    neu = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(text)
        neu.chmod(rechte)
        neu.replace(ziel)
    finally:
        neu.unlink(missing_ok=True)


def lies(name: str, werkzeug: str) -> str:
    """Eine Datei aus .n8n-daten/. Fehlt sie oder ist sie leer, nennt die Meldung das Werkzeug davor."""
    datei = DATEN / name
    text = datei.read_text(encoding="utf-8").strip() if datei.exists() else ""
    if not text:
        raise SystemExit(f".n8n-daten/{name} fehlt oder ist leer: vorher werkzeuge/{werkzeug} ausführen")
    return text


# ---------------------------------------------------------------- Aufrufe an n8n

def oeffnen(anfrage_: urllib.request.Request, oeffner: Callable[..., Any] = urllib.request.urlopen) -> bytes:
    """Schickt eine Anfrage an n8n und übersetzt jeden Fehlschlag in eine Meldung für den Bediener."""
    wohin = f"{anfrage_.get_method()} {urllib.parse.urlsplit(anfrage_.full_url).path}"
    try:
        with oeffner(anfrage_, timeout=FRIST) as antwort:
            return bytes(antwort.read())
    except urllib.error.HTTPError as fehler:
        text = fehler.read().decode(errors="replace")[:800]
        rat = " (passt .n8n-daten/api-key.txt zu dieser Instanz?)" if fehler.code == 401 else ""
        raise SystemExit(f"{wohin}: {fehler.code} {text}{rat}") from None
    except (OSError, http.client.HTTPException) as fehler:
        raise SystemExit(f"n8n antwortet nicht unter {ADRESSE} ({wohin}: {fehler}). "
                         "Läuft es? Start: docker compose up -d, Protokoll: docker compose logs n8n") from None


def anfrage(methode: str, pfad: str, daten: Any = None) -> Any:
    """Ein Aufruf der öffentlichen API mit dem Schlüssel aus .n8n-daten/api-key.txt."""
    koerper = json.dumps(daten).encode() if daten is not None else None
    inhalt = oeffnen(urllib.request.Request(
        API + pfad, data=koerper, method=methode,
        headers={"X-N8N-API-KEY": lies("api-key.txt", "instanz.py"), "Content-Type": "application/json"}))
    return json.loads(inhalt) if inhalt else None


def alle(pfad: str) -> list[dict[str, Any]]:
    """Alle Einträge einer Liste. Die API liefert höchstens 250 je Seite und nennt die nächste in nextCursor."""
    eintraege: list[dict[str, Any]] = []
    marke = ""
    while True:
        seite = anfrage("GET", f"{pfad}?limit=100" + (f"&cursor={urllib.parse.quote(marke)}" if marke else ""))
        eintraege += seite["data"]
        marke = seite.get("nextCursor") or ""
        if not marke:
            return eintraege


def kennungen() -> dict[str, str]:
    """Kennungen der Data Tables, von einrichten.py abgelegt."""
    ids: dict[str, str] = json.loads(lies("tabellen.json", "einrichten.py"))
    if fehlend := [n for n in TABELLEN if n not in ids]:
        raise SystemExit(f"Einrichtung unvollständig, es fehlt: {', '.join(fehlend)}. "
                         "Vorher werkzeuge/einrichten.py ausführen")
    return ids


def zeilen(tabelle: str) -> list[dict[str, Any]]:
    return alle(f"/data-tables/{kennungen()[tabelle]}/rows")


def spalten_passen(name: str, tabelle: dict[str, Any]) -> bool:
    return {(s["name"], s["type"]) for s in tabelle["columns"]} >= set(TABELLEN[name])


def webhook_kopf() -> tuple[str, str]:
    """Name und Wert der Kopfzeile, die jeder Webhook verlangt; die Datei passt so zu curl -H @datei."""
    name, _, wert = lies("webhook-kopf.txt", "einrichten.py").partition(": ")
    return name, wert
