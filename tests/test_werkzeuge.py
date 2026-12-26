"""Die Werkzeuge ohne laufendes n8n: Aufruf, Fehlerfälle, Port und die Seiten aus ansicht.py.

Was sie an einer echten Instanz tun, prüft tests/durchlauf.py.
"""

import re
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import ansicht
import gemeinsam
from tests.hilfen import ORDNER, ablaeufe, testsatz

WERKZEUGE = ("instanz.py", "einrichten.py", "ablaeufe.py", "ansicht.py", "freigeben.py")


class Aufruf(unittest.TestCase):
    """Startet die Skripte in einer Kopie, deren Compose-Datei auf einen Port dieses Tests zeigt."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kopie = Path(temp.name)
        for name in ("werkzeuge", "daten", "workflows"):
            shutil.copytree(ORDNER / name, self.kopie / name, ignore=shutil.ignore_patterns("__pycache__"))
        # Ein freier Port; was dort antwortet, entscheidet der einzelne Test
        self.server = socket.socket()
        self.addCleanup(self.server.close)
        self.server.bind(("127.0.0.1", 0))
        self.port = self.server.getsockname()[1]
        compose = (ORDNER / "docker-compose.yml").read_text(encoding="utf-8")
        (self.kopie / "docker-compose.yml").write_text(
            compose.replace("127.0.0.1:5678:5678", f"127.0.0.1:{self.port}:5678"), encoding="utf-8")
        daten = self.kopie / ".n8n-daten"
        daten.mkdir()
        for name, text in (("api-key.txt", "k"), ("credential.json", '{"id": "a", "webhook": "b"}'),
                           ("webhook-kopf.txt", "X-Webhook-Schluessel: w"),
                           ("tabellen.json", str({n: n for n in gemeinsam.TABELLEN}).replace("'", '"'))):
            (daten / name).write_text(text, encoding="utf-8")

    def lauf(self, *teile: str) -> subprocess.CompletedProcess[str]:
        # warn_default_encoding macht jedes Lesen und Schreiben ohne encoding= zum Fehler
        return subprocess.run([sys.executable, "-I", "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                               f"werkzeuge/{teile[0]}", *teile[1:]], cwd=self.kopie, capture_output=True,
                              text=True, encoding="utf-8", timeout=20, check=False)

    def meldung(self, *teile: str) -> str:
        r = self.lauf(*teile)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        return r.stderr

    AUFRUFE = (("einrichten.py",), ("ablaeufe.py",), ("ansicht.py",), ("freigeben.py", "uebersicht", "K-1"))

    def test_n8n_laeuft_nicht(self) -> None:
        self.server.close()
        for aufruf in self.AUFRUFE:
            with self.subTest(aufruf):
                text = self.meldung(*aufruf)
                self.assertIn("docker compose up -d", text)
                self.assertIn(f":{self.port}", text)  # der Port kommt aus docker-compose.yml

    def test_n8n_antwortet_nicht(self) -> None:
        self.server.listen()  # nimmt an und schweigt
        skript = self.kopie / "werkzeuge" / "gemeinsam.py"
        text = skript.read_text(encoding="utf-8")
        self.assertEqual(text.count("FRIST = 30"), 1)
        skript.write_text(text.replace("FRIST = 30", "FRIST = 1"), encoding="utf-8")
        for aufruf in self.AUFRUFE:
            with self.subTest(aufruf):
                self.assertIn("antwortet nicht", self.meldung(*aufruf))

    def test_unbekannte_option_und_hilfe_tun_nichts(self) -> None:
        for name in WERKZEUGE:
            with self.subTest(name):
                self.assertEqual(self.lauf(name, "--nur-datei").returncode, 2)
                hilfe = self.lauf(name, "--help")
                self.assertEqual(hilfe.returncode, 0)
                self.assertIn("Exit-Codes", hilfe.stdout)
                self.assertNotIn("antwortet nicht", hilfe.stderr)

    def test_leere_schluesseldatei(self) -> None:
        (self.kopie / ".n8n-daten" / "api-key.txt").write_text("", encoding="utf-8")
        self.assertIn("api-key.txt fehlt oder ist leer", self.meldung("ansicht.py"))

    def test_nur_dateien_braucht_kein_n8n(self) -> None:
        shutil.rmtree(self.kopie / "workflows")
        self.assertEqual(self.lauf("ablaeufe.py", "--nur-dateien").returncode, 0)
        self.assertEqual({p.name for p in (self.kopie / "workflows").iterdir()}, set(ablaeufe.dateien()))


class Ablage(unittest.TestCase):
    def test_gescheitertes_schreiben_laesst_die_alte_datei_stehen(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            ziel = Path(ordner) / "api-key.txt"
            for vorher in (None, "alt"):
                if vorher:
                    ziel.write_text(vorher, encoding="utf-8")
                with mock.patch("os.fdopen", side_effect=OSError(28, "No space left on device")), \
                        self.assertRaises(OSError):
                    gemeinsam.ersetze(ziel, "neu", 0o600)
                self.assertEqual(ziel.read_text(encoding="utf-8") if ziel.exists() else None, vorher)
                self.assertEqual([p.name for p in Path(ordner).iterdir()], ["api-key.txt"] if vorher else [])
            gemeinsam.ersetze(ziel, "neu", 0o600)
            self.assertEqual((ziel.read_text(encoding="utf-8"), ziel.stat().st_mode & 0o777), ("neu", 0o600))


class Seiten(unittest.TestCase):
    def setUp(self) -> None:
        kopf = mock.patch.object(ansicht, "webhook_kopf", return_value=("X-Webhook-Schluessel", "geheim"))
        kopf.start()
        self.addCleanup(kopf.stop)

    @staticmethod
    def kontakt(**felder: Any) -> dict[str, Any]:
        k = next(k for k in testsatz("kontakte") if k["kontakt_id"] == "K-GH-001")
        return {**k, "uebersicht": "<p>x</p>", "uebersicht_stand": "2026-12-19T02:00:00.000Z", **felder}

    @staticmethod
    def ereignisse(**felder: Any) -> list[dict[str, Any]]:
        return [{**e, "hash": "h", "sicherheit_status": "keine", "sicherheit_begruendung": "",
                 "sicherheit_geprueft_am": "2026-12-19T01:00:00.000Z", **felder} for e in testsatz("ereignisse")]

    def test_felder_sind_maskiert(self) -> None:
        boese = "<img src=x onerror=alert(1)>'\""
        felder = dict.fromkeys(("name", "rolle", "ort", "markt", "inhaber_rep"), boese)
        seite = ansicht.kontaktseite(self.kontakt(**felder), self.ereignisse(text=boese, quelle=boese))
        self.assertNotIn("<img", seite)
        hinweis = dict.fromkeys(("ereignis_id", "kontakt_id", "quelle", "eingang", "kategorie", "begruendung",
                                 "auszug", "status", "hash"), boese)
        self.assertNotIn("<img", ansicht.hinweisseite([hinweis], [], []))

    def test_alle_nachrichten_ohne_feste_hoehe(self) -> None:
        seite = ansicht.kontaktseite(self.kontakt(), self.ereignisse())
        self.assertEqual(seite.count("<div class='ereignis'>"), 9)
        stil = re.sub(r"min-height|line-height", "", ansicht.STIL)
        self.assertNotRegex(stil, r"[{;]\s*height:")
        self.assertNotIn("overflow: hidden", stil)
        self.assertNotRegex(seite, r"body \{ width:")

    def test_jede_uhrzeit_nennt_ihre_zeitzone(self) -> None:
        seite = ansicht.kontaktseite(self.kontakt(naechster_termin="2026-12-16T15:00:00.000Z"), [])
        self.assertIn("Next meeting</span>2026-12-16 15:00 UTC<", seite)
        self.assertNotRegex(seite, r"\d\d:\d\d(?! UTC)(?=[ <])")

    def test_vorgelegt_heisst_nicht_gemeldet(self) -> None:
        seite = ansicht.kontaktseite(self.kontakt(), self.ereignisse(sicherheit_status="nebenwirkung"))
        self.assertIn("flagged for drug safety review, not reported", seite)
        self.assertNotIn("shared with", seite)

    def test_bewertung_gehoert_zu_ihrer_fassung(self) -> None:
        for am, gilt in (("2026-12-19T02:00:01.000Z", True), ("2026-12-19T01:59:59.000Z", False), (None, False)):
            seite = ansicht.kontaktseite(self.kontakt(rueckmeldung="nicht_hilfreich", rueckmeldung_grund="veraltet",
                                                      rueckmeldung_am=am), [])
            self.assertEqual(seite.count("class=gewaehlt"), 2 if gilt else 0, am)

    def test_ohne_woertlichen_auszug_steht_die_nachricht_da(self) -> None:
        e = self.ereignisse()[0]
        hinweis = {**e, "eingang": e["zeitpunkt"], "kategorie": "unklar", "begruendung": "x", "status": "offen"}
        self.assertIn("Ganze Nachricht: Visit report: First visit", ansicht.hinweisseite([{**hinweis, "auszug": ""}], [], [e]))
        self.assertIn("„first visit“", ansicht.hinweisseite([{**hinweis, "auszug": "first visit"}], [], [e]))

    def test_seiten_senden_die_kopfzeile(self) -> None:
        for seite in (ansicht.kontaktseite(self.kontakt(), []), ansicht.ticketseite()):
            self.assertIn('headers: { "X-Webhook-Schluessel": "geheim" }', seite)


if __name__ == "__main__":
    unittest.main()
