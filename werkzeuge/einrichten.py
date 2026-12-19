"""Legt die Data Tables des Prototyps an, füllt sie mit den erfundenen Daten und legt das Credential an.

Aufruf (n8n muss laufen):  python3 -I werkzeuge/einrichten.py [--neu]
--neu löscht vorhandene Tabellen gleichen Namens vorher (Ausgangszustand für eine Vorführung).
Der API-Schlüssel von n8n steht in .n8n-daten/api-key.txt (nicht im Repository).
Das Credential für Anthropic entsteht beim ersten Lauf aus der Umgebungsvariablen ANTHROPIC_API_KEY;
n8n speichert es verschlüsselt, die Kennung landet in .n8n-daten/credential.json.
"""

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BASIS = "http://127.0.0.1:5678/api/v1"
ORDNER = Path(__file__).resolve().parent.parent
if not (ORDNER / ".n8n-daten" / "api-key.txt").exists():
    raise SystemExit(".n8n-daten/api-key.txt fehlt: vorher werkzeuge/instanz.py ausführen")
SCHLUESSEL = (ORDNER / ".n8n-daten" / "api-key.txt").read_text().strip()

S, N, B, D = "string", "number", "boolean", "date"
TABELLEN = {
    "ereignisse": [
        ("ereignis_id", S), ("kontakt_id", S), ("quelle", S), ("quell_id", S),
        ("zeitpunkt", D), ("verfasser", S), ("sprache", S), ("text", S), ("hash", S),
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
        ("naechster_termin", D), ("uebersicht", S), ("uebersicht_stand", D), ("uebersicht_termin", D),
        ("rueckmeldung", S), ("rueckmeldung_grund", S), ("rueckmeldung_am", D),
        ("uebersicht_gemeldet", B),
    ],
    "sicherheitshinweise": [
        ("ereignis_id", S), ("kontakt_id", S), ("quelle", S), ("eingang", D),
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


def anfrage(methode: str, pfad: str, daten: Any = None) -> Any:
    koerper = json.dumps(daten).encode() if daten is not None else None
    req = urllib.request.Request(
        BASIS + pfad, data=koerper, method=methode,
        headers={"X-N8N-API-KEY": SCHLUESSEL, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as antwort:
            inhalt = antwort.read()
            return json.loads(inhalt) if inhalt else None
    except urllib.error.HTTPError as fehler:
        raise SystemExit(f"{methode} {pfad}: {fehler.code} {fehler.read().decode()[:400]}") from None


def lade(name: str) -> list[dict[str, Any]]:
    return json.loads((ORDNER / "daten" / f"{name}.json").read_text())


def inhalt_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def main() -> int:
    neu = "--neu" in sys.argv
    if not (ORDNER / ".n8n-daten" / "credential.json").exists() and not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY fehlt: beim ersten Lauf nötig, damit das Credential entsteht")
    vorhanden = {t["name"]: t["id"] for t in anfrage("GET", "/data-tables?limit=100")["data"]}
    ids = {}
    for name, spalten in TABELLEN.items():
        if name in vorhanden and neu:
            anfrage("DELETE", f"/data-tables/{vorhanden.pop(name)}")
        if name in vorhanden:
            ids[name] = vorhanden[name]
            print(f"{name}: vorhanden, übersprungen")
            continue
        tabelle = anfrage("POST", "/data-tables", {
            "name": name, "columns": [{"name": n, "type": t} for n, t in spalten],
        })
        ids[name] = tabelle["id"]
        print(f"{name}: angelegt ({tabelle['id']})")

        zeilen = []
        if name == "ereignisse":
            for e in lade("ereignisse"):
                zeilen.append({**e, "quell_id": e["ereignis_id"], "hash": inhalt_hash(e["text"]),
                               "sicherheit_status": "", "sicherheit_begruendung": "",
                               "sicherheit_auszug": "", "sicherheit_geprueft_am": None,
                               "verarbeitet_am": None, "entfernt_am": None})
        elif name in ("crm_meetings", "kontakte"):
            zeilen = lade(name)
        elif name == "zustand":
            zeilen = [{"schluessel": "meetings_wasserzeichen", "wert": "2026-01-01T00:00:00+00:00"}]
        if zeilen:
            ergebnis = anfrage("POST", f"/data-tables/{ids[name]}/rows", {"data": zeilen})
            print(f"  {len(zeilen)} Zeilen eingefügt: {ergebnis}")

    (ORDNER / ".n8n-daten" / "tabellen.json").write_text(json.dumps(ids, indent=2))
    print("Kennungen in .n8n-daten/tabellen.json")
    credential_anlegen()
    return 0


def credential_anlegen() -> None:
    datei = ORDNER / ".n8n-daten" / "credential.json"
    if datei.exists():
        print("Credential: vorhanden, übersprungen")
        return
    schluessel = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not schluessel:
        raise SystemExit("ANTHROPIC_API_KEY fehlt: einmal mit gesetzter Variable aufrufen, danach nicht mehr")
    ergebnis = anfrage("POST", "/credentials", {
        "name": "Anthropic", "type": "anthropicApi", "data": {"apiKey": schluessel},
    })
    datei.write_text(json.dumps({"id": ergebnis["id"]}, indent=2))
    print(f"Credential angelegt ({ergebnis['id']}), Kennung in .n8n-daten/credential.json")


if __name__ == "__main__":
    sys.exit(main())
