# Changelog

Alle nennenswerten Änderungen an diesem Projekt stehen hier.

Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionen folgen
[Semantic Versioning](https://semver.org/lang/de/).

## [0.2.1] - 2026-12-31

### Hinzugefügt

- README: Video (53 Sekunden) mit einem gespeicherten Lauf, von der Nachricht über den Kontrollpunkt bis zur
  Übersicht. Abläufe und Werkzeuge sind unverändert.

## [0.2.0] - 2026-12-26

### Umstieg von 0.1.x

Die Datenbank von n8n liegt jetzt in einem Docker-Volume statt in `.n8n-daten/`, und einige Tabellen haben
neue Spalten. Am einfachsten ist ein Neubeginn: `docker compose down`, den Ordner `.n8n-daten/` löschen und
den Schnellstart der README ausführen. Wer Konto und Anthropic-Schlüssel behalten will, zieht um. Die Zeilen
der Tabellen gehen auch dabei verloren, sie werden durch den Testsatz ersetzt:

```bash
docker compose down
docker compose run --rm --user root --entrypoint sh -v "$PWD/.n8n-daten:/alt:ro" n8n -c \
  'cp -a /alt/. /home/node/.n8n/ && cd /home/node/.n8n && rm -f api-key.txt zugang.txt credential.json tabellen.json && chown -R node:node .'
docker compose up -d
python3 -I werkzeuge/instanz.py
python3 -I werkzeuge/einrichten.py --neu
python3 -I werkzeuge/ablaeufe.py
```

Aufrufe der Webhooks brauchen jetzt eine Kopfzeile: `curl -H @.n8n-daten/webhook-kopf.txt …`.

### Hinzugefügt

- `freigeben.py` nimmt die Entscheidung eines Menschen entgegen: gemeldete Übersichten freigeben oder
  verwerfen, nicht eingeordnete Nachrichten noch einmal prüfen lassen oder selbst einordnen.
- Tests: `python3 -m unittest` führt den Code der Knoten in Node aus, `tests/durchlauf.py` spielt den
  Schnellstart gegen ein echtes n8n mit einer Attrappe des Modells durch. Beides läuft in der CI.
- Feste Texte der Übersicht auch auf Deutsch und Spanisch.
- Ablauf 1 meldet Termine mit unbekanntem Status, statt sie wie abgesagte zu behandeln.
- Ein bei gesetzter Variable `ANTHROPIC_API_KEY` erneut ausgeführtes `einrichten.py` ersetzt den Schlüssel.

### Geändert

- Ein gescheiterter Eintrag hält die übrigen nicht mehr auf. Am Kontrollpunkt bleibt die Nachricht
  ungeprüft liegen, bis ein Mensch sie freigibt, und die Vorlage an die Arzneimittelsicherheit zeigt sie im
  Wortlaut. Eine verworfene Übersicht betrifft nur ihren Kontakt.
- Ist der Dienst gestört, versucht es der nächste Lauf, nicht mehr n8n im selben Lauf; dort gingen auch die
  gelungenen Anfragen noch einmal hinaus. Ablauf 3 startet dafür um 2, 3 und 4 Uhr.
- Ob eine Übersicht aktuell ist, entscheidet ihr Inhalt statt eines Zeitvergleichs.
- In eine Übersicht gehen höchstens die neuesten 100 Nachrichten oder 60.000 Zeichen ein.
- `einrichten.py --neu` behält die Kennungen der Tabellen, `ablaeufe.py` ist danach nicht mehr nötig.
- Der Port steht nur noch in `docker-compose.yml`, die Werkzeuge lesen ihn dort.
- Der API-Schlüssel der Werkzeuge hat nur noch die Bereiche, die sie aufrufen.

### Behoben

- `docker compose up -d` scheiterte unter Linux in einem frischen Klon mit `EACCES`.
- Kontrollpunkt: Ein während der Prüfung geändertes Protokoll galt als geprüft, ein Abbruch vor dem Vorlegen
  verlor den Hinweis, zwei gleichzeitige Läufe legten ihn doppelt vor.
- Kontrollpunkt: Der Auszug wird mit der Nachricht verglichen; steht er dort nicht, erscheint sie im Ganzen.
- Übersicht: Während des Laufs geprüfte und wiederhergestellte Nachrichten fehlten, und eine Übersicht aus
  gelöschten Protokollen blieb stehen.
- CRM: Ein umgehängter Termin blieb beim alten Kontakt. Ohne vorhandene Ereignisse kam kein Protokoll an.
  Notizen verloren Absätze in `div` und behielten Zeichencodes wie `&eacute;`.
- Veraltungsprüfung: Kam die letzte Nachricht weniger als 24 Stunden nach der Übersicht, gab es nie eine
  Meldung.
- Ansichten: Nachrichten, Gründe und Ticketlink waren abgeschnitten, auf dem Telefon und im Druck. Mehr als
  250 Zeilen fehlten ohne Hinweis. Seiten von Kontakten ohne Einwilligung blieben liegen. Uhrzeiten nannten
  keine Zeitzone, eine alte Bewertung erschien an der neuen Übersicht, und „shared with drug safety“ klang
  nach einer Meldung.
- Ticket: Ein Doppelklick legte zwei an, und lange Beschreibungen wurden ohne Hinweis gekürzt.
- Werkzeuge: klare Meldung statt Traceback, wenn n8n nicht läuft; Zeitlimit für jede Anfrage; unbekannte
  Optionen werden abgewiesen; ein abgebrochener Lauf hinterlässt nichts, das der nächste für fertig hält;
  Dateien immer in UTF-8.

### Sicherheit

- Jeder Webhook verlangt eine geheime Kopfzeile. Vorher konnte eine fremde Webseite im Browser desselben
  Rechners Tickets anlegen und Abläufe starten.
- Nachrichten stehen in den Anfragen an das Modell zwischen Markierungen mit einem Zufallswert.

## [0.1.1] - 2026-12-19

### Geändert

- Python ab 3.11: 3.10 bekommt seit dem 01.10.2026 keine Sicherheitsupdates mehr. Die CI prüft unter
  3.11 und 3.15.
- CI auf `actions/checkout@v7` und `actions/setup-python@v7`, weil die bisherigen Fassungen noch auf
  Node.js 20 liefen.
- README neu gegliedert: Titel, Sprachhinweis, Grenzen direkt nach den Abläufen, Kosten, Abschnitt
  „Anpassen“, Aufbau des Repos.

### Behoben

- README: Das Kurzbild der Übersicht trägt keine Quellen; die README behauptete Quellen für jede Aussage.
- README: Eine Übersicht mit falscher Quelle bricht den ganzen Lauf ab, sie wird nicht einzeln verworfen.
- README: Der mit „STOP“ abgemeldete Kontakt ist in den Stammdaten schon ohne Einwilligung; die Abläufe
  werten „STOP“ nicht selbst aus.
- README: Der Testsatz enthält Initialen und Alter von Patienten, aber keine Namen.
- CONTRIBUTING verwies auf einen Abschnitt „Einrichten“, den es nicht gibt.

## [0.1.0] - 2026-12-19

### Hinzugefügt

- Sechs n8n-Abläufe: Termine aus dem CRM einsammeln, Kontrollpunkt Arzneimittelsicherheit,
  Kontaktübersicht, Veraltungsprüfung, Rückmeldung und Fehlerablauf.
- Kontrollpunkt und Übersicht mit Claude Sonnet 5.5 über die Messages API, Antwort nach JSON-Schema;
  die Übersicht wird verworfen, wenn sie eine unbekannte oder keine Quelle nennt.
- Erfundener Testsatz mit vier Kontakten, 18 Nachrichten und Berichten auf Englisch und Französisch und
  elf Terminen in allen Zuständen.
- Werkzeuge für Einrichtung (`instanz.py`, `einrichten.py`), Bau der Abläufe (`ablaeufe.py`) und
  HTML-Ansichten (`ansicht.py`).
- CI mit Kompilieren unter Python 3.10 und 3.13, Ruff, JSON-Prüfung und Abgleich von `workflows/` mit
  `ablaeufe.py`.

[0.2.1]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.2.1
[0.2.0]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.2.0
[0.1.1]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.1.1
[0.1.0]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.1.0
