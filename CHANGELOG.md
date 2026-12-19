# Changelog

Alle nennenswerten Änderungen an diesem Projekt stehen hier.

Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionen folgen
[Semantic Versioning](https://semver.org/lang/de/).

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

[0.1.0]: https://github.com/fidpa/n8n-kontaktuebersicht/releases/tag/v0.1.0
