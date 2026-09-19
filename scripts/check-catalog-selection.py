#!/usr/bin/env python3
"""
check-catalog-selection.py — haelt die Auswahlregel der Kataloge eindeutig.

DAS PROBLEM, DAS ER LOEST
-------------------------
Mehrere Kataloge fuehren fuer dieselbe Groesse mehrere Eintraege und grenzen sie
ueber applies_to_*-Listen ab (moisture_conditions: Wand-Verdunstung gegen
Dach-Verdunstung; surface_resistances: neun Kombinationen aus Angrenzung und
Bauteiltyp). Welcher Eintrag gilt, entscheidet die SPEZIFITAET: es gewinnt der
Eintrag mit den meisten erfuellten Einschraenkungen.

Diese Regel stand bis zum 19.09.2026 nur als Prosa in einem note_de-Feld, und
zwar in der gefaehrlichsten Form: "dieser Eintrag steht bewusst HINTER dem
allgemeinen, damit Konsumenten, die den ersten Treffer nehmen, den sicheren Wert
bekommen". Das schuetzt nicht, es zementiert. Sortiert ein Konsument die
Eintraege alphabetisch, steht "..._dach_..." vor "..._standard", und derselbe
Konsument springt still auf den guenstigeren Wert — genau in die Richtung, die
der Hinweis verhindern wollte. Eine Invariante, die nur im Freitext steht und
von nichts geprueft wird, ist keine.

Der Guard prueft deshalb zwei Dinge:

  1. Jeder Katalog, dessen Eintraege applies_to_*-Listen tragen, MUSS einen
     selection-Block mit strategy='most_specific' fuehren. Er ist die
     maschinenlesbare Ansage an jeden Konsumenten, dass die Reihenfolge in
     entries[] bedeutungslos ist.

  2. Innerhalb einer Auswahlgruppe darf es keinen Gleichstand geben: zwei
     Eintraege, die fuer dieselbe Bauteilsituation gleich spezifisch passen,
     sind nicht durch Sortierung aufloesbar, sondern ein Katalogfehler. Dazu
     wird die Laufzeit-Auswahl fuer JEDE Kombination der vorkommenden Werte
     nachgespielt — inklusive "Aufrufer kennt die Eigenschaft nicht" (None).

Aufruf:
    python3 scripts/check-catalog-selection.py
    python3 scripts/check-catalog-selection.py --report   # auch ohne Befund reden
"""
from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CORE = REPO / "catalog" / "core"

# Achsen, an denen ueberhaupt abgegrenzt werden kann. Wird ein neues
# applies_to_*-Feld eingefuehrt und hier vergessen, faellt das auf: der Guard
# meldet den Eintrag dann als Gleichstand, weil er die neue Achse nicht kennt.
BEKANNTE_ACHSEN_PRAEFIX = "applies_to_"

ERLAUBTE_STRATEGIE = "most_specific"


def achsen_eines_katalogs(eintraege: list[dict]) -> list[str]:
    """Alle applies_to_*-Felder, die im Katalog tatsaechlich vorkommen."""
    gefunden: set[str] = set()
    for e in eintraege:
        gefunden.update(k for k in e if k.startswith(BEKANNTE_ACHSEN_PRAEFIX))
    return sorted(gefunden)


def passt(eintrag: dict, achsen: list[str], kombination: tuple) -> bool:
    """
    Nachbau der Laufzeit-Auswahl (tauwasser.Randbedingungen.passt und
    u_value.waehle_uebergangswiderstaende). Leere Liste = keine Einschraenkung.
    Fordert ein Eintrag eine Eigenschaft, die der Aufrufer nicht kennt (None),
    passt er NICHT — der allgemeinere greift.
    """
    for achse, wert in zip(achsen, kombination):
        erlaubt = eintrag.get(achse) or []
        if erlaubt and (wert is None or wert not in erlaubt):
            return False
    return True


def spezifitaet(eintrag: dict, achsen: list[str]) -> int:
    return sum(1 for a in achsen if eintrag.get(a))


def pruefe_katalog(pfad: Path) -> list[str]:
    katalog = json.loads(pfad.read_text(encoding="utf-8"))
    eintraege = katalog.get("entries") or []
    achsen = achsen_eines_katalogs(eintraege)
    if not achsen:
        return []

    befunde: list[str] = []
    auswahl = katalog.get("selection")
    if not isinstance(auswahl, dict):
        return [
            f"{pfad.name}: Eintraege grenzen ueber {', '.join(achsen)} ab, aber der "
            f"Katalog fuehrt keinen selection-Block. Ohne ihn weiss ein Konsument "
            f"nicht, dass die Reihenfolge in entries[] bedeutungslos ist."
        ]
    if auswahl.get("strategy") != ERLAUBTE_STRATEGIE:
        befunde.append(
            f"{pfad.name}: selection.strategy = {auswahl.get('strategy')!r}, "
            f"erwartet {ERLAUBTE_STRATEGIE!r}. Jede andere Strategie macht die "
            f"Eintragsreihenfolge bedeutungstragend."
        )
    if auswahl.get("tie_breaker") not in (None, "none"):
        befunde.append(
            f"{pfad.name}: selection.tie_breaker = {auswahl.get('tie_breaker')!r}. "
            f"Ein Gleichstand darf nicht aufgeloest, sondern muss verhindert werden."
        )

    fehlend = [a for a in achsen if a not in (auswahl.get("axes") or [])]
    if fehlend:
        befunde.append(
            f"{pfad.name}: selection.axes nennt {', '.join(fehlend)} nicht, obwohl "
            f"Eintraege darueber abgrenzen. Ein Konsument, der sich an axes haelt, "
            f"uebersieht die Einschraenkung."
        )

    # --- Gleichstand je Auswahlgruppe ------------------------------------
    gruppen_feld = auswahl.get("group_by")
    gruppen: dict = {}
    for e in eintraege:
        gruppen.setdefault(e.get(gruppen_feld) if gruppen_feld else "", []).append(e)

    for gruppe, mitglieder in sorted(gruppen.items(), key=lambda kv: str(kv[0])):
        if len(mitglieder) < 2:
            continue
        # Wertebereich je Achse aus dem, was im Katalog vorkommt, plus None
        # ("Aufrufer kennt die Eigenschaft nicht").
        bereiche = []
        for achse in achsen:
            werte = sorted({w for e in mitglieder for w in (e.get(achse) or [])})
            bereiche.append([None] + werte)

        gemeldet: set = set()
        for kombination in product(*bereiche):
            treffer = [e for e in mitglieder if passt(e, achsen, kombination)]
            if len(treffer) < 2:
                continue
            beste = max(spezifitaet(e, achsen) for e in treffer)
            sieger = [e for e in treffer if spezifitaet(e, achsen) == beste]
            if len(sieger) < 2:
                continue
            schluessel = tuple(sorted(e.get("code", "?") for e in sieger))
            if schluessel in gemeldet:
                continue
            gemeldet.add(schluessel)
            lage = ", ".join(
                f"{a}={w!r}" for a, w in zip(achsen, kombination)
            )
            befunde.append(
                f"{pfad.name}: Gleichstand in Gruppe {gruppe!r} — "
                f"{' und '.join(schluessel)} passen beide mit Spezifitaet {beste} "
                f"auf ({lage}). Welcher gilt, entscheidet dann die Reihenfolge, "
                f"und die ist bei Konsumenten nicht kontrollierbar. Die Eintraege "
                f"brauchen eine unterscheidende applies_to_*-Einschraenkung."
            )
    return befunde


def main(argv: list[str]) -> int:
    befunde: list[str] = []
    dateien = sorted(CORE.glob("*.json"))
    if not dateien:
        print("FEHLER: keine Kataloge unter catalog/core/ gefunden", file=sys.stderr)
        return 1
    geprueft = 0
    for pfad in dateien:
        katalog = json.loads(pfad.read_text(encoding="utf-8"))
        if achsen_eines_katalogs(katalog.get("entries") or []):
            geprueft += 1
        befunde.extend(pruefe_katalog(pfad))

    if befunde:
        print("FEHLER: Katalog-Auswahl ist nicht eindeutig.\n", file=sys.stderr)
        for b in befunde:
            print(f"  {b}", file=sys.stderr)
        return 1

    print(f"[check-catalog-selection] OK — {geprueft} Kataloge mit "
          f"applies_to_*-Abgrenzung, kein Gleichstand.")
    if "--report" in argv:
        for pfad in dateien:
            katalog = json.loads(pfad.read_text(encoding="utf-8"))
            achsen = achsen_eines_katalogs(katalog.get("entries") or [])
            if achsen:
                print(f"    {pfad.name}: {len(katalog['entries'])} Eintraege, "
                      f"Achsen {', '.join(achsen)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
