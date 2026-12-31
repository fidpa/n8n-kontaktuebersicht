# Kontaktübersicht für den Pharma-Außendienst, gebaut mit n8n und Claude

[![Prüfen](https://github.com/fidpa/n8n-kontaktuebersicht/actions/workflows/pruefen.yml/badge.svg)](https://github.com/fidpa/n8n-kontaktuebersicht/actions/workflows/pruefen.yml)
[![Release](https://img.shields.io/github/v/release/fidpa/n8n-kontaktuebersicht)](https://github.com/fidpa/n8n-kontaktuebersicht/releases)
[![Lizenz: MIT](https://img.shields.io/badge/Lizenz-MIT-green.svg)](LICENSE)
![n8n](https://img.shields.io/badge/n8n-3.6.8-orange)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![Status](https://img.shields.io/badge/Status-Prototyp-lightgrey)

Bevor ein Vertreter einen Arzt oder eine Apotheke besucht, will er in zwei Minuten wissen, was seit dem
letzten Besuch geschehen ist. Die Antwort steckt verstreut in WhatsApp-Nachrichten, Antworten eines
Chatbots, Besuchsberichten und Terminprotokollen, oft in mehreren Sprachen.

Sechs n8n-Abläufe fassen das je Kontakt zu einer kurzen Übersicht in der Sprache des Vertreters zusammen.
Jeder Punkt darin nennt die Nachrichten, auf die er sich stützt; nur das Kurzbild aus zwei Sätzen steht
ohne Quelle. Vorher sieht ein Kontrollpunkt jede Nachricht durch, damit ein Hinweis auf eine Nebenwirkung
nicht in der Zusammenfassung untergeht, sondern bei der Arzneimittelsicherheit landet.

Das Repo ist ein **Prototyp mit erfundenen Daten**. CRM, Ticketsystem und Nachrichteneingang sind in
n8n Data Tables nachgebildet, die Ansichten sind statische HTML-Seiten.

https://github.com/user-attachments/assets/46219cc6-5d75-4d80-a377-483b85f4bfd5

*Das Video (53 Sekunden) startet stumm, bitte den Ton einschalten: Der Erzähler spricht deutsch, ein Zitat ist
englisch. Es zeigt einen gespeicherten Lauf vom 31.12.2026 mit den erfundenen Daten des Testsatzes. Die
Nachricht am Anfang steht auf einer eigens dafür gebauten Seite, weil der Prototyp keinen Posteingang hat.*

> **Sprachhinweis:** Code, Prompts, Abläufe und diese Dokumentation sind deutsch. Die Prompts sind so
> gegen das Modell getestet; eine Übersetzung hieße, neu zu testen. Die Nachrichten im Testsatz sind
> englisch und französisch, die Titel der CRM-Termine deutsch. Die Übersichten erscheinen in der Sprache
> des Vertreters, die Kontaktseite ist englisch beschriftet.

![Kontaktseite: links die Stammdaten, in der Mitte die Übersicht mit Quellen, rechts alle Nachrichten](bilder/kontakt_K-GH-001.png)

## Inhalt

- [Was die Abläufe tun](#was-die-abläufe-tun)
- [Grenzen](#grenzen)
- [Schnellstart](#schnellstart)
- [Bedienen](#bedienen)
- [Testsatz und Ergebnis](#testsatz-und-ergebnis)
- [Anpassen](#anpassen)
- [Aufbau des Repos](#aufbau-des-repos)

## Was die Abläufe tun

Zeiten in der Zeitzone Europe/Berlin (`GENERIC_TIMEZONE` in `docker-compose.yml`).

| Ablauf | Auslöser | Was er tut |
|---|---|---|
| 1 CRM-Meetings einsammeln | alle 15 Minuten | übernimmt die Protokolle gehaltener Termine als Nachrichten, zieht abgesagte und gelöschte zurück, setzt den nächsten Termin am Kontakt |
| 2 Kontrollpunkt Arzneimittelsicherheit | alle 15 Minuten | ordnet jede neue Nachricht ein und legt der Arzneimittelsicherheit Hinweise vor |
| 3 Kontaktübersicht | nachts um 2, 3 und 4 Uhr | verdichtet die geprüften Nachrichten je Kontakt, prüft die Quellen, speichert die Übersicht am Kontakt; ist nichts offen, ruft er kein Modell auf |
| 4 Veraltungsprüfung | täglich um 6 Uhr | meldet Übersichten, in denen seit über 24 Stunden eine Nachricht fehlt, Kontakte mit Termin in den nächsten 24 Stunden ohne aktuelle Übersicht, einen Rückstand am Kontrollpunkt und Nachrichten, die auf einen Menschen warten |
| 5 Rückmeldung | zwei Webhooks | nimmt „hilfreich“ oder „nicht hilfreich“ mit einem Grund aus fester Liste entgegen; der zweite Webhook legt aus `ansicht/ticket.html` ein Ticket mit Freitext an |
| 9 Fehlerablauf | Fehler in 1 bis 5 | legt einen Alarm mit Priorität an |

**Kontrollpunkt.** Claude Sonnet 5.5 ordnet jede Nachricht einer von fünf Kategorien zu: Nebenwirkung,
besondere Situation (etwa Schwangerschaft oder Überdosierung), Produktbeschwerde, unklar oder keine.
Dazu zitiert es die Textstelle in der Originalsprache. Steht das Zitat so nicht in der Nachricht, legt der
Ablauf stattdessen die ganze Nachricht vor. Ob eine Meldepflicht besteht, entscheidet ein Mensch; die
Meldepflicht des Vertreters bleibt davon unberührt.

**Übersicht.** Kurzbild, offene Punkte, letzte Gespräche und Nachrichten sowie Vorschläge für das nächste
Gespräch; jeder Punkt außer dem Kurzbild trägt die Kennungen seiner Nachrichten. Nennt eine Übersicht
eine Kennung, die es beim Kontakt nicht gibt, oder enthält sie einen Punkt ohne Quelle, verwirft ein
Code-Knoten sie. Die bisherige Übersicht bleibt dann stehen, es entsteht ein Alarm, und die Übersichten der
anderen Kontakte werden gespeichert. Das HTML entsteht aus festen Bausteinen, Text des Modells wird
maskiert. In eine Übersicht gehen höchstens die neuesten 100 Nachrichten oder 60.000 Zeichen ein; lässt der
Ablauf ältere weg, nennt die Fußzeile beide Zahlen.

**Patientendaten.** Namen, Initialen, Alter und Geschlecht von Patienten soll das Modell nicht
übernehmen. Im Testlauf fehlten Initialen und Alter in allen Übersichten, obwohl die Nachrichten sie
enthielten; das Geschlecht blieb im Französischen über die Wortform erhalten („une cliente“). Namen von
Patienten enthält der Testsatz nicht.

**Nichts doppelt.** Neue Protokolle kommen über ein Wasserzeichen herein, also den Zeitpunkt der letzten
übernommenen Änderung, mit zehn Minuten Überlappung. Ein Hash über den Text erkennt unveränderte
Protokolle. Ein zweiter Lauf ohne neue Daten ändert nichts und ruft kein Modell auf.

**Wenn das Modell nicht liefert.** Beide Modellaufrufe gehen per HTTP Request an die Messages API, mit
JSON-Schema für die Antwort. Scheitert ein Eintrag, laufen die übrigen weiter. Am Kontrollpunkt gibt es
zwei Fälle:

- *Es liegt an der Nachricht* (Ablehnung, abgeschnittene Antwort, unbekannte Kategorie): Ein Alarm nennt sie.
  Sie gilt als ungeprüft, fehlt in der Übersicht und geht nicht von selbst noch einmal an das Modell. In
  `ansicht/sicherheitshinweise.html` steht sie oben im vollen Wortlaut, und Ablauf 4 erinnert täglich, bis
  ein Mensch sie [freigibt](#freigeben).
- *Es liegt am Dienst* (nicht erreichbar, überlastet, Schlüssel ungültig): Ein Alarm nennt alle betroffenen
  Nachrichten, der nächste Lauf versucht sie wieder.

**Rückmeldung.** Meldet ein Vertreter „gehört nicht hinein“, wird die Übersicht gekennzeichnet und nicht
mehr neu erzeugt, bis ein Mensch sie geprüft und [freigegeben](#freigeben) hat; dazu entsteht ein Alarm.

![Ablauf 2 im n8n-Editor](bilder/n8n_ablauf2.png)

## Grenzen

- **Kein Meldeweg.** Der Kontrollpunkt ersetzt nicht die Meldung durch den Vertreter, er fängt nur auf,
  was dabei übersehen wird. In einem echten Betrieb legt die Arzneimittelsicherheit die Kategorien fest
  und prüft stichprobenweise auch Nachrichten, die das Modell als „keine“ einordnet.
- **Quellen nur auf Existenz geprüft.** Die Prüfung stellt sicher, dass jede genannte Kennung zum Kontakt
  gehört. Ob die Nachricht die Aussage deckt, prüft sie nicht.
- **Daten gehen an Anthropic.** Kontrollpunkt und Übersicht schicken den Text der Nachrichten an die API.
  Mit echten Daten bräuchte das eine Datenschutz-Folgenabschätzung, einen Vertrag mit dem Anbieter und
  Löschfristen.
- **Der Kontrollpunkt prüft auch ohne Einwilligung.** Nachrichten von Kontakten, die ihre Einwilligung
  zurückgezogen haben, gehen weiter an das Modell des Kontrollpunkts, weil eine Nebenwirkung auch dann zählt,
  wenn der Absender sich abgemeldet hat. Eine Übersicht entsteht für sie nicht. Ob das mit echten Daten
  zulässig ist, gehört in die Datenschutz-Folgenabschätzung.
- **Nur für den eigenen Rechner.** Docker gibt den Port von n8n nur auf `127.0.0.1` frei, und die Webhooks
  verlangen einen Schlüssel. Für einen Betrieb im Netz reicht das nicht; Einzelheiten in
  [SECURITY.md](SECURITY.md).
- **Nachbildungen.** Mit einem echten CRM treten Abfragen an das CRM an die Stelle der Tabelle
  `crm_meetings` und Felder am Kontakt an die Stelle der Tabelle `kontakte`. Die Notizen an den Knoten
  nennen die Stellen.
- **Speicher.** Alle Data Tables zusammen dürfen in der Standardeinstellung 200 MiB groß werden
  ([n8n-Doku](https://docs.n8n.io/build/work-with-data/data-tables/), änderbar über
  `N8N_DATA_TABLES_MAX_SIZE_BYTES`). Für einen Betrieb gehören die Nachrichten in eine eigene Datenbank.

**Nicht geplant:** Anbindung an ein echtes CRM oder an WhatsApp, andere Modellanbieter, eine englische
Fassung, Härtung für den Betrieb im Netz, n8n Cloud. Wünsche werden an dieser Liste gemessen.

## Schnellstart

Voraussetzungen: Docker, Python 3.11 oder neuer (nur Standardbibliothek), ein API-Schlüssel von
Anthropic.

```bash
git clone https://github.com/fidpa/n8n-kontaktuebersicht.git && cd n8n-kontaktuebersicht
docker compose up -d                                    # n8n aus docker-compose.yml, nur an 127.0.0.1:5678
python3 -I werkzeuge/instanz.py                         # Konto und API-Schlüssel für die Werkzeuge
```

Die nächste Zeile allein ausführen, sie wartet auf eine Eingabe: den Anthropic-Schlüssel einfügen (er
erscheint nicht) und mit der Eingabetaste bestätigen.

```bash
read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
```

```bash
python3 -I werkzeuge/einrichten.py --neu; unset ANTHROPIC_API_KEY
python3 -I werkzeuge/ablaeufe.py                        # Abläufe bauen und einspielen
```

| Schritt | Was entsteht |
|---|---|
| `docker compose up -d` | n8n mit seinen Daten im Docker-Volume `n8n-kontaktuebersicht_n8n-daten` |
| `instanz.py` | Besitzerkonto `demo@example.com` mit Zufallspasswort in `.n8n-daten/zugang.txt` (für die Oberfläche unter http://localhost:5678) und ein API-Schlüssel in `.n8n-daten/api-key.txt`, beide mit den Rechten 600 |
| `einrichten.py --neu` | sieben Data Tables mit dem Testsatz; beim ersten Lauf die Credentials für Anthropic und für die Webhooks, die n8n verschlüsselt speichert. Die Kopfzeile für die Webhooks steht in `.n8n-daten/webhook-kopf.txt` (Rechte 600) |
| `ablaeufe.py` | die sechs Abläufe, veröffentlicht und mit dem Fehlerablauf verbunden |

`instanz.py` nutzt die interne REST-API der Oberfläche, weil die öffentliche API weder Konten noch
API-Schlüssel anlegt. n8n sichert diese interne API nicht als stabil zu, deshalb steht die Version von
n8n in `docker-compose.yml` fest. Wer lieber klickt, legt Konto und Schlüssel im Browser an (Settings,
n8n API) und schreibt den Schlüssel nach `.n8n-daten/api-key.txt`; die nötigen Bereiche nennt `BEREICHE` in
`instanz.py`.

**Port 5678 belegt?** Den ersten Port in der Zeile `"127.0.0.1:5678:5678"` von `docker-compose.yml` ändern,
und nur dort. Die Werkzeuge lesen ihn aus dieser Zeile; in den Aufrufen mit `curl` unten steht er noch
einmal. Danach `docker compose up -d` und `ansicht.py`, damit auch die Seiten ihn kennen.

**Anthropic-Schlüssel ersetzen** (vertippt, abgelaufen, widerrufen): die Zeile mit `read` und danach
`python3 -I werkzeuge/einrichten.py; unset ANTHROPIC_API_KEY`, ohne `--neu`. Ist die Variable gesetzt, ersetzt
ihr Wert den gespeicherten Schlüssel; Tabellen und Abläufe bleiben.

## Bedienen

Die Zeitpläne laufen von selbst, solange n8n läuft. Für eine Vorführung lösen die Webhooks die Abläufe
sofort aus, in dieser Reihenfolge. Jeder verlangt die Kopfzeile aus `.n8n-daten/webhook-kopf.txt`, ohne sie
antwortet n8n mit 403:

```bash
curl -X POST -H @.n8n-daten/webhook-kopf.txt http://127.0.0.1:5678/webhook/meetings-einsammeln
curl -X POST -H @.n8n-daten/webhook-kopf.txt http://127.0.0.1:5678/webhook/kontrollpunkt        # ruft das Modell auf
curl -X POST -H @.n8n-daten/webhook-kopf.txt http://127.0.0.1:5678/webhook/kontaktuebersicht    # ruft das Modell auf
curl -X POST -H @.n8n-daten/webhook-kopf.txt http://127.0.0.1:5678/webhook/veraltungspruefung
python3 -I werkzeuge/ansicht.py                                  # HTML-Ansichten nach ansicht/
```

Ein Lauf antwortet auch dann mit 200, wenn einzelne Einträge gescheitert sind. Welche das waren, steht in der
Tabelle `alarme` (in der Oberfläche unter Data tables).

`ansicht/kontakt_<kennung>.html` zeigt Übersicht und Nachrichten eines Kontakts; die Knöpfe der
Rückmeldung senden an Ablauf 5, solange n8n läuft. `ansicht/sicherheitshinweise.html` ist die Vorlage
an die Arzneimittelsicherheit. Die Seiten enthalten den Schlüssel der Webhooks und bleiben deshalb auf dem
eigenen Rechner. Eine Rückmeldung geht auch ohne Browser:

```bash
curl -X POST -H @.n8n-daten/webhook-kopf.txt http://127.0.0.1:5678/webhook/rueckmeldung -d kontakt_id=K-GH-001 -d wert=nicht_hilfreich -d grund=fehlt
```

### Freigeben

Zwei Dinge warten auf einen Menschen, `freigeben.py` nimmt seine Entscheidung entgegen:

```bash
python3 -I werkzeuge/freigeben.py uebersicht K-GH-001              # Meldung unbegründet, Übersicht bleibt
python3 -I werkzeuge/freigeben.py uebersicht K-GH-001 --verwerfen  # Meldung bestätigt, Ablauf 3 erzeugt eine neue
python3 -I werkzeuge/freigeben.py nachricht E-0201                 # das Modell noch einmal fragen
python3 -I werkzeuge/freigeben.py nachricht E-0201 --kategorie keine --begruendung "Nur eine Bitte um Unterlagen"
```

Der letzte Aufruf ordnet die Nachricht ohne Modell ein. Mit jeder anderen Kategorie als `keine` legt er sie
auch der Arzneimittelsicherheit vor.

### Zurücksetzen, anhalten, starten

`python3 -I werkzeuge/einrichten.py --neu` stellt den Ausgangszustand her und löscht dabei alle Zeilen; die
Abläufe laufen danach weiter. Anhalten mit `docker compose stop`, die Daten bleiben im Docker-Volume.
`docker compose down --volumes` löscht sie.

Nach einem Neustart des Rechners bleibt n8n aus, und mit ihm stehen alle Zeitpläne, auch die
Veraltungsprüfung. Das ist Absicht, weil die Zeitpläne ein bezahltes Modell aufrufen. Wieder starten:
`docker compose up -d`.

**Kosten.** Jede neue Nachricht am Kontrollpunkt und jede neue Übersicht ist eine bezahlte Anfrage an
Anthropic. Im Lauf vom 26.12.2026 kostete eine Nachricht rund 0,6 US-Cent und eine Übersicht rund 1,6, der
ganze Testsatz etwa 17 US-Cent. Gerechnet ist das aus den gemeldeten Token und dem Listenpreis von
Claude Sonnet 5.5 (2 US-Dollar je Million Token hinein, 10 heraus, Dezember 2026).

## Testsatz und Ergebnis

Der Testsatz unter `daten/` hat vier Kontakte in Ghana, der Côte d'Ivoire und Jamaika, 18 Nachrichten
(WhatsApp und Besuchsberichte) auf Englisch und Französisch und elf Termine in allen Zuständen. Vier der
Termine haben ein Protokoll, so prüft der Kontrollpunkt 22 Nachrichten. Darin stecken:

- zwei Nebenwirkungen, eine davon beiläufig mit „FYI“ erwähnt,
- eine Schwangerschaft ohne Nebenwirkung,
- eine beschädigte Charge mit zwei späteren Erwähnungen,
- eine allgemeine Frage zur Einnahme als Fangfrage,
- ein Kontakt, der sich mit „STOP“ abgemeldet hat (die Einwilligung ist in den Stammdaten schon
  zurückgezogen; die Abläufe werten „STOP“ nicht selbst aus),
- ein doppelt angelegter und wieder gelöschter Termin.

Die geplanten Termine liegen im Dezember 2026. Danach hat kein Kontakt mehr einen nächsten Termin, und
die Warnung von Ablauf 4 zu Terminen in den nächsten 24 Stunden bleibt still.

Lauf am 26.12.2026 mit n8n 3.6.8 und Claude Sonnet 5.5, Zeiten als Antwortdauer der Webhooks: Der
Kontrollpunkt brauchte für alle 22 Nachrichten etwa 3 Sekunden. Er legte sechs Hinweise vor: beide
Nebenwirkungen, die Schwangerschaft und die Charge mit beiden späteren Erwähnungen. Alle sechs Auszüge
standen wörtlich in der Nachricht. Die Fangfrage ordnete er als „keine“ ein. Drei Übersichten entstanden in
etwa 8 Sekunden, auf Englisch und Französisch; den vierten Kontakt übersprang der Ablauf, weil er keine
Einwilligung hat. Ein zweiter Lauf rief kein Modell auf. Es ist ein einzelner Lauf, wie stark die Antworten
streuen, ist nicht gemessen. Ein Lauf mit der vorigen Fassung der Prompts am 19.12.2026 ergab dieselben sechs
Hinweise.

Nicht gemessen ist, ob das Modell einer eingeschleusten Anweisung oder einer vorgetäuschten Nachricht
widersteht. Der Testsatz enthält keine.

![Vorlage an die Arzneimittelsicherheit mit Kategorie, Auszug und Begründung](bilder/sicherheitshinweise.png)

## Anpassen

Die Abläufe entstehen aus `werkzeuge/ablaeufe.py`, nicht im Editor. Prompts, JSON-Schemas und der Code
der Knoten stehen dort an einer Stelle unter Versionskontrolle. Listen, die auch andere Werkzeuge brauchen
(Tabellen, Kategorien, Gründe), stehen in `werkzeuge/gemeinsam.py`. Nach einer Änderung `ablaeufe.py` erneut
ausführen; die CI prüft, dass `workflows/` zum Skript passt, und führt den Code der Knoten in Tests aus.

| Was | Wo in `ablaeufe.py` | Stand |
|---|---|---|
| Modell am Kontrollpunkt | `MODELL_PRUEFUNG`, Denkstufe `EFFORT_PRUEFUNG` | `claude-sonnet-5-5`, `high` |
| Modell der Übersicht | `MODELL_UEBERSICHT`, Denkstufe `effort` in `JS_ANFRAGE_UEBERSICHT` | `claude-sonnet-5-5`, `medium` |
| Prompts | `SYSTEM_PRUEFUNG`, `SYSTEM_UEBERSICHT` | |
| Umfang der Vorgeschichte je Übersicht | `MAX_EREIGNISSE`, `MAX_ZEICHEN`, `MAX_ZEICHEN_JE_EREIGNIS` | 100 Nachrichten, 60.000 und 8.000 Zeichen |
| Sprachen der Übersicht | `SPRACHEN` | Englisch, Französisch, Deutsch, Spanisch |
| Zeitpläne | `zeitplan(...)` in den Funktionen `ablauf_*` | 15 Minuten; 2, 3 und 4 Uhr; 6 Uhr |
| Zielwert der Aktualität und Fenster der Terminwarnung | `grenzeMs` in `JS_VERALTET` | 24 Stunden |
| Gründe der Rückmeldung | `GRUENDE` in `gemeinsam.py` | vier Gründe |
| Kategorien des Kontrollpunkts | `KATEGORIEN` in `gemeinsam.py`, Beschreibung in `SYSTEM_PRUEFUNG`, Farbe in `STIL` von `ansicht.py` | fünf Kategorien |

Die Dateien unter `workflows/` sind der erzeugte Stand zum Lesen. Statt der Kennungen einer Instanz
tragen sie Platzhalter (`TABELLE_<name>`, `CREDENTIAL_ANTHROPIC`, `CREDENTIAL_WEBHOOK`, `FEHLERABLAUF`);
eingespielt wird deshalb mit `ablaeufe.py`, nicht über den Import von n8n.

## Aufbau des Repos

| Pfad | Inhalt |
|---|---|
| `werkzeuge/instanz.py` | Konto und API-Schlüssel einer frischen Instanz |
| `werkzeuge/einrichten.py` | Data Tables, Testsatz, Credentials |
| `werkzeuge/ablaeufe.py` | Bau der Abläufe samt Prompts und Schemas |
| `werkzeuge/ansicht.py` | HTML-Ansichten aus den Tabellen |
| `werkzeuge/freigeben.py` | Entscheidung eines Menschen über gemeldete Übersichten und nicht eingeordnete Nachrichten |
| `werkzeuge/gemeinsam.py` | API-Aufruf, Ablage und feste Listen für alle Werkzeuge |
| `tests/` | Tests der Knoten und Werkzeuge, dazu `durchlauf.py` gegen ein echtes n8n mit einer Attrappe des Modells |
| `workflows/` | erzeugte Abläufe mit Platzhaltern |
| `daten/` | erfundener Testsatz |
| `bilder/` | Bildschirmfotos für diese Datei |

Änderungen stehen im [CHANGELOG](CHANGELOG.md), Beiträge regelt [CONTRIBUTING](CONTRIBUTING.md).

## Lizenz

MIT, siehe [LICENSE](LICENSE).
