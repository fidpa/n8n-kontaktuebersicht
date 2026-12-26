"""Legt die Data Tables des Prototyps an, füllt sie mit den erfundenen Daten und legt die Credentials an.

Aufruf (n8n läuft, instanz.py ist gelaufen):  python3 -I werkzeuge/einrichten.py [--neu]
Ohne Option bleiben fertige Tabellen, wie sie sind; was ein abgebrochener Lauf halb hinterließ, wird fertig.
--neu setzt alle Tabellen auf den Testsatz zurück (Ausgangszustand für eine Vorführung). ALLE Zeilen gehen
dabei verloren. Die Tabellen behalten ihre Kennung, die Abläufe laufen also weiter. Nur wenn sich ihre Spalten
mit einer neuen Version geändert haben, entstehen sie neu; dann sagt das Skript, dass ablaeufe.py folgen muss.

Zwei Credentials entstehen beim ersten Lauf, n8n speichert sie verschlüsselt:
- Anthropic aus der Umgebungsvariablen ANTHROPIC_API_KEY. Ist sie bei einem späteren Lauf gesetzt, ersetzt ihr
  Wert den gespeicherten Schlüssel.
- Der Schlüssel der Webhooks, ein Zufallswert. Er steht als fertige Kopfzeile in .n8n-daten/webhook-kopf.txt
  (Rechte 600), für curl und für die Seiten aus ansicht.py.

Exit-Codes: 0 eingerichtet, 1 gescheitert (mit Meldung), 2 falscher Aufruf.
"""

import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parent))
from gemeinsam import (  # noqa: E402  erst nach dem Suchpfad
    DATEN,
    ORDNER,
    TABELLEN,
    alle,
    anfrage,
    ersetze,
    lies,
    parser,
    spalten_passen,
)

KOPF = "X-Webhook-Schluessel"


def lade(name: str) -> list[dict[str, Any]]:
    inhalt = json.loads((ORDNER / "daten" / f"{name}.json").read_text(encoding="utf-8"))
    if not inhalt:
        raise SystemExit(f"daten/{name}.json enthält keinen Eintrag")
    return list(inhalt)


def testsatz() -> dict[str, list[dict[str, Any]]]:
    """Startzeilen je Tabelle. Gelesen wird alles, bevor sich in n8n etwas ändert."""
    ereignisse = [{**e, "quell_id": e["ereignis_id"],
                   "hash": hashlib.sha256(e["text"].encode()).hexdigest()[:16],
                   "sicherheit_status": "", "sicherheit_begruendung": "", "sicherheit_auszug": "",
                   "sicherheit_geprueft_am": None, "verarbeitet_am": None, "entfernt_am": None}
                  for e in lade("ereignisse")]
    return {"ereignisse": ereignisse, "crm_meetings": lade("crm_meetings"), "kontakte": lade("kontakte"),
            "zustand": [{"schluessel": "meetings_wasserzeichen", "wert": "2026-01-01T00:00:00+00:00"}]}


def json_datei(name: str) -> dict[str, str]:
    datei = DATEN / name
    text = datei.read_text(encoding="utf-8").strip() if datei.exists() else ""
    return dict(json.loads(text)) if text else {}


def tabellen_anlegen(neu: bool) -> bool:
    """Legt an, was fehlt. tabellen.json nennt nur fertig gefüllte Tabellen. Rückgabe: Kennungen geändert?"""
    startzeilen = testsatz()
    vorhanden = {t["name"]: t for t in alle("/data-tables")}
    fertig = json_datei("tabellen.json")
    vorher = dict(fertig)
    in_arbeit = DATEN / "in-arbeit.txt"  # Kennung der Tabelle, die gerade gefüllt wird
    angefangen = in_arbeit.read_text(encoding="utf-8") if in_arbeit.exists() else ""

    def ablegen() -> None:
        ersetze(DATEN / "tabellen.json", json.dumps(fertig, indent=2) + "\n")

    for name, spalten in TABELLEN.items():
        tabelle = vorhanden.get(name)
        if tabelle and not spalten_passen(name, tabelle):
            if not neu:
                raise SystemExit(f"Der Tabelle {name} fehlen Spalten dieser Version. Mit --neu entsteht sie neu, "
                                 "ihre Zeilen gehen dabei verloren")
            fertig.pop(name, None)
            ablegen()
            anfrage("DELETE", f"/data-tables/{tabelle['id']}")
            tabelle = None
        if tabelle and not neu and fertig.get(name) == tabelle["id"]:
            print(f"{name}: vorhanden, übersprungen")
            continue
        if tabelle:
            kennung = tabelle["id"]
            belegt = anfrage("GET", f"/data-tables/{kennung}/rows?limit=1")["data"]
            if belegt and not neu and kennung != angefangen:
                raise SystemExit(f"Die Tabelle {name} enthält Zeilen, die nicht aus einem Lauf dieses Skripts "
                                 "stammen. --neu ersetzt sie durch den Testsatz")
        else:
            kennung = anfrage("POST", "/data-tables", {
                "name": name, "columns": [{"name": n, "type": t} for n, t in spalten]})["id"]
            belegt = []
        ersetze(in_arbeit, kennung)
        if fertig.pop(name, None):
            ablegen()
        if belegt:
            anfrage("DELETE", f"/data-tables/{kennung}/rows/clear")
        zeilen = startzeilen.get(name, [])
        if zeilen:
            anfrage("POST", f"/data-tables/{kennung}/rows", {"data": zeilen})
        fertig[name] = kennung
        ablegen()
        print(f"{name}: {'zurückgesetzt' if tabelle else 'angelegt'} ({kennung}), {len(zeilen)} Zeilen")
    in_arbeit.unlink(missing_ok=True)
    return fertig != vorher


def credentials_anlegen() -> bool:
    """Rückgabe: Ist eine Kennung dazugekommen, die die Abläufe noch nicht kennen?"""
    ids = json_datei("credential.json")
    schluessel = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    vorher = dict(ids)
    if "id" not in ids:
        ids["id"] = anfrage("POST", "/credentials", {
            "name": "Anthropic", "type": "anthropicApi", "data": {"apiKey": schluessel}})["id"]
        ersetze(DATEN / "credential.json", json.dumps(ids, indent=2) + "\n")
        print("Credential für Anthropic: angelegt")
    elif schluessel:
        anfrage("PATCH", f"/credentials/{ids['id']}", {"data": {"apiKey": schluessel}})
        print("Credential für Anthropic: Schlüssel durch den Wert aus ANTHROPIC_API_KEY ersetzt")
    else:
        print("Credential für Anthropic: vorhanden, Schlüssel unverändert")
    if "webhook" not in ids:
        datei = DATEN / "webhook-kopf.txt"
        if not datei.exists() or not datei.read_text(encoding="utf-8").strip():
            ersetze(datei, f"{KOPF}: {secrets.token_urlsafe(32)}\n", 0o600)
        name, _, wert = lies("webhook-kopf.txt", "einrichten.py").partition(": ")
        ids["webhook"] = anfrage("POST", "/credentials", {
            "name": "Webhook-Schlüssel", "type": "httpHeaderAuth", "data": {"name": name, "value": wert}})["id"]
        ersetze(DATEN / "credential.json", json.dumps(ids, indent=2) + "\n")
        print("Credential für die Webhooks: angelegt, Kopfzeile in .n8n-daten/webhook-kopf.txt")
    return ids != vorher


def main(argv: list[str] | None = None) -> int:
    p = parser(__doc__)
    p.add_argument("--neu", action="store_true", help="alle Tabellen auf den Testsatz zurücksetzen")
    args = p.parse_args(argv)
    lies("api-key.txt", "instanz.py")
    if "id" not in json_datei("credential.json") and not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise SystemExit("ANTHROPIC_API_KEY fehlt: beim ersten Lauf nötig, damit das Credential entsteht")
    neue_tabellen = tabellen_anlegen(args.neu)
    neue_credentials = credentials_anlegen()
    if neue_tabellen or neue_credentials:
        print("Als Nächstes nötig: python3 -I werkzeuge/ablaeufe.py. Bis dahin zeigen eingespielte Abläufe auf "
              "alte Kennungen und scheitern, auch der Fehlerablauf, der das melden würde.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
