# Beitragen

Danke fürs Hineinsehen. Das Repo ist ein kleiner Prototyp, gepflegt von einer Person. Was dazugehört und
was nicht, steht in der README unter „Grenzen“ und „Nicht geplant“; Wünsche werden daran gemessen.

## Ablauf

1. Für alles außer Tippfehlern zuerst ein Issue öffnen, damit wir uns über die Änderung einig sind
2. Fork, Branch, eine Sache je Änderung
3. Die Prüfungen unten laufen lassen
4. Pull Request mit dem, was sich ändert, und wie es geprüft ist

## Prüfungen

```bash
python3 -m py_compile werkzeuge/*.py
ruff check .
python3 -I werkzeuge/ablaeufe.py --nur-dateien && git diff --exit-code -- workflows/
```

Dasselbe läuft in der CI. Die Abläufe unter `workflows/` entstehen aus `werkzeuge/ablaeufe.py`:
Änderungen gehören ins Skript, danach die Dateien neu erzeugen und beides zusammen einchecken.

Wer Prompts, Schemas oder die Auswahl der Ereignisse ändert, lässt die Abläufe einmal gegen den Testsatz
laufen (README, „Schnellstart“ und „Bedienen“) und nennt im Pull Request, was Kontrollpunkt und Übersicht
ergeben haben. Das kostet einige Cent bei Anthropic und läuft deshalb nicht in der CI.

## Regeln für den Code

- Python 3.11 oder neuer, nur Standardbibliothek, Typangaben an jeder Funktion
- Code, Kommentare, Prompts und Namen der Abläufe auf Deutsch; Bezeichner in ASCII
- keine echten Personen, Unternehmen, Produkte oder Patientendaten im Testsatz
