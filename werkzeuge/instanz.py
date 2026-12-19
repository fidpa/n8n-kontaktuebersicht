"""Richtet eine frische n8n-Instanz ein: Besitzerkonto und API-Schlüssel für die übrigen Werkzeuge.

Aufruf (n8n läuft):  python3 -I werkzeuge/instanz.py
Legt das Konto demo@example.com mit einem Zufallspasswort an (.n8n-daten/zugang.txt, für die Oberfläche)
und einen API-Schlüssel mit den Bereichen, die einrichten.py, ablaeufe.py und ansicht.py brauchen
(.n8n-daten/api-key.txt). Beide Dateien bekommen die Rechte 600. Liegt api-key.txt schon vor, tut das
Skript nichts.

Konto und Schlüssel entstehen über die interne REST-API der Oberfläche (/rest/...), nicht über die
öffentliche API (/api/v1), die beides nicht kann. Die interne API ist nicht zugesagt und kann sich mit
einer neuen n8n-Version ändern; geprüft ist sie mit der Version aus docker-compose.yml.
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

BASIS = "http://127.0.0.1:5678/rest"
ORDNER = Path(__file__).resolve().parent.parent
DATEN = ORDNER / ".n8n-daten"
EMAIL = "demo@example.com"
BEREICHE = ("credential", "dataTable", "dataTableRow", "workflow", "execution")

KEKSE = http.cookiejar.CookieJar()
OEFFNER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(KEKSE))


def anfrage(methode: str, pfad: str, daten: Any = None) -> Any:
    koerper = json.dumps(daten).encode() if daten is not None else None
    req = urllib.request.Request(BASIS + pfad, data=koerper, method=methode,
                                 headers={"Content-Type": "application/json"})
    try:
        with OEFFNER.open(req) as antwort:
            inhalt = antwort.read()
    except urllib.error.HTTPError as fehler:
        raise SystemExit(f"{methode} {pfad}: {fehler.code} {fehler.read().decode()[:400]}") from None
    try:
        return json.loads(inhalt)["data"] if inhalt else None
    except (json.JSONDecodeError, KeyError, TypeError):
        raise SystemExit(f"{methode} {pfad}: unerwartete Antwort {inhalt[:200]!r}") from None


def schreiben(datei: Path, text: str) -> None:
    datei.touch(mode=0o600, exist_ok=True)
    datei.chmod(0o600)
    datei.write_text(text)


def anmelden() -> None:
    zugang = DATEN / "zugang.txt"
    if zugang.exists():
        # Konto aus einem früheren, abgebrochenen Lauf: damit anmelden
        passwort = zugang.read_text().split("Passwort: ", 1)[1].strip()
        anfrage("POST", "/login", {"emailOrLdapLoginId": EMAIL, "password": passwort})
        print("Konto: vorhanden, angemeldet")
        return
    # Großbuchstabe und Ziffer verlangt die Passwortregel von n8n
    passwort = "Demo-" + secrets.token_hex(10) + "A1"
    anfrage("POST", "/owner/setup", {"email": EMAIL, "firstName": "Demo", "lastName": "Prototyp",
                                     "password": passwort})
    schreiben(zugang, f"E-Mail: {EMAIL}\nPasswort: {passwort}\n")
    print(f"Konto {EMAIL} angelegt, Zugang in .n8n-daten/zugang.txt")


def warten(sekunden: int = 120) -> None:
    # /healthz antwortet schon, bevor die Oberfläche ihre Routen hat; /healthz/readiness erst danach
    url = BASIS.removesuffix("/rest") + "/healthz/readiness"
    for _ in range(sekunden):
        try:
            with urllib.request.urlopen(url, timeout=2) as antwort:
                if antwort.status == 200:
                    return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(1)
    raise SystemExit(f"n8n ist nach {sekunden} Sekunden nicht bereit (docker compose up -d gelaufen?)")


def main() -> int:
    DATEN.mkdir(exist_ok=True)
    if (DATEN / "api-key.txt").exists():
        print("API-Schlüssel: vorhanden, nichts zu tun")
        return 0
    warten()
    anmelden()
    bereiche = [b for b in anfrage("GET", "/api-keys/scopes") if b.split(":")[0] in BEREICHE]
    # Der Name muss eindeutig sein, auch wenn ein früherer Schlüssel verloren ging
    name = "werkzeuge " + time.strftime("%Y-%m-%d %H:%M:%S")
    schluessel = anfrage("POST", "/api-keys", {"label": name, "expiresAt": None, "scopes": bereiche})
    schreiben(DATEN / "api-key.txt", schluessel["rawApiKey"])
    print(f"API-Schlüssel mit {len(bereiche)} Bereichen in .n8n-daten/api-key.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
