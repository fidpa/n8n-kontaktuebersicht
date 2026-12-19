# Changelog

Alle nennenswerten Änderungen an diesem Projekt stehen hier.

Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionen folgen
[Semantic Versioning](https://semver.org/lang/de/).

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

[0.1.1]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.1.1
[0.1.0]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.1.0
