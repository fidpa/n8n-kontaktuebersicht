# n8n-kontaktuebersicht

[![Prüfen](https://github.com/fidpa/n8n-kontaktuebersicht/actions/workflows/pruefen.yml/badge.svg)](https://github.com/fidpa/n8n-kontaktuebersicht/actions/workflows/pruefen.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![n8n](https://img.shields.io/badge/n8n-3.6.8-orange)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)

Sechs n8n-Abläufe fassen alles zusammen, was über einen Kontakt im Außendienst eines Pharmaunternehmens
eingeht: WhatsApp-Nachrichten, Antworten eines Chatbots, Besuchsberichte und Terminprotokolle aus dem CRM, in
mehreren Sprachen. Daraus entsteht eine kurze Übersicht in der Sprache des Vertreters, in der jede Aussage die
Ereignisse nennt, auf die sie sich stützt. Vorher prüft ein Kontrollpunkt jede Nachricht auf Hinweise, die die
Arzneimittelsicherheit sehen muss.

Es ist ein Prototyp mit **erfundenen Daten**. CRM, Ticketsystem und Nachrichteneingang sind in n8n Data
Tables nachgebildet, die Ansichten sind statische HTML-Seiten. Code, Prompts und Namen der Abläufe sind
deutsch, die Testdaten englisch und französisch.

![Kontaktseite mit Übersicht, Quellen und Zeitleiste](bilder/kontakt_K-GH-001.png)

## Schnellstart

Voraussetzungen: Docker, Python 3.10 oder neuer (nur Standardbibliothek), ein API-Schlüssel von Anthropic.

```bash
docker compose up -d                                    # n8n 3.6.8, nur an 127.0.0.1:5678
python3 -I werkzeuge/instanz.py                         # Konto und API-Schlüssel für die Werkzeuge
read -rs ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY  # Schlüssel einfügen, er erscheint nicht
python3 -I werkzeuge/einrichten.py --neu && unset ANTHROPIC_API_KEY
python3 -I werkzeuge/ablaeufe.py                        # Abläufe bauen und einspielen
```

Danach die Abläufe auslösen und die Ansichten erzeugen, siehe [Bedienen](#bedienen).

## Umfang

**Ziel:** zeigen, wie ein Ablauf in n8n Nachrichten aus mehreren Kanälen und Sprachen zu einer belegten
Übersicht verdichtet, ohne dass Hinweise für die Arzneimittelsicherheit untergehen, und wie er im Betrieb
überwacht wird. Alles läuft auf dem eigenen Rechner mit erfundenen Daten.

**Gehört nicht dazu:**

- Anbindung an ein echtes CRM oder an echtes WhatsApp; beides ist in Data Tables nachgebildet,
- andere Modellanbieter als Anthropic,
- eine englische Fassung von Code, Prompts und Doku,
- Härtung für den Betrieb im Netz: Anmeldung an den Webhooks, HTTPS, Zugriff außerhalb von localhost
  (siehe [SECURITY.md](SECURITY.md)),
- n8n Cloud.

## Was die Abläufe leisten

- **Nichts doppelt:** Neue Terminprotokolle kommen über ein Wasserzeichen mit Überlappung herein, ein Hash
  über den Text erkennt unveränderte Einträge. Ein zweiter Lauf ohne neue Daten ändert nichts und ruft kein
  Modell auf.
- **Kontrollpunkt Arzneimittelsicherheit:** Claude Sonnet 5.5 ordnet jede Nachricht einer von fünf Kategorien
  zu (Nebenwirkung, besondere Situation, Produktbeschwerde, unklar, keine) und zitiert die Textstelle in der
  Originalsprache. Treffer gehen als Vorlage an Menschen. Ob eine Meldepflicht besteht, entscheidet das
  Modell nicht, und die Meldepflicht des Vertreters bleibt.
- **Übersicht mit Belegen:** Kurzbild, offene Punkte, letzte Kontakte und Vorschläge für das nächste
  Gespräch, jeweils mit den Kennungen der Ereignisse. Ein Code-Knoten verwirft die Übersicht, wenn sie eine
  Kennung nennt, die es beim Kontakt nicht gibt, oder eine Aussage ohne Quelle enthält. Das HTML entsteht nur
  aus festen Bausteinen, Text des Modells wird maskiert.
- **Strukturierte Ausgabe:** Beide Modellaufrufe laufen per HTTP Request gegen die Messages API, mit
  JSON-Schema für die Antwort. Ablehnung, abgeschnittene Antwort und unbekannte Kategorie lösen einen Fehler
  aus, statt still weiterzulaufen.
- **Termine:** Nur ein gehaltener Termin mit Notizen wird ein Ereignis. Der nächste Termin wird bei jedem Lauf
  aus allen geplanten neu bestimmt, damit Verschiebung und Absage ohne eigene Meldung wirken. Ein abgesagtes
  oder gelöschtes Protokoll wird zurückgezogen, ein Hinweis an die Arzneimittelsicherheit bleibt bestehen.
- **Datenschutz:** Kontakte ohne Einwilligung bekommen keine Übersicht. Das Modell ist angewiesen, keine
  Namen, Initialen, Altersangaben oder das Geschlecht von Patienten zu übernehmen; im Testlauf fehlten sie in
  allen Übersichten, obwohl die Nachrichten sie enthielten.
- **Betrieb:** Eine tägliche Prüfung meldet veraltete Übersichten, Kontakte mit Termin in den nächsten
  24 Stunden ohne aktuellen Stand und einen Rückstand am Kontrollpunkt. Ein Fehlerablauf fängt Fehler aller
  übrigen Abläufe. Der Vertreter gibt mit einem Klick Rückmeldung, „gehört nicht hinein“ kennzeichnet die
  Übersicht und legt einen Alarm an.

## Aufbau

| Ablauf | Auslöser | Was er tut |
|---|---|---|
| 1 CRM-Meetings einsammeln | alle 15 Minuten | Protokolle gehaltener Termine als Ereignisse übernehmen, abgesagte und gelöschte zurückziehen, nächsten Termin am Kontakt setzen, Wasserzeichen fortschreiben |
| 2 Kontrollpunkt Arzneimittelsicherheit | alle 15 Minuten | jedes ungeprüfte Ereignis einordnen, Hinweise in die Liste für die Arzneimittelsicherheit |
| 3 Kontaktübersicht | nachts um 2 Uhr | Kontakte mit Einwilligung und neuen, geprüften Ereignissen auswählen, Termin am nächsten Tag zuerst; verdichten, Quellen prüfen, am Kontakt speichern, Lauf protokollieren |
| 4 Veraltungsprüfung | täglich um 6 Uhr | Alarm bei veralteten Übersichten, fehlendem Stand vor einem Termin und Rückstand am Kontrollpunkt |
| 5 Rückmeldung | Webhooks `rueckmeldung` und `rueckmeldung-ticket` | hilfreich oder nicht hilfreich, optional ein Grund aus fester Liste; Einzelheiten als Ticket |
| 9 Fehlerablauf | Fehler in 1 bis 5 | Alarm mit Priorität (im Betrieb ein Ticket) |

Data Tables: `ereignisse`, `crm_meetings`, `kontakte`, `sicherheitshinweise`, `laeufe`, `alarme`, `zustand`.

![Ablauf 2 im n8n-Editor](bilder/n8n_ablauf2.png)

Die Abläufe entstehen aus Python (`werkzeuge/ablaeufe.py`), nicht im Editor. So stehen Prompts, JSON-Schemas
und Code-Knoten an einer Stelle unter Versionskontrolle. Die Dateien unter `workflows/` sind der erzeugte
Stand zum Lesen; Kennungen von Tabellen und Credential stehen dort als Platzhalter (`TABELLE_kontakte`,
`CREDENTIAL_ANTHROPIC`, `FEHLERABLAUF`).

## Testsatz

Vier Kontakte in Ghana, der Côte d'Ivoire und Jamaika, 18 Nachrichten und Berichte auf Englisch und
Französisch, elf Termine in allen Zuständen. Im Satz stecken zwei Nebenwirkungen (eine beiläufig mit „FYI“
erwähnt), eine Schwangerschaft, eine beschädigte Charge mit zwei Folgeerwähnungen, eine allgemeine Frage zur
Einnahme als Fangfrage, ein „STOP“ und ein doppelt angelegter, gelöschter Termin.

Lauf am 19.12.2026 mit n8n 3.6.8 und Claude Sonnet 5.5 (vorher ebenso mit 3.4.3): Der Kontrollpunkt
ordnete alle 22 Ereignisse in etwa 4 Sekunden ein, darunter beide Nebenwirkungen, die besondere Situation, die Produktbeschwerde samt
beider Folgeerwähnungen und die Fangfrage als „keine“. Die drei Übersichten entstanden in etwa 10 Sekunden,
auf Englisch und Französisch; den Kontakt ohne Einwilligung, der sich mit „STOP“ abgemeldet hatte, übersprang
der Ablauf. Ein zweiter Lauf rief kein Modell auf.

![Vorlage an die Arzneimittelsicherheit](bilder/sicherheitshinweise.png)

## Einrichten

Die Schritte aus dem [Schnellstart](#schnellstart) im Einzelnen:

| Schritt | Was entsteht |
|---|---|
| `docker compose up -d` | n8n 3.6.8, Datenbank in `.n8n-daten/` |
| `werkzeuge/instanz.py` | Besitzerkonto `demo@example.com` mit Zufallspasswort (`.n8n-daten/zugang.txt`, für die Oberfläche unter http://localhost:5678) und ein API-Schlüssel für Credentials, Data Tables, Workflows und Executions (`.n8n-daten/api-key.txt`) |
| `werkzeuge/einrichten.py --neu` | sieben Data Tables mit dem Testsatz; beim ersten Lauf das Credential für Anthropic aus `ANTHROPIC_API_KEY` |
| `werkzeuge/ablaeufe.py` | die sechs Abläufe, veröffentlicht und mit dem Fehlerablauf verbunden |

`instanz.py` nutzt die interne REST-API der Oberfläche, weil die öffentliche API weder Konto noch
API-Schlüssel anlegen kann. Diese API ist nicht zugesagt; die Version in `docker-compose.yml` ist deshalb
fest. Wer lieber im Browser arbeitet, legt Konto und Schlüssel dort an (Settings, n8n API) und schreibt den
Schlüssel nach `.n8n-daten/api-key.txt`.

Das Credential speichert n8n verschlüsselt. `.n8n-daten/` mit Datenbank und Schlüsseln ist per
`.gitignore` ausgeschlossen; Zugang und API-Schlüssel darin haben die Rechte 600.

## Bedienen

```bash
curl -X POST http://127.0.0.1:5678/webhook/meetings-einsammeln
curl -X POST http://127.0.0.1:5678/webhook/kontrollpunkt
curl -X POST http://127.0.0.1:5678/webhook/kontaktuebersicht
curl -X POST http://127.0.0.1:5678/webhook/veraltungspruefung
python3 -I werkzeuge/ansicht.py            # HTML-Ansichten nach ansicht/
```

`ansicht/kontakt_<id>.html` zeigt Übersicht und Zeitleiste; die Knöpfe der Rückmeldung senden an Ablauf 5,
solange n8n läuft. `ansicht/sicherheitshinweise.html` ist die Vorlage an die Arzneimittelsicherheit.
Rückmeldung ohne Browser:

```bash
curl -X POST http://127.0.0.1:5678/webhook/rueckmeldung -d kontakt_id=K-GH-001 -d wert=nicht_hilfreich -d grund=fehlt
```

`python3 -I werkzeuge/einrichten.py --neu` setzt alles auf den Ausgangszustand zurück, danach
`python3 -I werkzeuge/ablaeufe.py`, weil die Tabellen neue Kennungen bekommen.

## Grenzen

- Der Kontrollpunkt ist ein zweites Netz, kein Meldeweg. Im Betrieb legt die Arzneimittelsicherheit die
  Kategorien fest und prüft auch Nachrichten, die das Modell als „keine“ einordnet, stichprobenweise.
- Die Prüfung der Quellen stellt nur sicher, dass jede genannte Kennung zum Kontakt gehört. Ob das Ereignis
  die Aussage deckt, prüft sie nicht.
- CRM, Ticketsystem und Nachrichteneingang sind Nachbildungen. Gegen ein echtes CRM ersetzen Abfragen und
  ein Feld am Kontakt die Tabellen `crm_meetings` und `kontakte`; die Notizen an den Knoten nennen die Stellen.
- Data Tables tragen in der Standardeinstellung zusammen höchstens 200 MiB. Für den Betrieb gehört der
  Ereignisspeicher in eine eigene Datenbank.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
