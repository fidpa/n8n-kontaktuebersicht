"""Gibt frei, was auf einen Menschen wartet: gemeldete Übersichten und nicht eingeordnete Nachrichten.

Aufruf (n8n läuft):
  python3 -I werkzeuge/freigeben.py uebersicht K-GH-001              Meldung unbegründet, Übersicht bleibt
  python3 -I werkzeuge/freigeben.py uebersicht K-GH-001 --verwerfen  Meldung bestätigt, der nächste Lauf von
                                                                     Ablauf 3 erzeugt eine neue
  python3 -I werkzeuge/freigeben.py nachricht E-0201                 das Modell noch einmal fragen
  python3 -I werkzeuge/freigeben.py nachricht E-0201 --kategorie keine --begruendung "Nur eine Preisfrage"
                                                                     selbst einordnen, ohne Modell

Eine gemeldete Übersicht erneuert Ablauf 3 nicht, bis sie hier freigegeben ist. Eine nicht eingeordnete
Nachricht gilt als ungeprüft und fehlt in der Übersicht. Wer sie selbst einordnet, legt sie mit jeder Kategorie
außer keine auch der Arzneimittelsicherheit vor.

Exit-Codes: 0 freigegeben, 1 nichts freizugeben oder gescheitert (mit Meldung), 2 falscher Aufruf.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parent))
from gemeinsam import (  # noqa: E402  erst nach dem Suchpfad
    GESCHEITERT,
    KATEGORIEN,
    anfrage,
    kennungen,
    parser,
    zeilen,
)


def schreiben(methode: str, aktion: str, tabelle: str, bedingungen: dict[str, Any], daten: dict[str, Any]) -> None:
    filter_ = {"type": "and", "filters": [{"columnName": s, "condition": "eq", "value": w}
                                          for s, w in bedingungen.items()]}
    anfrage(methode, f"/data-tables/{kennungen()[tabelle]}/rows/{aktion}", {"filter": filter_, "data": daten})


def eine(tabelle: str, spalte: str, wert: str) -> dict[str, Any]:
    treffer = [z for z in zeilen(tabelle) if z[spalte] == wert]
    if len(treffer) != 1:
        raise SystemExit(f"{wert}: {len(treffer)} Zeilen in der Tabelle {tabelle}, genau eine erwartet")
    return treffer[0]


def uebersicht(kontakt_id: str, verwerfen: bool) -> None:
    if not eine("kontakte", "kontakt_id", kontakt_id)["uebersicht_gemeldet"]:
        raise SystemExit(f"{kontakt_id}: Die Übersicht ist nicht gemeldet, nichts freizugeben")
    daten: dict[str, Any] = {"uebersicht_gemeldet": False}
    if verwerfen:
        daten |= {"uebersicht": "", "uebersicht_stand": None, "uebersicht_termin": None, "uebersicht_ereignisse": ""}
    schreiben("PATCH", "update", "kontakte", {"kontakt_id": kontakt_id}, daten)
    print(f"{kontakt_id}: freigegeben, " + ("Übersicht verworfen, der nächste Lauf von Ablauf 3 erzeugt eine neue"
                                            if verwerfen else "die Übersicht bleibt stehen"))


def nachricht(ereignis_id: str, kategorie: str | None, begruendung: str) -> None:
    e = eine("ereignisse", "ereignis_id", ereignis_id)
    if e["sicherheit_geprueft_am"] or e["sicherheit_status"] != GESCHEITERT:
        raise SystemExit(f"{ereignis_id}: wartet nicht auf einen Menschen, nichts freizugeben")
    fassung = {"id": e["id"], "hash": e["hash"]}
    if not kategorie:
        schreiben("PATCH", "update", "ereignisse", fassung, {"sicherheit_status": "", "sicherheit_begruendung": ""})
        print(f"{ereignis_id}: Der nächste Lauf von Ablauf 2 fragt das Modell noch einmal")
        return
    grund = f"Von Hand eingeordnet: {begruendung}"
    # Erst vorlegen, dann als geprüft vermerken: Ein Abbruch dazwischen verliert so keinen Hinweis
    if kategorie != "keine":
        schluessel = {"ereignis_id": ereignis_id, "hash": e["hash"]}
        schreiben("POST", "upsert", "sicherheitshinweise", schluessel, {
            **schluessel, "kontakt_id": e["kontakt_id"], "quelle": e["quelle"], "eingang": e["zeitpunkt"],
            "kategorie": kategorie, "begruendung": grund, "auszug": "", "status": "offen"})
    schreiben("PATCH", "update", "ereignisse", fassung, {
        "sicherheit_status": kategorie, "sicherheit_begruendung": grund, "sicherheit_auszug": "",
        "sicherheit_geprueft_am": datetime.now(UTC).isoformat(timespec="milliseconds")})
    print(f"{ereignis_id}: eingeordnet als {kategorie}"
          + ("" if kategorie == "keine" else ", der Arzneimittelsicherheit vorgelegt"))


def main(argv: list[str] | None = None) -> int:
    p = parser(__doc__)
    was = p.add_subparsers(dest="was", required=True, metavar="uebersicht|nachricht")
    u = was.add_parser("uebersicht", help="eine gemeldete Übersicht", allow_abbrev=False)
    u.add_argument("kontakt_id")
    u.add_argument("--verwerfen", action="store_true", help="Meldung bestätigt: Übersicht herausnehmen und neu erzeugen")
    n = was.add_parser("nachricht", help="eine nicht eingeordnete Nachricht", allow_abbrev=False)
    n.add_argument("ereignis_id")
    n.add_argument("--kategorie", choices=KATEGORIEN, help="selbst einordnen statt das Modell noch einmal zu fragen")
    n.add_argument("--begruendung", default="", help="ein Satz, Pflicht mit --kategorie")
    args = p.parse_args(argv)
    if args.was == "uebersicht":
        uebersicht(args.kontakt_id, args.verwerfen)
    else:
        if bool(args.kategorie) != bool(args.begruendung.strip()):
            p.error("--kategorie und --begruendung gehören zusammen")
        nachricht(args.ereignis_id, args.kategorie, args.begruendung.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
