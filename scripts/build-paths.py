#!/usr/bin/env python3
"""Erzeugt schema/v4.0/paths.json — die Pfad-Whitelist des Sidecar-Schemas.

Zweck: aus der Praefix-Konvention ("abgeleitete Pfade nicht schreiben") wird
eine pruefbare Liste. Zwei Konsumenten haben denselben Semantikbedarf und
duerfen nicht auseinanderlaufen:

  - DWEapp verriegelt applyDotPath gegen diese Liste
  - der Python-Export/-Validator prueft dieselbe Frage

Deshalb liegt das Artefakt im Standard-Repo und nicht in einem der beiden
Konsumenten. Aus den TS-Typen abgeleitet wuerde es nur DWEapp abdecken und
gegen die Python-Seite driften — genau das Parser-Doppelungs-Muster, das wir
an anderer Stelle schon haben.

Die Semantik wird NICHT hier hartkodiert, sondern aus dem Schema gelesen:
`readOnly: true` (Draft-07-Standardkeyword) vererbt sich auf den ganzen
Teilbaum darunter.

Notation der Pfade:
  feld              gewoehnliche Property
  feld[]            Array-Ebene
  feld.*            offene Map (additionalProperties mit Schema)
  feld.{pattern:X}  patternProperties

Eigentuemer (ab Schema 4.0.2): `x-owner` (revit | evebi | akte | berechnung)
wird pfadbasiert vererbt — wie readOnly, aber ueberschreibbar. Gelesen wird
die Anmerkung am Property-Knoten, auch als Geschwister eines `$ref`. Weil
Definitionen mehrfach referenziert werden (shading, adjacency_type, *_system,
polygon_*, ring_*), duerfen sie selbst KEIN x-owner tragen: der Eigentuemer
haengt am Property-Knoten neben dem `$ref`. Ergibt die Aufloesung fuer einen
Pfad zwei verschiedene Eigentuemer, bricht der Build ab.

Aufruf:  python3 scripts/build-paths.py [--check]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Zulaessige Werte fuer x-owner (Spec GA-M, E3)
EIGENTUEMER = ("revit", "evebi", "akte", "berechnung")

REPO = Path(__file__).resolve().parent.parent
SCHEMA_PFAD = REPO / "schema" / "v4.0" / "sidecar.schema.json"
ZIEL_PFAD = REPO / "schema" / "v4.0" / "paths.json"


class EigentumFehler(ValueError):
    """Eigentuemer-Anmerkungen sind widerspruechlich oder falsch platziert."""


def _kontexte_je_definition(schema: dict) -> dict[str, int]:
    """Wie oft wird jede Definition im Pfadbaum betreten (1 oder 2 = mehrfach).

    Eine Definition, die ueber mehrere Pfade erreichbar ist, darf kein
    x-owner tragen: die Anmerkung galt dann an allen Stellen gleichzeitig.
    Gezaehlt werden $ref-Vorkommen, transitiv (eine einmal referenzierte
    Definition unter einer mehrfach genutzten zaehlt mehrfach). Zyklen und
    mehr als ein Kontext werden auf 2 gedeckelt.
    """
    defs = schema.get("definitions", {})

    def refs(knoten) -> list[str]:
        aus: list[str] = []
        if isinstance(knoten, dict):
            r = knoten.get("$ref")
            if isinstance(r, str):
                aus.append(r.rsplit("/", 1)[-1])
            for v in knoten.values():
                aus.extend(refs(v))
        elif isinstance(knoten, list):
            for v in knoten:
                aus.extend(refs(v))
        return aus

    # Wurzel ohne die definitions selbst
    wurzel = {k: v for k, v in schema.items() if k != "definitions"}
    herkunft: dict[str, list] = {n: [] for n in defs}
    for r in refs(wurzel):
        herkunft.setdefault(r, []).append(None)
    for name, knoten in defs.items():
        for r in refs(knoten):
            herkunft.setdefault(r, []).append(name)

    memo: dict[str, int] = {}

    def zaehle(name: str, besucht: tuple) -> int:
        if name in memo:
            return memo[name]
        if name in besucht:
            return 2
        summe = 0
        for quelle in herkunft.get(name, []):
            summe += 1 if quelle is None else zaehle(quelle, besucht + (name,))
            if summe >= 2:
                break
        memo[name] = min(summe, 2)
        return memo[name]

    return {n: zaehle(n, ()) for n in defs}


def pruefe_eigentuemer(schema: dict) -> None:
    """Prueft Wertemenge und Platzierung aller x-owner-Anmerkungen (E11)."""
    kontexte = _kontexte_je_definition(schema)

    def gehe(knoten, ort: str, in_mehrfach) -> None:
        if isinstance(knoten, dict):
            if "x-owner" in knoten:
                wert = knoten["x-owner"]
                if wert not in EIGENTUEMER:
                    raise EigentumFehler(
                        f"x-owner '{wert}' an {ort} ist kein erlaubter Wert "
                        f"{EIGENTUEMER}")
                if in_mehrfach:
                    raise EigentumFehler(
                        f"x-owner an {ort}: die Definition '{in_mehrfach}' ist "
                        f"mehrfach referenziert — Anmerkung an den "
                        f"Property-Knoten neben dem $ref setzen")
            for k, v in knoten.items():
                gehe(v, f"{ort}/{k}", in_mehrfach)
        elif isinstance(knoten, list):
            for i, v in enumerate(knoten):
                gehe(v, f"{ort}/{i}", in_mehrfach)

    for k, v in schema.items():
        if k != "definitions":
            gehe(v, k, None)
    for name, knoten in (schema.get("definitions") or {}).items():
        mehrfach = name if kontexte.get(name, 0) > 1 else None
        gehe(knoten, f"definitions/{name}", mehrfach)


def sammle_pfade(schema: dict) -> list[dict]:
    """Alle gueltigen Dot-Pfade mit ihrer Schreib-Semantik.

    `kette` traegt die Namen der bereits betretenen Definitionen und bricht
    Zyklen ab (z.B. wenn eine Definition sich selbst referenziert).
    """
    pruefe_eigentuemer(schema)
    defs = schema.get("definitions", {})
    gefunden: dict[str, dict] = {}

    def merke(pfad: str, readonly: bool, art: str, owner) -> None:
        if owner is None:
            raise EigentumFehler(
                f"Pfad '{pfad}' hat keinen Eigentuemer — x-owner an der "
                f"Wurzel fehlt")
        vorhanden = gefunden.get(pfad)
        if vorhanden is None:
            gefunden[pfad] = {"path": pfad, "readonly": readonly,
                              "kind": art, "owner": owner}
            return
        if vorhanden["owner"] != owner:
            raise EigentumFehler(
                f"Pfad '{pfad}' hat zwei Eigentuemer: "
                f"'{vorhanden['owner']}' und '{owner}'")
        if not readonly:
            # Derselbe Pfad kann ueber mehrere Aeste erreichbar sein. Ist er
            # irgendwo schreibbar, gilt er als schreibbar — sonst wuerde ein
            # zufaelliger Traversierungsweg ueber die Semantik entscheiden.
            vorhanden["readonly"] = False

    def eigentuemer(knoten, geerbt):
        """x-owner des Knotens (auch neben einem $ref), sonst der geerbte."""
        if isinstance(knoten, dict):
            return knoten.get("x-owner", geerbt)
        return geerbt

    def gehe(knoten: dict, pfad: str, readonly: bool, kette: tuple,
             owner) -> None:
        if not isinstance(knoten, dict):
            return

        # Geschwister eines $ref zaehlen: x-owner steht neben dem $ref am
        # Property-Knoten und gilt fuer den ganzen Teilbaum darunter.
        owner = eigentuemer(knoten, owner)

        ref = knoten.get("$ref")
        if ref:
            name = ref.rsplit("/", 1)[-1]
            if name in kette:
                return
            gehe(defs.get(name, {}), pfad, readonly, kette + (name,), owner)
            return

        # readOnly vererbt sich nach unten und wird nie zurueckgenommen.
        readonly = readonly or bool(knoten.get("readOnly"))

        for schluessel, unter in (knoten.get("properties") or {}).items():
            neu = f"{pfad}.{schluessel}" if pfad else schluessel
            unter_ro = readonly or bool(
                isinstance(unter, dict) and unter.get("readOnly"))
            merke(neu, unter_ro, "property", eigentuemer(unter, owner))
            gehe(unter, neu, readonly, kette, owner)

        for muster, unter in (knoten.get("patternProperties") or {}).items():
            neu = f"{pfad}.{{pattern:{muster}}}" if pfad else f"{{pattern:{muster}}}"
            merke(neu, readonly, "pattern_map", eigentuemer(unter, owner))
            gehe(unter, neu, readonly, kette, owner)

        # Offene Map: additionalProperties traegt ein Schema (nicht True/False).
        # Ohne diesen Zweig fehlten legitime Ziele wie
        # input.primary_energy_factors.factors.<energietraeger> in der Liste,
        # und eine strikte Verriegelung wuerde gueltige Schreibvorgaenge
        # blockieren.
        zusatz = knoten.get("additionalProperties")
        if isinstance(zusatz, dict) and zusatz:
            neu = f"{pfad}.*" if pfad else "*"
            merke(neu, readonly, "open_map", eigentuemer(zusatz, owner))
            gehe(zusatz, neu, readonly, kette, owner)

        items = knoten.get("items")
        if isinstance(items, dict):
            neu = f"{pfad}[]"
            merke(neu, readonly, "array_item", eigentuemer(items, owner))
            gehe(items, neu, readonly, kette, owner)

        for kombi in ("allOf", "anyOf", "oneOf"):
            for unter in knoten.get(kombi) or []:
                gehe(unter, pfad, readonly, kette, owner)

    gehe(schema, "", False, (), None)
    return [gefunden[p] for p in sorted(gefunden)]


def baue_artefakt() -> dict:
    schema = json.loads(SCHEMA_PFAD.read_text(encoding="utf-8"))
    pfade = sammle_pfade(schema)
    return {
        "generated_by": "scripts/build-paths.py",
        "schema_id": schema.get("$id"),
        "schema_version": schema.get("version"),
        "notation": {
            "[]": "Array-Ebene",
            ".*": "offene Map (additionalProperties mit Schema)",
            ".{pattern:X}": "patternProperties, X ist der Regex",
        },
        "readonly_hinweis": (
            "readonly=true kommt aus readOnly im Schema und vererbt sich auf "
            "den Teilbaum. Solche Pfade duerfen gelesen, aber nicht "
            "geschrieben werden — sie werden beim Export neu berechnet."
        ),
        "owner_hinweis": (
            "owner kommt aus x-owner im Schema (revit | evebi | akte | "
            "berechnung), vererbt sich auf Unterpfade und kann dort "
            "ueberschrieben werden. Vorgabe auf oberster Ebene: akte. Seit "
            "Schema 4.0.2."
        ),
        "count": len(pfade),
        "paths": pfade,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true",
                   help="Nur pruefen, ob das Artefakt aktuell ist (CI)")
    args = p.parse_args()

    artefakt = baue_artefakt()
    text = json.dumps(artefakt, indent=2, ensure_ascii=False) + "\n"

    if args.check:
        if not ZIEL_PFAD.exists():
            print(f"FEHLER: {ZIEL_PFAD.relative_to(REPO)} fehlt — "
                  f"python3 scripts/build-paths.py laufen lassen", file=sys.stderr)
            return 1
        if ZIEL_PFAD.read_text(encoding="utf-8") != text:
            print(f"FEHLER: {ZIEL_PFAD.relative_to(REPO)} weicht vom Schema ab — "
                  f"python3 scripts/build-paths.py laufen lassen", file=sys.stderr)
            return 1
        print(f"{ZIEL_PFAD.relative_to(REPO)} ist aktuell "
              f"({artefakt['count']} Pfade)")
        return 0

    ZIEL_PFAD.write_text(text, encoding="utf-8")
    schreibbar = sum(1 for e in artefakt["paths"] if not e["readonly"])
    print(f"{ZIEL_PFAD.relative_to(REPO)}: {artefakt['count']} Pfade "
          f"({schreibbar} schreibbar, {artefakt['count'] - schreibbar} abgeleitet)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
