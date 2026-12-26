"""Der Schnellstart der README gegen ein echtes n8n, danach die Fälle, die nur ein laufender Ablauf zeigt.

Aufruf (Docker läuft):  python3 tests/durchlauf.py [Name eines Tests ...]
Arbeitet in einer Kopie des Repos in einem Temp-Ordner, mit eigenem Projektnamen, Container, Volume und Port,
und räumt beides am Ende weg; eine eingerichtete Instanz bleibt unberührt. An die Stelle der Messages API
tritt tests/attrappe.js, der Lauf kostet also nichts. Er sagt damit auch nichts über die Güte der Prompts.

Exit-Codes wie unittest: 0 bestanden, 1 gescheitert.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

ORDNER = Path(__file__).resolve().parent.parent
NAME = f"n8n-durchlauf-{os.getpid()}"
Zeile = dict[str, Any]


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def jetzt(**abstand: float) -> str:
    return (datetime.now(UTC) + timedelta(**abstand)).isoformat(timespec="milliseconds")


class Durchlauf(unittest.TestCase):
    kopie: Path
    adresse: str
    temp: "tempfile.TemporaryDirectory[str]"

    # ------------------------------------------------------------ Aufbau und Abbau

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory(prefix="n8n-durchlauf-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.kopie = Path(cls.temp.name).resolve() / "repo"
        shutil.copytree(ORDNER, cls.kopie, ignore=shutil.ignore_patterns(
            ".n8n-daten*", "ansicht", ".git", ".env*", "__pycache__", ".ruff_cache", "bilder"))
        port = freier_port()
        cls.adresse = f"http://127.0.0.1:{port}"
        compose = cls.kopie / "docker-compose.yml"
        text = compose.read_text(encoding="utf-8")
        for alt, neu in (("name: n8n-kontaktuebersicht\n\n", f"name: {NAME}\n\n"),
                         ("container_name: n8n-kontaktuebersicht", f"container_name: {NAME}"),
                         ('"127.0.0.1:5678:5678"', f'"127.0.0.1:{port}:5678"')):
            if text.count(alt) != 1:
                raise AssertionError(f"docker-compose.yml: {alt!r} nicht genau einmal gefunden")
            text = text.replace(alt, neu)
        compose.write_text(text, encoding="utf-8")
        skript = cls.kopie / "werkzeuge" / "ablaeufe.py"
        text = skript.read_text(encoding="utf-8")
        if text.count('"https://api.anthropic.com/v1/messages"') != 1:
            raise AssertionError("ablaeufe.py: Adresse der Messages API nicht genau einmal gefunden")
        skript.write_text(text.replace("https://api.anthropic.com/", "http://127.0.0.1:9999/"), encoding="utf-8")

        cls.addClassCleanup(cls.befehl, "docker", "compose", "down", "--volumes")
        cls.befehl("docker", "compose", "up", "-d")
        cls.werkzeug("instanz.py")
        cls.werkzeug("einrichten.py", "--neu", ANTHROPIC_API_KEY="attrappe-1")
        cls.werkzeug("ablaeufe.py")
        cls.befehl("docker", "cp", str(ORDNER / "tests" / "attrappe.js"), f"{NAME}:/tmp/attrappe.js")
        cls.befehl("docker", "exec", "-d", NAME, "node", "/tmp/attrappe.js")

    def setUp(self) -> None:
        # --neu behält die Kennungen, die Abläufe werden zwischen den Tests nicht neu eingespielt
        if "ablaeufe.py" in self.werkzeug("einrichten.py", "--neu"):  # nur wenn ein Test eine Tabelle gelöscht hat
            self.werkzeug("ablaeufe.py")
        self.steuern()

    @classmethod
    def befehl(cls, *teile: str, eingabe: str | None = None, scheitert: bool = False, **umgebung: str) -> str:
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"} | umgebung
        lauf = subprocess.run(teile, cwd=cls.kopie, env=env, input=eingabe, capture_output=True, text=True,
                              encoding="utf-8", timeout=600, check=False)
        if (lauf.returncode != 0) != scheitert:
            raise AssertionError(f"{' '.join(teile)}: Exit-Code {lauf.returncode}\n{lauf.stdout}{lauf.stderr}")
        return lauf.stdout + lauf.stderr

    @classmethod
    def werkzeug(cls, name: str, *optionen: str, scheitert: bool = False, **umgebung: str) -> str:
        return cls.befehl(sys.executable, "-I", f"werkzeuge/{name}", *optionen, scheitert=scheitert, **umgebung)

    # ------------------------------------------------------------ Zugriff auf Attrappe, Webhooks und Tabellen

    def steuern(self, *regeln: Zeile) -> None:
        """Regeln der Attrappe setzen und ihr Protokoll leeren."""
        self.befehl("docker", "exec", "-i", NAME, "sh", "-c",
                    "cat > /tmp/steuerung.json; : > /tmp/anfragen.jsonl", eingabe=json.dumps(regeln))

    def anfragen(self) -> list[Zeile]:
        return [json.loads(z) for z in self.befehl("docker", "exec", NAME, "cat", "/tmp/anfragen.jsonl").split("\n") if z]

    def kopfzeile(self) -> dict[str, str]:
        name, wert = (self.kopie / ".n8n-daten" / "webhook-kopf.txt").read_text(encoding="utf-8").strip().split(": ")
        return {name: wert}

    def webhook(self, pfad: str, daten: str = "", kopf: dict[str, str] | None = None) -> tuple[int, Any]:
        anfrage = urllib.request.Request(f"{self.adresse}/webhook/{pfad}", data=daten.encode(), method="POST",
                                         headers=self.kopfzeile() if kopf is None else kopf)
        try:
            with urllib.request.urlopen(anfrage, timeout=120) as antwort:
                return antwort.status, json.loads(antwort.read() or "null")
        except urllib.error.HTTPError as fehler:
            with fehler:
                return fehler.code, fehler.read().decode()

    def starten(self, *pfade: str) -> None:
        for pfad in pfade:
            status, antwort = self.webhook(pfad)
            self.assertEqual(status, 200, f"{pfad}: {antwort}")

    def daneben(self, pfad: str) -> threading.Thread:
        """Startet einen Ablauf, der wegen der verzögerten Attrappe noch läuft, wenn der Test weitermacht."""
        faden = threading.Thread(target=self.webhook, args=(pfad,))
        faden.start()
        self.warten_auf(lambda: bool(self.anfragen()), f"erste Modellanfrage von {pfad}")
        return faden

    def warten_auf(self, bedingung: Any, was: str) -> None:
        ende = time.monotonic() + 60
        while not bedingung():
            self.assertLess(time.monotonic(), ende, f"{was} kam nicht")
            time.sleep(0.2)

    def api(self, methode: str, pfad: str, daten: Any = None) -> Any:
        schluessel = (self.kopie / ".n8n-daten" / "api-key.txt").read_text(encoding="utf-8")
        anfrage = urllib.request.Request(
            f"{self.adresse}/api/v1{pfad}", data=json.dumps(daten).encode() if daten is not None else None,
            method=methode, headers={"X-N8N-API-KEY": schluessel, "Content-Type": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=30) as antwort:
            return json.loads(antwort.read() or "null")

    def kennung(self, tabelle: str) -> str:
        return str(json.loads((self.kopie / ".n8n-daten" / "tabellen.json").read_text(encoding="utf-8"))[tabelle])

    def zeilen(self, tabelle: str) -> list[Zeile]:
        return list(self.api("GET", f"/data-tables/{self.kennung(tabelle)}/rows?limit=250")["data"])

    def ereignis(self, nr: str) -> Zeile:
        return next(e for e in self.zeilen("ereignisse") if e["ereignis_id"] == nr)

    def kontakt(self, nr: str) -> Zeile:
        return next(k for k in self.zeilen("kontakte") if k["kontakt_id"] == nr)

    def alarme(self, art: str) -> list[str]:
        return [a["meldung"] for a in self.zeilen("alarme") if a["art"] == art]

    def einfuegen(self, tabelle: str, *zeilen: Zeile) -> None:
        self.api("POST", f"/data-tables/{self.kennung(tabelle)}/rows", {"data": list(zeilen)})

    def aendern(self, tabelle: str, spalte: str, wert: str, **daten: Any) -> None:
        self.api("PATCH", f"/data-tables/{self.kennung(tabelle)}/rows/update", {
            "filter": {"type": "and", "filters": [{"columnName": spalte, "condition": "eq", "value": wert}]},
            "data": daten})

    def termin(self, nr: str, **daten: Any) -> None:
        """Ändert einen Termin im CRM und übernimmt ihn mit Ablauf 1."""
        self.aendern("crm_meetings", "meeting_id", nr, geaendert_am=jetzt(), **daten)
        self.starten("meetings-einsammeln")

    def whatsapp(self, nr: str, text: str, **daten: Any) -> Zeile:
        return {"ereignis_id": nr, "kontakt_id": "K-GH-001", "quelle": "whatsapp", "quell_id": nr, "text": text,
                "zeitpunkt": jetzt(), "verfasser": "Dr. Samuel Addo", "sprache": "en", "hash": nr,
                "sicherheit_status": "", **daten}

    # ------------------------------------------------------------ Tests

    def test_schnellstart_und_bedienen(self) -> None:
        self.starten("meetings-einsammeln", "kontrollpunkt", "kontaktuebersicht", "veraltungspruefung")
        self.assertEqual([a["uebersicht"] for a in self.anfragen()].count(False), 22)
        self.assertEqual([k["kontakt_id"] for k in self.zeilen("kontakte") if k["uebersicht_ereignisse"]],
                         ["K-GH-001", "K-CI-002", "K-GH-004"])
        self.assertEqual(self.zeilen("alarme"), [])
        self.assertEqual(len(self.zeilen("laeufe")), 1)
        self.steuern()
        self.starten("meetings-einsammeln", "kontrollpunkt", "kontaktuebersicht")
        self.assertEqual(self.anfragen(), [])  # ein zweiter Lauf ohne Neues ruft kein Modell auf
        self.werkzeug("ansicht.py")
        seiten = {p.name for p in (self.kopie / "ansicht").iterdir()}
        self.assertEqual(seiten, {"kontakt_K-GH-001.html", "kontakt_K-CI-002.html", "kontakt_K-GH-004.html",
                                  "ticket.html", "sicherheitshinweise.html"})

    def test_webhooks_weisen_fremde_ab(self) -> None:
        name = next(iter(self.kopfzeile()))
        for pfad in ("meetings-einsammeln", "kontrollpunkt", "kontaktuebersicht", "veraltungspruefung",
                     "rueckmeldung", "rueckmeldung-ticket"):
            for kopf in ({}, {name: "falsch"}, {"Origin": "http://evil.example"}):
                status, antwort = self.webhook(pfad, "kontakt_id=K-GH-001&wert=nicht_hilfreich"
                                                     "&grund=gehoert_nicht_hinein&beschreibung=x", kopf)
                self.assertEqual(status, 403, f"{pfad} {kopf}: {antwort}")
        self.assertEqual((self.anfragen(), self.zeilen("alarme")), ([], []))
        self.assertFalse(self.kontakt("K-GH-001")["uebersicht_gemeldet"])

    def test_eine_abgelehnte_nachricht_haelt_die_uebrigen_nicht_auf(self) -> None:
        self.steuern({"enthaelt": "price list", "stop_reason": "refusal"},      # niemand sonst
                     {"enthaelt": "product characteristics", "stop_reason": "refusal"})
        self.starten("kontrollpunkt")
        e = {z["ereignis_id"]: z for z in self.zeilen("ereignisse")}
        self.assertEqual([n for n, z in e.items() if not z["sicherheit_geprueft_am"]], ["E-0201"])
        self.assertEqual(e["E-0201"]["sicherheit_status"], "gescheitert")
        self.assertEqual({h["ereignis_id"] for h in self.zeilen("sicherheitshinweise")}, {"E-0007", "E-0104"})
        self.assertEqual(len(self.zeilen("alarme")), 1)
        self.steuern()
        self.starten("kontrollpunkt")
        self.assertEqual(self.anfragen(), [])
        self.starten("veraltungspruefung")
        self.assertTrue(any("E-0201" in m for m in self.alarme("nachricht_nicht_eingeordnet")[1:]))
        self.werkzeug("ansicht.py")
        self.assertIn("E-0201", (self.kopie / "ansicht" / "sicherheitshinweise.html").read_text(encoding="utf-8"))
        self.werkzeug("freigeben.py", "nachricht", "E-0201")
        self.starten("kontrollpunkt")
        self.assertEqual(len(self.anfragen()), 1)
        self.assertEqual(self.ereignis("E-0201")["sicherheit_status"], "keine")
        self.werkzeug("freigeben.py", "nachricht", "E-0201", scheitert=True)

    def test_von_hand_eingeordnete_nachricht_wird_vorgelegt(self) -> None:
        self.steuern({"enthaelt": "metformin 500 is out of stock", "stop_reason": "max_tokens"})
        self.starten("kontrollpunkt")
        self.werkzeug("freigeben.py", "nachricht", "E-0002", "--kategorie", "unklar", "--begruendung", "Unklare Lage")
        self.assertIn("E-0002", {h["ereignis_id"] for h in self.zeilen("sicherheitshinweise")})
        self.assertTrue(self.ereignis("E-0002")["sicherheit_geprueft_am"])

    def test_gestoerter_dienst_wird_im_naechsten_lauf_nachgeholt(self) -> None:
        # E-0001 steht vorn: n8n wiederholt bei retryOnFail den ganzen Stapel, wenn der erste Eintrag scheitert
        self.steuern({"enthaelt": "First visit after the platform", "status": 529})
        self.starten("kontrollpunkt")
        self.assertEqual(len(self.anfragen()), 18)
        e = self.ereignis("E-0001")
        self.assertEqual((e["sicherheit_status"], e["sicherheit_geprueft_am"]), ("", None))
        self.assertIn("HTTP 529", self.alarme("modell_nicht_erreichbar")[0])
        self.steuern()
        self.starten("kontrollpunkt")
        self.assertEqual(len(self.anfragen()), 1)
        self.assertTrue(self.ereignis("E-0001")["sicherheit_geprueft_am"])

    def test_eine_verworfene_uebersicht_haelt_die_uebrigen_nicht_auf(self) -> None:
        self.starten("kontrollpunkt")
        self.steuern({"enthaelt": "Kontakt: Dr. Grace Ofori", "stop_reason": "refusal"})
        self.starten("kontaktuebersicht")
        self.assertTrue(self.kontakt("K-GH-001")["uebersicht_ereignisse"])
        self.assertFalse(self.kontakt("K-GH-004")["uebersicht_ereignisse"])
        self.assertIn("K-GH-004", self.alarme("uebersicht_verworfen")[0])
        self.assertIn("gescheitert: K-GH-004", self.zeilen("laeufe")[0]["ergebnis"])

    def test_waehrend_der_pruefung_geaenderter_text_bleibt_ungeprueft(self) -> None:
        self.starten("meetings-einsammeln", "kontrollpunkt")
        self.termin("M-5301", notizen="<p>First change</p>")
        self.steuern({"enthaelt": "First change", "ms": 4000})
        lauf = self.daneben("kontrollpunkt")
        self.termin("M-5301", notizen="<p>One patient developed a severe rash</p>")
        lauf.join()
        self.assertIsNone(self.ereignis("CRM-M-5301")["sicherheit_geprueft_am"])
        self.steuern()
        self.starten("kontrollpunkt")
        self.assertIn("CRM-M-5301", {h["ereignis_id"] for h in self.zeilen("sicherheitshinweise")})

    def test_waehrend_der_uebersicht_gepruefte_nachricht_kommt_im_naechsten_lauf(self) -> None:
        self.starten("kontrollpunkt")
        self.steuern({"enthaelt": "Zielsprache", "ms": 4000})
        lauf = self.daneben("kontaktuebersicht")
        self.einfuegen("ereignisse", self.whatsapp("E-9102", "One more thing"))
        self.starten("kontrollpunkt")
        lauf.join()
        self.assertNotIn("E-9102", self.kontakt("K-GH-001")["uebersicht"])
        self.steuern()
        self.starten("kontaktuebersicht")
        self.assertIn("E-9102", self.kontakt("K-GH-001")["uebersicht"])
        self.assertEqual(len(self.anfragen()), 1)

    def test_scheitert_das_vorlegen_gilt_nichts_als_geprueft(self) -> None:
        self.api("DELETE", f"/data-tables/{self.kennung('sicherheitshinweise')}")
        self.assertEqual(self.webhook("kontrollpunkt")[0], 500)
        self.assertEqual([e for e in self.zeilen("ereignisse") if e["sicherheit_geprueft_am"]], [])
        self.warten_auf(lambda: len(self.alarme("fehler")) == 1, "Alarm des Fehlerablaufs")
        self.assertIn("ablaeufe.py", self.werkzeug("einrichten.py"))  # legt die Tabelle an und sagt, was folgen muss
        self.werkzeug("ablaeufe.py")
        self.starten("kontrollpunkt")
        self.assertEqual({h["ereignis_id"] for h in self.zeilen("sicherheitshinweise")}, {"E-0007", "E-0104"})

    def test_zwei_laeufe_zugleich_legen_einmal_vor(self) -> None:
        self.steuern({"enthaelt": "<nachricht-", "ms": 3000})
        lauf = self.daneben("kontrollpunkt")
        self.starten("kontrollpunkt")
        lauf.join()
        self.assertEqual(len(self.anfragen()), 36)  # beide Läufe haben alle 18 geprüft, sie liefen also zugleich
        self.assertEqual(sorted(h["ereignis_id"] for h in self.zeilen("sicherheitshinweise")), ["E-0007", "E-0104"])

    def test_leere_ereignisse_und_fehlendes_wasserzeichen(self) -> None:
        for tabelle in ("ereignisse", "zustand"):
            self.api("DELETE", f"/data-tables/{self.kennung(tabelle)}/rows/clear")
        self.starten("meetings-einsammeln")
        self.assertEqual(len(self.zeilen("ereignisse")), 4)
        self.assertEqual(self.zeilen("zustand")[0]["wert"], "2026-12-08T16:35:00.000Z")

    def test_termin_umgehaengt_unbekannt_zurueckgezogen(self) -> None:
        self.starten("meetings-einsammeln")
        self.termin("M-5101", notizen="<p>A patient has a rash</p>")
        self.starten("kontrollpunkt", "kontaktuebersicht")
        self.termin("M-5101", kontakt_id="K-GH-004")
        self.assertEqual(self.ereignis("CRM-M-5101")["kontakt_id"], "K-GH-004")
        self.assertEqual({h["kontakt_id"] for h in self.zeilen("sicherheitshinweise") if h["ereignis_id"] == "CRM-M-5101"},
                         {"K-GH-004"})
        self.starten("kontaktuebersicht")
        self.assertNotIn("CRM-M-5101", self.kontakt("K-CI-002")["uebersicht"])
        self.assertIn("CRM-M-5101", self.kontakt("K-GH-004")["uebersicht"])

        self.termin("M-5101", status="held")
        self.starten("meetings-einsammeln")
        self.assertIsNone(self.ereignis("CRM-M-5101")["entfernt_am"])
        self.assertEqual(len(self.alarme("unbekannter_terminstatus")), 1)  # eine Zeile, auch nach zwei Läufen

        self.termin("M-5101", status="Not Held")
        self.starten("kontaktuebersicht")
        self.assertNotIn("CRM-M-5101", self.kontakt("K-GH-004")["uebersicht"])
        self.termin("M-5101", status="Held")
        self.starten("kontaktuebersicht")
        self.assertIn("CRM-M-5101", self.kontakt("K-GH-004")["uebersicht"])

    def test_uebersicht_ohne_grundlage_kommt_weg(self) -> None:
        self.einfuegen("kontakte", {"kontakt_id": "K-NEU", "name": "Dr. Neu", "rolle": "x", "ort": "x", "markt": "x",
                                    "inhaber_rep": "x", "rep_sprache": "de", "einwilligung": True, "uebersicht": ""})
        self.termin("M-5101", kontakt_id="K-NEU")
        self.starten("kontrollpunkt", "kontaktuebersicht")
        self.assertIn("CRM-M-5101", self.kontakt("K-NEU")["uebersicht"])
        self.werkzeug("ansicht.py")
        self.assertTrue((self.kopie / "ansicht" / "kontakt_K-NEU.html").exists())
        self.termin("M-5101", geloescht_am=jetzt())
        self.starten("kontaktuebersicht")
        self.assertEqual(self.kontakt("K-NEU")["uebersicht"], "")
        self.assertIn("gelöscht", self.werkzeug("ansicht.py"))
        self.assertFalse((self.kopie / "ansicht" / "kontakt_K-NEU.html").exists())

    def test_widerruf_loescht_die_seite(self) -> None:
        self.werkzeug("ansicht.py")
        self.aendern("kontakte", "kontakt_id", "K-GH-004", einwilligung=False)
        self.werkzeug("ansicht.py")
        self.assertFalse((self.kopie / "ansicht" / "kontakt_K-GH-004.html").exists())

    def test_rueckmeldung_gemeldet_und_freigegeben(self) -> None:
        self.starten("kontrollpunkt", "kontaktuebersicht")
        melden = "kontakt_id=K-GH-001&wert=nicht_hilfreich&grund=gehoert_nicht_hinein"
        self.assertEqual(self.webhook("rueckmeldung", melden)[1]["gemeldet"], True)
        self.assertEqual(self.webhook("rueckmeldung", "kontakt_id=K-GH-001&wert=hilfreich")[1]["gemeldet"], True)
        self.einfuegen("ereignisse", self.whatsapp("E-9001", "News"))
        self.starten("kontrollpunkt", "kontaktuebersicht")
        self.assertNotIn("E-9001", self.kontakt("K-GH-001")["uebersicht"])
        self.werkzeug("freigeben.py", "uebersicht", "K-GH-001", "--verwerfen")
        self.assertEqual(self.kontakt("K-GH-001")["uebersicht"], "")
        self.starten("kontaktuebersicht")
        self.assertIn("E-9001", self.kontakt("K-GH-001")["uebersicht"])
        self.werkzeug("ansicht.py")  # die Bewertung galt der alten Fassung
        self.assertNotIn("class=gewaehlt", (self.kopie / "ansicht" / "kontakt_K-GH-001.html").read_text(encoding="utf-8"))
        self.werkzeug("freigeben.py", "uebersicht", "K-GH-001", scheitert=True)

    def test_langes_ticket_wird_mit_ansage_gekuerzt(self) -> None:
        for laenge, gekuerzt in ((2000, False), (2001, True)):
            status, antwort = self.webhook("rueckmeldung-ticket", "kontakt_id=K-GH-001&beschreibung=" + "a" * laenge)
            self.assertEqual((status, antwort), (200, {"ok": True, "gekuerzt": gekuerzt}))
        self.assertIn("[gekürzt: die ersten 2000 von 2001 Zeichen]", self.alarme("ticket_rueckmeldung")[1])

    def test_mehr_zeilen_als_eine_seite_der_api(self) -> None:
        self.einfuegen("sicherheitshinweise", *(
            {"ereignis_id": f"X-{i:04}", "hash": "x", "kontakt_id": "K-GH-001", "quelle": "whatsapp", "eingang": jetzt(),
             "kategorie": "unklar", "begruendung": "x", "auszug": "x", "status": "offen"} for i in range(300)))
        self.werkzeug("ansicht.py")
        seite = (self.kopie / "ansicht" / "sicherheitshinweise.html").read_text(encoding="utf-8")
        self.assertEqual(len(set(re.findall(r"X-\d{4}", seite))), 300)

    def test_neuer_anthropic_schluessel_kommt_an(self) -> None:
        self.assertIn("ersetzt", self.werkzeug("einrichten.py", ANTHROPIC_API_KEY="attrappe-2"))
        self.starten("kontrollpunkt")
        self.assertEqual({a["schluessel"] for a in self.anfragen()}, {"attrappe-2"})

    def test_abgebrochene_einrichtung_wird_fertig(self) -> None:
        datei = self.kopie / "daten" / "kontakte.json"
        gut = datei.read_text(encoding="utf-8")
        self.addCleanup(datei.write_text, gut, encoding="utf-8")
        datei.write_text(gut[:-3], encoding="utf-8")
        self.werkzeug("einrichten.py", "--neu", scheitert=True)
        self.assertEqual(len(self.zeilen("kontakte")), 4)  # gelesen wird, bevor sich etwas ändert
        # Zustand nach einem Abbruch zwischen Anlegen und Füllen
        merker = self.kopie / ".n8n-daten" / "tabellen.json"
        ids = json.loads(merker.read_text(encoding="utf-8"))
        kennung = ids.pop("kontakte")
        merker.write_text(json.dumps(ids), encoding="utf-8")
        self.api("DELETE", f"/data-tables/{kennung}/rows/clear")
        datei.write_text(gut, encoding="utf-8")
        self.werkzeug("einrichten.py")
        self.assertEqual(len(self.zeilen("kontakte")), 4)

    def test_schluesseldatei_leer_oder_fremd(self) -> None:
        datei = self.kopie / ".n8n-daten" / "api-key.txt"
        gut = datei.read_text(encoding="utf-8")
        datei.write_text("fremd", encoding="utf-8")
        self.assertIn("nimmt den Schlüssel", self.werkzeug("instanz.py", scheitert=True))
        datei.write_text("", encoding="utf-8")
        self.werkzeug("instanz.py")
        self.assertNotIn(datei.read_text(encoding="utf-8"), ("", gut))
        self.assertEqual(datei.stat().st_mode & 0o777, 0o600)
        self.werkzeug("ansicht.py")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *(f"Durchlauf.{n}" if n.startswith("test_") else n for n in sys.argv[1:])])
