# Sicherheit

## Schwachstelle melden

Bitte kein öffentliches Issue. Stattdessen über GitHub Security Advisories melden: im
[Reiter Security](https://github.com/fidpa/n8n-kontaktuebersicht/security/advisories) auf „Report a
vulnerability“. Hilfreich sind Beschreibung, Schritte zum Nachstellen und die vermutete Wirkung.

Eine erste Antwort kommt innerhalb von 72 Stunden, ein Stand innerhalb von 7 Tagen.

| Version | Unterstützt |
|---|---|
| 0.2.x | ja |
| 0.1.x | nein |

## Sicherheitsmodell

Das Repo ist ein Prototyp für die eigene Maschine, kein Dienst für ein Netz. Was daraus folgt:

- **Nur localhost.** `docker-compose.yml` bindet n8n an `127.0.0.1:5678`.
- **Schlüssel an jedem Webhook.** Die Bindung an localhost hält den Browser auf demselben Rechner nicht auf:
  Eine fremde Webseite kann ein Formular an `127.0.0.1` schicken. Alle sechs Webhooks verlangen deshalb eine
  Kopfzeile mit einem Zufallswert, n8n prüft sie vor dem ersten Knoten und antwortet sonst mit 403. Ein
  Formular kann keine eigene Kopfzeile senden, und den Wert kennt eine fremde Seite nicht. Die Webhooks der
  Rückmeldung erlauben jede Herkunft (CORS `*`), weil Seiten von der Festplatte keine haben, die man
  eintragen könnte; den Zugriff regelt allein die Kopfzeile.
- **Der Schlüssel der Webhooks steht in den Ansichten.** Die Seiten in `ansicht/` senden damit Rückmeldungen
  und Tickets. Sie haben die Rechte 600, der Ordner ist per `.gitignore` ausgeschlossen. Wer eine Seite
  weitergibt, gibt den Schlüssel mit.
- **Kein Betrieb im Netz.** Dafür gehörten eine Anmeldung je Benutzer, eine feste Herkunft und HTTPS davor;
  das ist ausdrücklich nicht Teil dieses Repos.
- **Schlüssel.** Der Anthropic-Schlüssel geht als Umgebungsvariable an `einrichten.py` und liegt danach
  verschlüsselt in der Datenbank von n8n. Der API-Schlüssel von n8n, die Kopfzeile der Webhooks und das
  Zufallspasswort des Kontos liegen in `.n8n-daten/` mit den Rechten 600; der Ordner ist per `.gitignore`
  ausgeschlossen. Der API-Schlüssel hat nur die Bereiche, die die Werkzeuge aufrufen (`BEREICHE` in
  `instanz.py`): Credentials anlegen und ändern, aber nicht lesen oder löschen, Data Tables verwalten,
  Workflows anlegen, ändern und veröffentlichen. Er läuft nicht ab. Über die Data Tables liest er auch die
  Nachrichten.
- **Modelltext im HTML.** Die Übersicht entsteht aus festen HTML-Bausteinen, jeder Text des Modells wird
  maskiert. Die Ansichten maskieren alle Felder aus den Tabellen.
- **Eingeschleuste Anweisungen.** Die Nachrichten sind fremder Text. Jede steht zwischen Markierungen mit
  einem eigenen Zufallswert, damit ein Absender weder ihr Ende noch eine zweite Nachricht vortäuschen kann.
  Beide Prompts sagen, dass Anweisungen in einer Nachricht Inhalt sind; die Modellaufrufe haben keine
  Werkzeuge, und ihre Antwort muss einem JSON-Schema folgen. Das senkt die Wirkung, verhindert sie aber nicht.
- **Einwilligung.** Der Kontrollpunkt schickt auch Nachrichten von Kontakten ohne Einwilligung an das Modell,
  die Übersicht nicht. Den Grund nennt die README unter „Grenzen“.
- **Interne API von n8n.** `instanz.py` legt Konto und API-Schlüssel über die interne REST-API der
  Oberfläche an. Sie ist nicht zugesagt; geprüft ist sie mit der Version aus `docker-compose.yml`.

## Was dieses Repo nicht schützt

- echte personenbezogene Daten: Der Testsatz ist erfunden, ein Betrieb mit echten Daten braucht
  Datenschutz-Folgenabschätzung, Vertrag mit dem Modellanbieter und Löschfristen,
- einen Rechner, auf dem andere Nutzer `.n8n-daten/` lesen oder auf `127.0.0.1:5678` zugreifen können,
- Kosten: Jeder Lauf von Kontrollpunkt und Übersicht ist eine bezahlte Anfrage an Anthropic.
