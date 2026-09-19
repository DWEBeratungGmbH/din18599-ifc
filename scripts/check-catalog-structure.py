#!/usr/bin/env python3
"""
check-catalog-structure.py — verhindert, dass Normzahlenwerte zurueck in den
oeffentlichen Katalog wandern.

check-catalog-values.sh sperrt die VERZEICHNISSE catalog/values/ und
catalog-private/. Dieses Skript prueft die Gegenrichtung: dass in
catalog/core/ keine Zahlen stehen, die laut values_overlay ins private
Overlay gehoeren.

Der Fall, den es faengt: jemand befuellt einen null-Platzhalter in
catalog/core/ direkt, weil es bequemer ist als das Overlay zu pflegen.
Der Verzeichnis-Guard merkt davon nichts.

ZWEITE RICHTUNG SEIT 19.09.2026: DIE PROSA
------------------------------------------
Die Feld-Pruefung sah nur Zahlen in Zahlenfeldern. Ein Normwert in einem
note_de, name_de oder description ging still durch — und genau so stand in
moisture_conditions ueber Wochen der tabellierte Saettigungsdampfdruck der
Verdunstungsperiode ausgeschrieben im Fliesstext, ein DIN-Tabellenwert in
einer Datei unter Apache 2.0. Dass es die einzige Fundstelle war, machte sie
nicht harmlos: sie war der Beleg, dass der Waechter diese Richtung gar nicht
kannte. (Die Zahl steht hier bewusst NICHT als Beispiel — dieselbe Datei
faellt unter dieselbe Lizenz wie der Katalog.)

WIE NORMWERT UND ABSCHNITTSNUMMER GETRENNT WERDEN: an der EINHEIT, nicht an
der Zahl. Ein Normwert ist eine physikalische Groesse und traegt deshalb eine
Einheit — die Muster unten erkennen Pa, m2K/W, W/(mK), kg/m2, Grad C, m, d, h
und Prozent, gleich welche Zahl davorsteht. Was dieser Katalog sonst an Zahlen
fuehrt, traegt nie eine: Abschnitte (5.2.1), Tabellen (A.3), Zeilen (Zeile 4),
Normausgaben (2018-10), Katalogversionen (1.3.0), Datumsangaben (19.09.2026)
und Zaehlungen (neun Spiegelstriche). Gemessen am Ist-Bestand trifft die Regel
acht Stellen im gesamten oeffentlichen Katalog und KEINE einzige Abschnitts-,
Jahres- oder Tabellennummer.

Die legitimen Stellen stehen namentlich in PROSA_AUSNAHMEN, jede mit
Begruendung. Das ist Absicht: ein Waechter mit Fehlalarmen wird abgeschaltet
und schuetzt dann gar nichts, eine Ausnahmeliste dagegen zwingt einmalig zu
der Frage "warum steht diese Zahl hier?" und ist danach still. Damit die
Liste nicht verrottet, ist eine Ausnahme, die NICHTS mehr trifft, selbst ein
Fehler — sonst deckt sie nach einer Umformulierung lautlos etwas anderes.

Aufruf:
    python3 scripts/check-catalog-structure.py
    python3 scripts/check-catalog-structure.py --prosa   # Kandidaten zeigen
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CORE = REPO / "catalog" / "core"

# Muss mit FELDER in split-catalog-values.py uebereinstimmen.
GESCHUETZT = {
    "adjacency_types": ["fx.value", "fx.simplified_value"],
    "surface_resistances": ["rsi", "rse"],
    "air_layers": ["r_upward", "r_horizontal", "r_downward"],
    "materials": ["lambda", "mu", "mu_wet", "rho", "c", "wlg",
                  "r_value", "u_value", "g_value"],
    "moisture_conditions": ["theta_i", "phi_i", "theta_e", "phi_e",
                            "p_i_pa", "p_e_pa", "p_sat_condensation_zone_pa",
                            "duration_days", "rsi", "rse"],
    "thermal_corrections": ["delta_u_double_prime"],
}
GESCHUETZT_EXTRA = {
    "air_layers": [("unheated_attic_spaces", "entries", "r_u"),
                   ("ventilation", "entries", "value"),
                   ("standard_selection", "entries", "value")],
    # Der dritte Eintrag ist ein PUNKTPFAD. Die Schwellwerte aus 5.2.1
    # (Hoehenlage, R der Innendaemmung) liegen wie jede andere Normzahl im
    # Overlay; im Kern steht nur die Struktur mit condition.value = null.
    "moisture_conditions": [("diffusion", "entries", "value"),
                            ("assessment_limits", "entries", "value"),
                            ("method_scope", "further_exclusions",
                             "condition.value"),
                            ("method_scope", "not_applicable",
                             "condition.value")],
    "thermal_corrections": [("fastener_factors", "entries", "value"),
                            ("inverted_roof_factors", "entries", "value"),
                            ("application_rules", "entries", "value")],
}

# Kataloge ausserhalb von catalog/core/ mit abweichender Listen-/Schluesselform.
# Genau hier lag die Luecke: materials.json liegt eine Ebene hoeher und heisst
# seine Liste "materials" statt "entries" — der Glob auf CORE hat sie nie gesehen,
# obwohl 48 Eintraege Bemessungswerte aus DIN 4108-4 trugen.
SONDERFAELLE = {
    "materials": {"datei": "catalog/materials.json",
                  "liste": "materials", "schluessel": "id"},
}


# --- Prosa-Pruefung --------------------------------------------------------

# Einheiten in der ASCII-Schreibweise, die dieses Repo benutzt. Reihenfolge ist
# bedeutungstragend: die laengste Variante zuerst, sonst schluckt "mm" das
# "mm2" und "m" das "mK/W".
EINHEITEN = (
    r"W/\(m2K\)|W/\(mK\)|\(m2K\)/W|m2K/W|m·K/W|mK/W|kg/\(mh\)|kg/m2|"
    r"Grad C|°C|m ueber NN|m NN|mm2|cm2|mm|cm|Pa|%|\bm\b|\bd\b|\bh\b|\bK\b|\bs\b"
)
# Die Zahl selbst: deutsche oder englische Dezimaltrennung, hoechstens vier
# Vorkommastellen. Der Lookbehind haelt Datums- und Versionsbestandteile
# heraus ("19.09.2026", "1.3.0") — dort steht vor der Zahl ein Punkt oder
# Komma, und genau dann ist es keine eigenstaendige Groesse.
PROSA_MUSTER = re.compile(r"(?<![\w.,])\d{1,4}(?:[.,]\d{1,3})?[\s\-]*(?:"
                          + EINHEITEN + r")")

# Zahlen MIT Einheit, die trotzdem bleiben duerfen — namentlich und begruendet.
# Wer hier etwas eintraegt, behauptet: das ist kein Bemessungswert aus einer
# Normtabelle, sondern eine Definitionsgrenze oder eine Bezeichnung, ohne die
# der Text nicht mehr lesbar waere.
PROSA_AUSNAHMEN = [
    {"katalog": "moisture_conditions", "stelle": "low_heated", "feld": "name_de",
     "treffer": "19 Grad C",
     "grund": "Definitionsgrenze des niedrig beheizten Raums nach DIN V 18599-2 "
              "Tabelle 5 Zeile 4, kein Bemessungswert. Sie benennt, WELCHER Fall "
              "gemeint ist; ohne sie waere der Eintrag nicht identifizierbar."},
    {"katalog": "moisture_conditions", "stelle": "low_heated", "feld": "note_de",
     "treffer": "20 Grad C",
     "grund": "Woertliches Zitat des Ausschlusskriteriums aus DIN 4108-3 5.2.1 "
              "('unbeheizt, unter 20 Grad C GEKUEHLT'). Die Begruendung, warum "
              "low_heated NICHT ausgeschlossen ist, haengt an diesem Wortlaut."},
    {"katalog": "moisture_conditions", "stelle": "low_heated", "feld": "note_de",
     "treffer": "12 Grad C",
     "grund": "wie 20 Grad C — untere Definitionsgrenze aus DIN V 18599-2 "
              "Tabelle 5 Zeile 4."},
    {"katalog": "moisture_conditions", "stelle": "low_heated", "feld": "note_de",
     "treffer": "19 Grad C",
     "grund": "wie 12 Grad C — obere Definitionsgrenze derselben Zeile."},
    {"katalog": "adjacency_types", "stelle": "other_zone", "feld": "note",
     "treffer": "4 K",
     "grund": "Relevanzschwelle fuer die Delta-Theta-Betrachtung, im Fliesstext "
              "als Faustregel. GRENZFALL: wenn daraus ein gerechneter "
              "Schwellwert wird, gehoert er wie jede Normzahl ins Overlay "
              "(offener Punkt, dem Master am 19.09.2026 gemeldet)."},
    {"katalog": "air_layers", "stelle": "rules.unventilated.description",
     "feld": "description", "treffer": "500 mm2",
     "grund": "Klassifikationsgrenze aus DIN EN ISO 6946, die entscheidet, "
              "WELCHE Kategorie vorliegt — sie waehlt den Eintrag aus, statt "
              "einer zu sein. GRENZFALL wie 4 K, derselbe offene Punkt."},
    {"katalog": "materials", "stelle": "MAT_AIR_LAYER_UNVENTILATED", "feld": "note",
     "treffer": "10 cm",
     "grund": "Teil einer Bauteilbezeichnung ('R-Wert fuer 2-10 cm "
              "Luftschicht'), kein Kennwert. Die Zahlen stehen im Namen des "
              "Falls, nicht in seinem Ergebnis."},
]


def prosa_stellen(obj, katalog_id: str):
    """
    Liefert (stelle, feld, treffer, ausschnitt) fuer jede Zahl mit Einheit in
    einem beliebigen String-Feld.

    'stelle' ist der naechstgelegene code/id der umschliessenden Struktur, nicht
    der Array-Index: eine Ausnahme soll nicht dadurch verrutschen, dass jemand
    einen Eintrag davor einfuegt. Gibt es keinen, tritt der Pfad an seine Stelle.
    """
    treffer = []

    def lauf(o, pfad: str, anker: str | None):
        if isinstance(o, dict):
            eigener = o.get("code") or o.get("id") or anker
            for k, v in o.items():
                lauf(v, f"{pfad}.{k}" if pfad else k, eigener)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                lauf(v, f"{pfad}[{i}]", anker)
        elif isinstance(o, str):
            feld = pfad.split("].")[-1].split(".")[-1]
            for m in PROSA_MUSTER.finditer(o):
                treffer.append((anker or pfad, feld, m.group(0),
                                o[max(0, m.start() - 50):m.end() + 20].strip()))

    lauf(obj, "", None)
    return treffer


def pruefe_prosa(dateien: list) -> tuple[list, list]:
    """Rueckgabe: (Befunde, unbenutzte Ausnahmen)."""
    befunde: list[str] = []
    benutzt: set = set()

    for i, a in enumerate(PROSA_AUSNAHMEN):
        if not a.get("grund"):
            befunde.append(
                f"PROSA_AUSNAHMEN[{i}] ({a.get('katalog')}/{a.get('treffer')}) "
                f"hat keine Begruendung. Eine Ausnahme ohne Grund ist keine "
                f"Ausnahme, sondern ein blinder Fleck."
            )

    for pfad in dateien:
        katalog = json.loads(pfad.read_text(encoding="utf-8"))
        kid = katalog.get("catalog_id") or pfad.stem
        for stelle, feld, treffer, ausschnitt in prosa_stellen(katalog, kid):
            schluessel = (kid, stelle, feld, treffer)
            if any((a["katalog"], a["stelle"], a["feld"], a["treffer"])
                   == schluessel for a in PROSA_AUSNAHMEN):
                benutzt.add(schluessel)
                continue
            befunde.append(
                f"{pfad.name}: Normzahl in Prosa — {stelle}.{feld} enthaelt "
                f"'{treffer}'. Kontext: …{ausschnitt}… "
                f"Eine Zahl MIT Einheit ist ein Normwert und gehoert ins "
                f"Overlay oder umschrieben; Abschnitts-, Tabellen- und "
                f"Jahreszahlen tragen keine Einheit und sind hier nie gemeint."
            )

    unbenutzt = [a for a in PROSA_AUSNAHMEN
                 if (a["katalog"], a["stelle"], a["feld"], a["treffer"])
                 not in benutzt]
    return befunde, unbenutzt


def hole(obj: dict, pfad: str):
    ziel = obj
    for teil in pfad.split("."):
        if not isinstance(ziel, dict) or teil not in ziel:
            return None
        ziel = ziel[teil]
    return ziel


def main() -> int:
    befunde: list[str] = []

    zu_pruefen = [(p, "entries", "code") for p in sorted(CORE.glob("*.json"))]
    for kid, konfig in SONDERFAELLE.items():
        pfad = REPO / konfig["datei"]
        if pfad.exists():
            zu_pruefen.append((pfad, konfig["liste"], konfig["schluessel"]))
        else:
            befunde.append(f"{konfig['datei']}: erwartet, aber nicht gefunden")

    for pfad, liste, schluessel in zu_pruefen:
        katalog = json.loads(pfad.read_text(encoding="utf-8"))
        kid = katalog.get("catalog_id") or pfad.stem
        felder = GESCHUETZT.get(kid)
        if not felder:
            continue

        if not (katalog.get("values_overlay") or {}).get("required"):
            befunde.append(
                f"{pfad.name}: values_overlay.required ist nicht true, obwohl der "
                f"Katalog geschuetzte Felder hat"
            )

        for eintrag in katalog.get(liste, []):
            for feld in felder:
                wert = hole(eintrag, feld)
                if isinstance(wert, (int, float)):
                    befunde.append(
                        f"{pfad.name}: {liste}[{eintrag.get(schluessel)}].{feld} "
                        f"= {wert} — gehoert ins private Overlay"
                    )

        for top, liste, feld in GESCHUETZT_EXTRA.get(kid, []):
            block = katalog.get(top) or {}
            for eintrag in block.get(liste, []):
                # hole() statt eintrag.get(): die Schwellwerte liegen eine Ebene
                # tiefer unter condition.value. Ein .get("condition.value") haette
                # dort nie etwas gefunden und waere still gruen geblieben.
                wert = hole(eintrag, feld)
                if isinstance(wert, (int, float)):
                    befunde.append(
                        f"{pfad.name}: {top}.{liste}[{eintrag.get('code')}].{feld} "
                        f"= {wert} — gehoert ins private Overlay"
                    )

    # --- zweite Richtung: Normzahlen in der Prosa ------------------------
    dateien = [p for p, _, _ in zu_pruefen]
    prosa_befunde, unbenutzt = pruefe_prosa(dateien)
    befunde.extend(prosa_befunde)
    for a in unbenutzt:
        befunde.append(
            f"PROSA_AUSNAHMEN: {a['katalog']}/{a['stelle']}.{a['feld']} "
            f"'{a['treffer']}' trifft nichts mehr. Entweder ist die Stelle "
            f"umformuliert — dann die Ausnahme entfernen — oder sie ist "
            f"verrutscht und deckt jetzt still etwas anderes."
        )

    if "--prosa" in sys.argv:
        print("--- Zahlen mit Einheit in Prosa-Feldern ---")
        for pfad in dateien:
            katalog = json.loads(pfad.read_text(encoding="utf-8"))
            kid = katalog.get("catalog_id") or pfad.stem
            for stelle, feld, treffer, _ in prosa_stellen(katalog, kid):
                erlaubt = any(
                    (a["katalog"], a["stelle"], a["feld"], a["treffer"])
                    == (kid, stelle, feld, treffer) for a in PROSA_AUSNAHMEN)
                print(f"  [{'Ausnahme' if erlaubt else 'BEFUND  '}] "
                      f"{pfad.name}: {stelle}.{feld} -> {treffer}")

    if befunde:
        print("FEHLER: Normzahlenwerte im oeffentlichen Katalog gefunden.\n",
              file=sys.stderr)
        for b in befunde:
            print(f"  {b}", file=sys.stderr)
        print("\nWerte ins Overlay unter catalog/values/ verschieben:", file=sys.stderr)
        print("  python3 scripts/split-catalog-values.py", file=sys.stderr)
        return 1

    print(f"[check-catalog-structure] OK — keine Normzahlenwerte in "
          f"{len(zu_pruefen)} oeffentlichen Katalogdateien "
          f"(Felder UND Prosa, {len(PROSA_AUSNAHMEN)} begruendete Ausnahmen).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
