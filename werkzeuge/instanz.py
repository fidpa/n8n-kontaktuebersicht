"""Richtet eine frische n8n-Instanz ein: Besitzerkonto und API-Schlüssel für die übrigen Werkzeuge.

Aufruf (n8n läuft):  python3 -I werkzeuge/instanz.py
Legt das Konto demo@example.com mit einem Zufallspasswort an (.n8n-daten/zugang.txt, für die Oberfläche)
und einen API-Schlüssel (.n8n-daten/api-key.txt), beide mit den Rechten 600. Der Schlüssel darf nur, was
einrichten.py, ablaeufe.py, ansicht.py und freigeben.py aufrufen (BEREICHE), und läuft nicht ab. Gibt es
schon einen Schlüssel, den n8n annimmt, tut das Skript nichts.

Konto und Schlüssel entstehen über die interne REST-API der Oberfläche (/rest/...), nicht über die
öffentliche API (/api/v1), die beides nicht kann. Die interne API ist nicht zugesagt und kann sich mit
einer neuen n8n-Version ändern; geprüft ist sie mit der Version aus docker-compose.yml.

Exit-Codes: 0 eingerichtet oder schon vorhanden, 1 gescheitert (mit Meldung), 2 falscher Aufruf.
"""

import http.cookiejar
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parent))
from gemeinsam import ADRESSE, API, DATEN, ersetze, oeffnen, parser  # noqa: E402  erst nach dem Suchpfad

EMAIL = "demo@example.com"
BEREICHE = ("credential:create", "credential:update",
            "dataTable:create", "dataTable:delete", "dataTable:list",
            "dataTableRow:create", "dataTableRow:delete", "dataTableRow:read", "dataTableRow:update",
            "dataTableRow:upsert",
            "workflow:activate", "workflow:create", "workflow:list", "workflow:update")

KEKSE = http.cookiejar.CookieJar()
OEFFNER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(KEKSE))


def anfrage(methode: str, pfad: str, daten: Any = None) -> Any:
    koerper = json.dumps(daten).encode() if daten is not None else None
    inhalt = oeffnen(urllib.request.Request(f"{ADRESSE}/rest{pfad}", data=koerper, method=methode,
                                            headers={"Content-Type": "application/json"}), OEFFNER.open)
    try:
        return json.loads(inhalt)["data"] if inhalt else None
    except (json.JSONDecodeError, KeyError, TypeError):
        raise SystemExit(f"{methode} {pfad}: unerwartete Antwort {inhalt[:200]!r}") from None


def anmelden() -> None:
    zugang = DATEN / "zugang.txt"
    alt = zugang.read_text(encoding="utf-8") if zugang.exists() else ""
    passwort = alt.partition("Passwort: ")[2].strip()
    if anfrage("GET", "/settings")["userManagement"]["showSetupOnFirstLoad"]:
        # Erst ablegen, dann anlegen: Ein Abbruch dazwischen verliert sonst das Passwort eines fertigen Kontos.
        if not passwort:
            # Großbuchstabe und Ziffer verlangt die Passwortregel von n8n
            passwort = "Demo-" + secrets.token_hex(10) + "A1"
            ersetze(zugang, f"E-Mail: {EMAIL}\nPasswort: {passwort}\n", 0o600)
        anfrage("POST", "/owner/setup", {"email": EMAIL, "firstName": "Demo", "lastName": "Prototyp",
                                         "password": passwort})
        print(f"Konto {EMAIL} angelegt, Zugang in .n8n-daten/zugang.txt")
        return
    if not passwort:
        raise SystemExit("n8n hat schon ein Konto, .n8n-daten/zugang.txt fehlt aber: API-Schlüssel in der "
                         "Oberfläche anlegen (Settings, n8n API) und nach .n8n-daten/api-key.txt schreiben")
    anfrage("POST", "/login", {"emailOrLdapLoginId": EMAIL, "password": passwort})
    print("Konto: vorhanden, angemeldet")


def warten(sekunden: int = 120) -> None:
    # /healthz antwortet schon, bevor die Oberfläche ihre Routen hat; /healthz/readiness erst danach
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        try:
            with urllib.request.urlopen(f"{ADRESSE}/healthz/readiness", timeout=2) as antwort:
                if antwort.status == 200:
                    return
        except OSError:
            pass  # startet noch; nach Ablauf der Frist meldet die Zeile unten den Fehlschlag
        time.sleep(1)
    raise SystemExit(f"n8n ist nach {sekunden} Sekunden unter {ADRESSE} nicht bereit. "
                     "Gestartet? docker compose up -d. Läuft der Container? docker compose ps, docker compose logs n8n")


def schluessel_gilt(schluessel: str) -> bool:
    """Fragt n8n, statt der Datei zu glauben: Sie kann leer sein oder zu einer anderen Instanz gehören."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{API}/data-tables?limit=1",
                                                           headers={"X-N8N-API-KEY": schluessel}), timeout=30):
            return True
    except urllib.error.HTTPError as fehler:
        if fehler.code == 401:
            return False
        raise SystemExit(f"API-Schlüssel nicht prüfbar: n8n antwortet mit {fehler.code}") from None
    except OSError as fehler:
        raise SystemExit(f"API-Schlüssel nicht prüfbar: {fehler}") from None


def main(argv: list[str] | None = None) -> int:
    parser(__doc__).parse_args(argv)
    DATEN.mkdir(exist_ok=True)
    datei = DATEN / "api-key.txt"
    vorhanden = datei.read_text(encoding="utf-8").strip() if datei.exists() else ""
    warten()
    if vorhanden:
        if schluessel_gilt(vorhanden):
            print("API-Schlüssel: vorhanden und gültig, nichts zu tun")
            return 0
        if (DATEN / "database.sqlite").exists():
            raise SystemExit("n8n nimmt den API-Schlüssel nicht an, und in .n8n-daten/ liegt noch eine Datenbank "
                             "von n8n. Bis Version 0.1.1 lagen die Daten dort, jetzt in einem Docker-Volume: "
                             "Umzug siehe CHANGELOG.md, „Umstieg von 0.1.x“")
        raise SystemExit("n8n nimmt den Schlüssel in .n8n-daten/api-key.txt nicht an, er gehört zu einer anderen "
                         "Instanz. Neu beginnen: den Ordner .n8n-daten/ löschen und instanz.py erneut ausführen")
    anmelden()
    angeboten = anfrage("GET", "/api-keys/scopes")
    if fehlend := [b for b in BEREICHE if b not in angeboten]:
        raise SystemExit(f"Diese n8n-Version kennt die Bereiche nicht: {', '.join(fehlend)}")
    # Der Name muss eindeutig sein, auch wenn ein früherer Schlüssel verloren ging
    name = "werkzeuge " + time.strftime("%Y-%m-%d %H:%M:%S")
    schluessel = anfrage("POST", "/api-keys", {"label": name, "expiresAt": None, "scopes": list(BEREICHE)})
    ersetze(datei, schluessel["rawApiKey"], 0o600)
    print(f"API-Schlüssel mit {len(BEREICHE)} Bereichen in .n8n-daten/api-key.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
