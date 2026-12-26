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
python3 -I werkzeuge/ablaeufe.py --nur-dateien   # workflows/ neu erzeugen
pipx run ruff==0.17.8 check .                    # andere Fassungen lehnt ruff.toml ab
python3 -m unittest                              # braucht Node, kein n8n und kein Netz
python3 tests/durchlauf.py                       # braucht Docker, rund eine Minute
```

Die CI führt dasselbe aus und kompiliert dazu die Skripte und prüft das JSON. Außerdem verlangt sie, dass
`workflows/` vollständig eingecheckt ist. Nach dem Commit darf dieser Befehl deshalb nichts ausgeben:

```bash
git status --porcelain -- workflows/
```

Die Abläufe unter `workflows/` entstehen aus `werkzeuge/ablaeufe.py`: Änderungen gehören ins Skript, danach
die Dateien neu erzeugen und beides zusammen einchecken. Wer einen Ablauf umbenennt, löscht die alte Datei.

`python3 -m unittest` führt den Code der Knoten in Node aus und prüft die Werkzeuge ohne n8n.
`tests/durchlauf.py` richtet nach der README eine eigene Instanz in einem Temp-Ordner ein und spielt durch,
was sich nur dort zeigt, etwa zwei Läufe zugleich. Das Modell ersetzt dabei `tests/attrappe.js`. Zu einer
Änderung am Verhalten gehört ein Test, der ohne sie scheitert.

Wer Prompts, Schemas oder die Auswahl der Ereignisse ändert, lässt die Abläufe einmal gegen den Testsatz
laufen (README, „Schnellstart“ und „Bedienen“) und nennt im Pull Request, was Kontrollpunkt und Übersicht
ergeben haben. Das kostet einige Cent bei Anthropic und läuft deshalb nicht in der CI.

## Regeln für den Code

- Python 3.11 oder neuer, nur Standardbibliothek, Typangaben an jeder Funktion
- Code, Kommentare, Prompts und Namen der Abläufe auf Deutsch; Bezeichner in ASCII
- keine echten Personen, Unternehmen, Produkte oder Patientendaten im Testsatz
