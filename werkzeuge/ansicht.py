"""Erzeugt HTML-Ansichten aus den Data Tables: Kontaktseite, Ticket, Vorlage an die Arzneimittelsicherheit.

Aufruf (n8n läuft, Abläufe sind gelaufen):  python3 -I werkzeuge/ansicht.py
Ausgabe: ansicht/kontakt_<id>.html, ansicht/ticket.html und ansicht/sicherheitshinweise.html
Die Knöpfe der Rückmeldung senden an Ablauf 5 (Webhooks rueckmeldung und rueckmeldung-ticket).
Die CRM-Ansicht ist nachgebildet und zeigt nur erfundene Daten.
"""

import html
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

BASIS = "http://127.0.0.1:5678/api/v1"
ORDNER = Path(__file__).resolve().parent.parent
if not (ORDNER / ".n8n-daten" / "tabellen.json").exists():
    raise SystemExit(".n8n-daten/tabellen.json fehlt: vorher instanz.py, einrichten.py und ablaeufe.py ausführen")
SCHLUESSEL = (ORDNER / ".n8n-daten" / "api-key.txt").read_text().strip()
TABELLEN = json.loads((ORDNER / ".n8n-daten" / "tabellen.json").read_text())
AUSGABE = ORDNER / "ansicht"

QUELLEN = {"whatsapp": ("WhatsApp", "#25a35a"), "besuchsbericht": ("Visit report", "#2f6fd6"),
           "crm_meeting": ("CRM meeting notes", "#7a4fd1")}

STIL = """
* { box-sizing: border-box; }
body { margin: 0; font: 15px/1.45 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #1f2933; background: #eef1f5; }
.band { background: #1f2a37; color: #fff; padding: 10px 22px; display: flex; justify-content: space-between; font-size: 13px; }
.band b { font-size: 15px; }
.hinweis { color: #f5c26b; }
.seite { display: grid; grid-template-columns: 230px 1fr 390px; gap: 14px; padding: 14px; height: 858px; }
.seite > .karte { overflow: hidden; position: relative; }
.ausblenden::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 90px; background: linear-gradient(rgba(255,255,255,0), #fff); }
body.kontakt { font-size: 14px; }
.karte { background: #fff; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.08); padding: 16px 18px; }
h1 { font-size: 20px; margin: 0 0 2px; } h2 { font-size: 15px; margin: 0 0 10px; text-transform: uppercase; letter-spacing: .04em; color: #52606d; }
.feld { margin: 10px 0; } .feld span { display: block; font-size: 12px; color: #7b8794; text-transform: uppercase; letter-spacing: .04em; }
.ki { border-left: 4px solid #7a4fd1; }
.ki .kopf { display: flex; justify-content: space-between; align-items: baseline; }
.ki .marke { background: #efe9fb; color: #5b35b0; font-size: 12px; padding: 2px 8px; border-radius: 10px; }
.ki ul { margin: 4px 0 12px; padding-left: 20px; } .ki li { margin: 4px 0; }
.ki small { color: #7a4fd1; font-weight: 600; }
.ki p { margin: 8px 0; }
.rueckmeldung { margin-top: 10px; }
.knoepfe { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.knoepfe button { font: inherit; font-size: 13px; background: #fff; border: 1px solid #cbd2d9; border-radius: 6px; padding: 4px 10px; color: #3e4c59; cursor: pointer; }
.knoepfe button.gewaehlt { background: #efe9fb; border-color: #7a4fd1; color: #3d2386; font-weight: 600; }
.knoepfe .frage { font-size: 13px; color: #52606d; margin-right: 2px; }
.gruende { margin-top: 8px; padding: 10px 12px; background: #f5f7fa; border: 1px solid #e4e7eb; border-radius: 8px; }
.gruende[hidden] { display: none; }
.gruende .details { display: inline-block; margin-top: 8px; font-size: 13px; color: #5b35b0; font-weight: 600; text-decoration: none; }
.gruende .klein { font-size: 12px; color: #616e7c; margin-top: 4px; }
.status { font-size: 12px; color: #616e7c; }
.gemeldet { background: #fff3d6; border: 1px solid #f0c36d; border-radius: 8px; padding: 8px 12px; color: #5c3d00; font-size: 13px; margin-bottom: 10px; }
form.ticket { display: grid; grid-template-columns: 180px 1fr; gap: 12px 16px; align-items: start; max-width: 900px; }
form.ticket label { font-size: 13px; color: #52606d; padding-top: 6px; }
form.ticket input, form.ticket select, form.ticket textarea { font: inherit; padding: 6px 8px; border: 1px solid #cbd2d9; border-radius: 6px; }
form.ticket input[readonly] { background: #f5f7fa; color: #3e4c59; }
form.ticket textarea { min-height: 120px; }
form.ticket .warnung { grid-column: 2; background: #fde8e8; color: #7a1a1a; border-radius: 6px; padding: 8px 10px; font-size: 13px; }
form.ticket button { grid-column: 2; justify-self: start; font: inherit; background: #1f2a37; color: #fff; border: 0; border-radius: 6px; padding: 8px 16px; cursor: pointer; }
.ereignis { border-bottom: 1px solid #e4e7eb; padding: 8px 0; font-size: 13.5px; }
.ereignis:last-child { border-bottom: 0; }
.ereignis .zeile { display: flex; gap: 8px; align-items: center; font-size: 12px; color: #616e7c; margin-bottom: 3px; }
.ereignis .id { font-weight: 700; color: #7a4fd1; }
.quelle { color: #fff; border-radius: 4px; padding: 1px 6px; font-size: 11px; }
.pv { background: #fde8e8; color: #9b1c1c; border-radius: 4px; padding: 1px 6px; font-size: 11px; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th { text-align: left; font-size: 12px; text-transform: uppercase; color: #7b8794; padding: 8px; border-bottom: 2px solid #e4e7eb; }
td { padding: 10px 8px; border-bottom: 1px solid #e4e7eb; vertical-align: top; }
.kat { border-radius: 4px; padding: 2px 8px; font-size: 12px; font-weight: 600; white-space: nowrap; }
.nebenwirkung { background: #fde8e8; color: #9b1c1c; } .produktbeschwerde { background: #fff3d6; color: #8a5a00; } .unklar { background: #e4e7eb; color: #3e4c59; } .besondere_situation { background: #e0ecff; color: #1e429f; }
"""


WEBHOOK = "http://127.0.0.1:5678/webhook/"

MELDUNG_HTML = ("<div class='gemeldet'><b>Reported, under review.</b> A user reported content that should not be "
                "in this overview. Read with care; the IT service desk checks it by the next working day.</div>")

GRUENDE = [("stimmt_nicht", "Incorrect"), ("fehlt", "Something missing"), ("veraltet", "Outdated"),
           ("gehoert_nicht_hinein", "Shouldn't be in here")]

# Rückmeldung im Browser: Grundabfrage mit einem Klick, danach optional ein Grund, Einzelheiten als Ticket.
# ?zeigen=gruende öffnet die Gründe ohne zu senden (Zustand für ein Bildschirmfoto).
SKRIPT_RUECKMELDUNG = """
const WEBHOOK = '""" + WEBHOOK + """';
const MELDUNG = """ + json.dumps(MELDUNG_HTML) + """;
const box = document.querySelector('.rueckmeldung');
if (box) {
  const kontakt = box.dataset.kontakt, stand = box.dataset.stand;
  const gruende = box.querySelector('.gruende'), status = box.querySelector('.status');
  const details = box.querySelector('.details');
  const waehle = (sel, knopf) => { box.querySelectorAll(sel).forEach(b => b.classList.toggle('gewaehlt', b === knopf)); };
  const linkSetzen = (grund) => { details.href = `ticket.html?kontakt=${encodeURIComponent(kontakt)}&stand=${encodeURIComponent(stand)}&grund=${encodeURIComponent(grund || '')}`; };
  const senden = async (daten) => {
    status.textContent = 'Saving …';
    try {
      const r = await fetch(WEBHOOK + 'rueckmeldung', { method: 'POST', body: new URLSearchParams({ kontakt_id: kontakt, ...daten }) });
      if (!r.ok) throw new Error(r.status);
      const a = await r.json().catch(() => ({}));
      status.textContent = 'Thank you, saved.';
      if (a.gemeldet && !document.querySelector('.gemeldet')) document.querySelector('.inhalt-uebersicht').insertAdjacentHTML('afterbegin', MELDUNG);
    } catch (f) { status.textContent = 'Not saved (prototype offline?)'; }
  };
  box.querySelectorAll('[data-wert]').forEach(b => b.addEventListener('click', () => {
    waehle('[data-wert]', b); waehle('[data-grund]', null);
    gruende.hidden = b.dataset.wert !== 'nicht_hilfreich';
    linkSetzen('');
    senden({ wert: b.dataset.wert });
  }));
  box.querySelectorAll('[data-grund]').forEach(b => b.addEventListener('click', () => {
    waehle('[data-grund]', b); linkSetzen(b.dataset.grund);
    senden({ wert: 'nicht_hilfreich', grund: b.dataset.grund });
  }));
  linkSetzen(box.dataset.grund);
  if (new URLSearchParams(location.search).get('zeigen') === 'gruende') {
    waehle('[data-wert]', box.querySelector("[data-wert='nicht_hilfreich']"));
    gruende.hidden = false;
  }
}
"""

SKRIPT_TICKET = """
const p = new URLSearchParams(location.search);
const f = document.querySelector('form.ticket');
f.kontakt_id.value = p.get('kontakt') || '';
const stand = p.get('stand') || '';
f.stand.value = stand ? stand.slice(0, 16).replace('T', ' ') + ' UTC' : '';
f.grund.value = p.get('grund') || '';
f.addEventListener('submit', async (e) => {
  e.preventDefault();
  const ergebnis = document.querySelector('.ergebnis');
  try {
    const r = await fetch('""" + WEBHOOK + """rueckmeldung-ticket', { method: 'POST', body: new URLSearchParams(new FormData(f)) });
    if (!r.ok) throw new Error(r.status);
    f.hidden = true;
    ergebnis.textContent = 'Ticket created. The service owner will get back to you.';
  } catch (x) { ergebnis.textContent = 'Not sent (prototype offline?)'; }
});
"""


def zeilen(tabelle: str) -> list[dict[str, Any]]:
    req = urllib.request.Request(f"{BASIS}/data-tables/{TABELLEN[tabelle]}/rows?limit=250",
                                 headers={"X-N8N-API-KEY": SCHLUESSEL})
    return json.load(urllib.request.urlopen(req))["data"]


def esc(wert: Any) -> str:
    """Jedes Feld aus den Tabellen geht maskiert ins HTML, auch Kennungen und Daten."""
    return html.escape(str(wert if wert is not None else ""), quote=True)


def datum(wert: str | None, mit_zeit: bool = False) -> str:
    w = str(wert or "")
    return w[:16].replace("T", " ") if mit_zeit else w[:10]


def seite(titel: str, inhalt: str, breite: int, skript: str = "") -> str:
    return (f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{esc(titel)}</title>"
            f"<style>{STIL} body {{ width: {breite}px; }}</style><body>{inhalt}"
            f"{'<script>' + skript + '</script>' if skript else ''}</body></html>")


def rueckmeldung(k: dict[str, Any]) -> str:
    wert, grund = k.get("rueckmeldung") or "", k.get("rueckmeldung_grund") or ""

    def a(w: Any) -> str:
        return html.escape(str(w or ""), quote=True)

    def knopf(w: str, text: str) -> str:
        return (f"<button type='button' data-wert='{w}'"
                f"{' class=gewaehlt' if wert == w else ''}>{text}</button>")

    def chip(g: str, text: str) -> str:
        return (f"<button type='button' data-grund='{g}'"
                f"{' class=gewaehlt' if grund == g else ''}>{html.escape(text)}</button>")

    return f"""
    <div class='rueckmeldung' data-kontakt='{a(k['kontakt_id'])}' data-stand='{a(k['uebersicht_stand'])}' data-grund='{a(grund)}'>
      <div class='knoepfe'>{knopf('hilfreich', '👍 Helpful')}{knopf('nicht_hilfreich', '👎 Not helpful')}<span class='status'></span></div>
      <div class='gruende'{'' if wert == 'nicht_hilfreich' else ' hidden'}>
        <div class='knoepfe'><span class='frage'>What is the problem? (optional)</span>{''.join(chip(g, t) for g, t in GRUENDE)}</div>
        <a class='details' href='ticket.html' target='_blank'>Report details to the IT service desk ↗</a>
        <div class='klein'>Opens a ticket with this contact and version filled in. Please no patient data; adverse events go through the drug safety route.</div>
      </div>
    </div>"""


def kontaktseite(k: dict[str, Any], ereignisse: list[dict[str, Any]]) -> str:
    eigene = sorted([e for e in ereignisse if e["kontakt_id"] == k["kontakt_id"] and not e.get("entfernt_am")],
                    key=lambda e: e["zeitpunkt"], reverse=True)
    links = "".join(
        f"<div class='feld'><span>{n}</span>{html.escape(str(w))}</div>" for n, w in [
            ("Role", k["rolle"]), ("Location", f"{k['ort']}, {k['markt']}"),
            ("Contact owner", k["inhaber_rep"]), ("Next meeting", datum(k["naechster_termin"], True)),
            ("Messaging consent", "yes" if k["einwilligung"] else "withdrawn")])
    zeitleiste = ""
    for e in eigene:
        name, farbe = QUELLEN.get(e["quelle"], (e["quelle"], "#52606d"))
        pv = ("<span class='pv'>shared with drug safety</span>"
              if e["sicherheit_status"] not in ("", "keine") else "")
        text = esc(e["text"]).replace("\n", "<br>")
        zeitleiste += (f"<div class='ereignis'><div class='zeile'><span class='id'>{esc(e['ereignis_id'])}</span>"
                       f"<span class='quelle' style='background:{farbe}'>{esc(name)}</span>"
                       f"{esc(datum(e['zeitpunkt']))} {pv}</div>{text}</div>")
    # Gemeldet mit „gehört nicht hinein“: Übersicht bleibt sichtbar, mit Hinweis; herausnehmen entscheidet ein Mensch.
    # k["uebersicht"] ist HTML aus festen Bausteinen, den Text des Modells hat Ablauf 3 schon maskiert.
    uebersicht = (MELDUNG_HTML if k.get("uebersicht_gemeldet") else "") + k["uebersicht"] + rueckmeldung(k)
    inhalt = f"""
<div class='band'><b>CRM · Contact</b><span class='hinweis'>Prototype with fictitious data · CRM view simulated</span></div>
<div class='seite'>
  <div class='karte'><h1>{html.escape(k['name'])}</h1>{links}</div>
  <div class='karte ki'>
    <div class='kopf'><h2>Contact overview</h2><span class='marke'>AI summary · updated {esc(datum(k['uebersicht_stand'], True))} UTC</span></div>
    <div class='inhalt-uebersicht'>{uebersicht}</div>
  </div>
  <div class='karte ausblenden'><h2>Timeline · all sources ({len(eigene)})</h2>{zeitleiste}</div>
</div>"""
    return seite(k["name"], inhalt, 1600, SKRIPT_RUECKMELDUNG).replace("<body>", "<body class='kontakt'>")


def ticketseite() -> str:
    gruende = "".join(f"<option value='{g}'>{html.escape(t)}</option>" for g, t in GRUENDE)
    inhalt = f"""
<div class='band'><b>IT Service Desk · New ticket</b><span class='hinweis'>Ticket system simulated (prototype)</span></div>
<div class='seite' style='display:block;height:auto'><div class='karte'>
<h2>Feedback on a contact overview</h2>
<form class='ticket'>
  <label>Contact</label><input name='kontakt_id' readonly>
  <label>Overview version</label><input name='stand' readonly>
  <label>Reason</label><select name='grund'><option value=''>not specified</option>{gruende}</select>
  <label>What exactly is wrong?</label><textarea name='beschreibung' required></textarea>
  <div class='warnung'>Please do not enter patient data (names, initials, age). Suspected adverse events or product complaints: use the drug safety reporting route, not this form.</div>
  <button type='submit'>Create ticket</button>
</form>
<p class='ergebnis'></p>
</div></div>"""
    return seite("New ticket", inhalt, 1100, SKRIPT_TICKET)


def hinweisseite(hinweise: list[dict[str, Any]], kontakte: list[dict[str, Any]]) -> str:
    namen = {k["kontakt_id"]: k["name"] for k in kontakte}
    reihen = "".join(
        f"<tr><td><b>{esc(h['ereignis_id'])}</b><br><small>{esc(QUELLEN.get(h['quelle'], (h['quelle'],))[0])}</small></td>"
        f"<td>{esc(namen.get(h['kontakt_id'], h['kontakt_id']))}</td><td>{esc(datum(h['eingang'], True))}</td>"
        f"<td><span class='kat {esc(h['kategorie'])}'>{esc(h['kategorie'])}</span></td>"
        f"<td>„{esc(h['auszug'])}“<br><small>{esc(h['begruendung'])}</small></td>"
        f"<td>{esc(h['status'])}</td></tr>" for h in sorted(hinweise, key=lambda h: h["eingang"]))
    inhalt = f"""
<div class='band'><b>Vorlage an die Arzneimittelsicherheit</b><span class='hinweis'>Prototyp mit erfundenen Daten · Mensch entscheidet, Meldepflicht des MedReps bleibt</span></div>
<div class='seite' style='display:block;height:auto'><div class='karte'>
<table><tr><th>Ereignis</th><th>Kontakt</th><th>Eingang (UTC)</th><th>Kategorie</th><th>Auszug und Begründung</th><th>Status</th></tr>{reihen}</table>
</div></div>"""
    return seite("Sicherheitshinweise", inhalt, 1600)


def main() -> int:
    AUSGABE.mkdir(exist_ok=True)
    kontakte, ereignisse = zeilen("kontakte"), zeilen("ereignisse")
    for k in kontakte:
        if k["uebersicht"] and k["einwilligung"]:
            datei = AUSGABE / f"kontakt_{k['kontakt_id']}.html"
            datei.write_text(kontaktseite(k, ereignisse))
            print(datei)
    datei = AUSGABE / "ticket.html"
    datei.write_text(ticketseite())
    print(datei)
    datei = AUSGABE / "sicherheitshinweise.html"
    datei.write_text(hinweisseite(zeilen("sicherheitshinweise"), kontakte))
    print(datei)
    return 0


if __name__ == "__main__":
    sys.exit(main())
