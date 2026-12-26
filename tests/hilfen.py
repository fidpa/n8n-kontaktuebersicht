"""Führt den Code der n8n-Knoten in Node aus, so wie ablaeufe.py ihn in die Abläufe schreibt.

Ersetzt wird nur n8n selbst: $('Knoten'), $input und $json bekommen die Daten des Tests. Ob n8n die Knoten in
der richtigen Reihenfolge und mit diesen Daten aufruft, zeigt erst tests/durchlauf.py gegen eine echte Instanz.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import ablaeufe

ORDNER = Path(__file__).resolve().parent.parent

ABLAEUFE = {name[0]: ablauf for name, ablauf in ablaeufe.bauen().items()}
Zeile = dict[str, Any]

GERUEST = r"""
const a = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const huellen = (zeilen) => (zeilen || []).map(json => ({ json }));
const lauf = (eintrag, i) => {
  const $ = (name) => {
    if (!(name in a.daten)) throw new Error(`Der Test liefert keine Daten für den Knoten ${name}`);
    const z = huellen(a.daten[name]);
    return { all: () => z, first: () => z[0], item: z[i] };
  };
  const eingang = huellen(a.eingang);
  return new Function('$', '$json', '$input', 'require', a.code)(
    $, eintrag, { all: () => eingang, first: () => eingang[0] }, require);
};
const ergebnis = a.jeEintrag ? a.eingang.map((e, i) => lauf(e, i)) : lauf(a.eingang[0], 0);
console.log(JSON.stringify(ergebnis.map(e => e.json)));
"""


def knoten(ablauf: str, name: str) -> dict[str, Any]:
    treffer = [k for k in ABLAEUFE[ablauf]["nodes"] if k["name"] == name]
    if len(treffer) != 1:
        raise AssertionError(f"Knoten {name} in Ablauf {ablauf}: {len(treffer)} gefunden")
    return dict(treffer[0])


def ausfuehren(ablauf: str, name: str, daten: dict[str, list[Zeile]] | None = None,
               eingang: list[Zeile] | None = None) -> list[Zeile]:
    """Ein Code-Knoten mit den Ausgaben seiner Vorgänger (daten) und seinem Eingang. Wirft bei Abbruch."""
    p = knoten(ablauf, name)["parameters"]
    lauf = subprocess.run(
        ["node", "-e", GERUEST], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
        input=json.dumps({"code": p["jsCode"], "daten": daten or {}, "eingang": eingang or [],
                          "jeEintrag": p.get("mode") == "runOnceForEachItem"}))
    if lauf.returncode != 0:
        raise RuntimeError(lauf.stderr)
    return list(json.loads(lauf.stdout))


def antwort(inhalt: Any, stop_reason: str = "end_turn") -> Zeile:
    """Antwort der Messages API, auf die Felder gekürzt, die der Code liest."""
    text = inhalt if isinstance(inhalt, str) else json.dumps(inhalt, ensure_ascii=False)
    return {"type": "message", "stop_reason": stop_reason, "content": [{"type": "text", "text": text}]}


def dienstfehler(status: int, meldung: str) -> Zeile:
    """So gibt der HTTP-Knoten von n8n 3.6.8 einen Fehler weiter (aufgezeichnet am 26.12.2026 im Durchlauf)."""
    return {"error": {"message": "The service failed to process your request", "name": "NodeApiError",
                      "description": meldung, "context": {},
                      "cause": {"name": "AxiosError", "message": f"{status} - " + json.dumps(
                          json.dumps({"type": "error", "error": {"type": "x", "message": meldung}}))}}}


def testsatz(name: str) -> list[Zeile]:
    return list(json.loads((ORDNER / "daten" / f"{name}.json").read_text(encoding="utf-8")))
