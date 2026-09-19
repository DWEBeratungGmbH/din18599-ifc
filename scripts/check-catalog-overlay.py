#!/usr/bin/env python3
"""
check-catalog-overlay.py — haelt oeffentlichen Kern und privates Werte-Overlay
zusammen.

check-catalog-structure.py prueft EINE Richtung: dass keine Normzahlen in den
oeffentlichen Kern zurueckwandern. Die Gegenrichtung war bis zum 19.09.2026
ungeprueft — und genau dort lag Drift:

  * moisture_conditions: Kern 1.1.0, Overlay 1.0.0
  * surface_resistances: Kern 1.2.0, Overlay 1.0.0
  * materials:           Kern 1.1.0, Overlay catalog_version = null

Die Versionsangabe im Overlay ist kein Zierrat. Sie ist das einzige Signal, an
dem ein Nutzer mit eigener Normlizenz erkennt, ob sein Overlay noch zum Kern
passt. Steht dort dauerhaft 1.0.0, waehrend der Kern Eintraege gewinnt, laeuft
er mit einem unvollstaendigen Overlay und merkt es nicht — der Loader meldet
dann "unvollstaendig", ohne sagen zu koennen, woran es liegt.

Drei Pruefungen je Katalog mit values_overlay.required:

  1. VERSION   — catalog_version in Kern und Overlay muss uebereinstimmen.
  2. DECKUNG   — jeder null-Platzhalter im Kern braucht einen Overlay-Wert.
  3. WAISEN    — jeder Overlay-Eintrag und jedes Overlay-Feld braucht ein
                 Gegenstueck im Kern (sonst ist er wirkungslos und meist der
                 Rest eines umbenannten Codes).

FEHLT das Overlay ganz, ist das KEIN Fehler: das oeffentliche Repo hat keine
Normzahlen, und die CI laeuft ohne sie gruen. Der Katalog wird dann
uebersprungen und das ausdruecklich gemeldet — ein stilles Ueberspringen waere
Scheinsicherheit.

Aufruf:
    python3 scripts/check-catalog-overlay.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CORE = REPO / "catalog" / "core"

# Kataloge ausserhalb von catalog/core/ (materials liegt eine Ebene hoeher und
# heisst seine Liste "materials" statt "entries"). Gleiche Sonderfall-Liste wie
# in check-catalog-structure.py — laeuft sie auseinander, faellt hier ein
# Katalog lautlos aus der Pruefung.
ZUSATZ = [REPO / "catalog" / "materials.json"]

# Meta-Schluessel des Overlays, die keine Werte tragen.
META = {"$schema_ref", "catalog_id", "catalog_version", "dimension",
        "norm_ref", "_hinweis"}


def kern_version(katalog: dict) -> str | None:
    """catalog_version, mit Rueckfall auf das Altfeld 'version'."""
    return katalog.get("catalog_version") or katalog.get("version")


def null_pfade(obj, praefix: str = "") -> list[str]:
    """Alle Pfade unterhalb von obj, deren Wert null ist (Punktnotation)."""
    treffer: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            pfad = f"{praefix}.{k}" if praefix else k
            if v is None:
                treffer.append(pfad)
            elif isinstance(v, dict):
                treffer.extend(null_pfade(v, pfad))
    return treffer


def lies_pfad(obj, pfad: str):
    ziel = obj
    for teil in pfad.split("."):
        if not isinstance(ziel, dict) or teil not in ziel:
            return None
        ziel = ziel[teil]
    return ziel


def ist_erlaubt_leer(eintrag: dict, feld: str, regeln: list[dict]) -> bool:
    """
    Darf dieser null-Platzhalter leer bleiben?

    Der Kern erklaert das selbst, ueber values_overlay.optional_placeholders.
    Ein Eintrag dort nennt das Feld, optional eine Bedingung ('when': welcher
    andere Feldwert den Platzhalter gegenstandslos macht) und IMMER eine
    Begruendung. Damit steht der Grund im Katalog und nicht in einer
    Ausnahmeliste im Guard, die niemand mehr liest.
    """
    for regel in regeln:
        if regel.get("field") != feld:
            continue
        bedingung = regel.get("when")
        if not bedingung:
            return True
        if all(lies_pfad(eintrag, k) in v for k, v in bedingung.items()):
            return True
    return False


def hat_pfad(obj, pfad: str) -> bool:
    ziel = obj
    for teil in pfad.split("."):
        if not isinstance(ziel, dict) or teil not in ziel:
            return False
        ziel = ziel[teil]
    return True


def pruefe(pfad: Path) -> tuple[list[str], str]:
    katalog = json.loads(pfad.read_text(encoding="utf-8"))
    konfig = katalog.get("values_overlay") or {}
    if not konfig.get("required"):
        return [], "ohne Pflicht-Overlay"

    erwartet = konfig.get("expected_file")
    if not erwartet:
        return [f"{pfad.name}: values_overlay.required=true, aber kein "
                f"expected_file — der Loader kann nichts aufloesen."], "fehlerhaft"

    overlay_pfad = REPO / erwartet
    if not overlay_pfad.exists():
        return [], f"uebersprungen (Overlay {erwartet} liegt nicht vor)"

    overlay = json.loads(overlay_pfad.read_text(encoding="utf-8"))
    merge_key = konfig.get("merge_key", "code")
    merge_list = konfig.get("merge_list", "entries")
    befunde: list[str] = []

    # --- 1. Version -------------------------------------------------------
    v_kern, v_ov = kern_version(katalog), overlay.get("catalog_version")
    if v_ov is None:
        befunde.append(
            f"{pfad.name}: Overlay {erwartet} traegt keine catalog_version "
            f"(Kern: {v_kern}). Ohne sie ist nicht erkennbar, zu welchem "
            f"Kernstand die Werte gehoeren."
        )
    elif v_ov != v_kern:
        befunde.append(
            f"{pfad.name}: catalog_version laeuft auseinander — Kern {v_kern}, "
            f"Overlay {v_ov} ({erwartet}). Wer das Overlay aus eigener Lizenz "
            f"pflegt, kann an der Zahl nicht mehr erkennen, ob es zum Kern passt."
        )

    # --- 2. Deckung: Kern-Platzhalter ohne Overlay-Wert -------------------
    optional = konfig.get("optional_placeholders") or []
    ov_entries = overlay.get("entries") or {}
    for eintrag in katalog.get(merge_list, []):
        code = eintrag.get(merge_key)
        gefuellt = ov_entries.get(code) or {}
        for p in null_pfade(eintrag):
            if p not in gefuellt and not ist_erlaubt_leer(eintrag, p, optional):
                befunde.append(
                    f"{pfad.name}: {merge_list}[{code}].{p} ist null und wird vom "
                    f"Overlay nicht gefuellt — der Wert bleibt nach dem Merge leer."
                )

    # --- 2b. Bloecke ausserhalb entries[] --------------------------------
    for block_name, block in katalog.items():
        if block_name in (merge_list,) or not isinstance(block, dict):
            continue
        ov_block = overlay.get(block_name) or {}
        for listen_name, liste in block.items():
            if not isinstance(liste, list):
                continue
            ov_liste = ov_block.get(listen_name) or {}
            for eintrag in liste:
                if not isinstance(eintrag, dict):
                    continue
                code = eintrag.get("code")
                gefuellt = ov_liste.get(code) or {}
                for p in null_pfade(eintrag):
                    if p not in gefuellt and not ist_erlaubt_leer(eintrag, p, optional):
                        befunde.append(
                            f"{pfad.name}: {block_name}.{listen_name}[{code}].{p} "
                            f"ist null und wird vom Overlay nicht gefuellt."
                        )

    # --- 3. Waisen: Overlay ohne Kern-Gegenstueck ------------------------
    kern_codes = {e.get(merge_key): e for e in katalog.get(merge_list, [])}
    for code, felder in ov_entries.items():
        kern_eintrag = kern_codes.get(code)
        if kern_eintrag is None:
            befunde.append(
                f"{pfad.name}: Overlay kennt den Eintrag {code!r}, der Kern nicht. "
                f"Wirkungslos — meist der Rest eines umbenannten Codes."
            )
            continue
        for feld in felder:
            if not hat_pfad(kern_eintrag, feld):
                befunde.append(
                    f"{pfad.name}: Overlay setzt {code}.{feld}, dieses Feld gibt es "
                    f"im Kern nicht. Der Merge legt es stillschweigend NICHT an."
                )

    for block_name, block in overlay.items():
        if block_name in META or block_name == "entries":
            continue
        kern_block = katalog.get(block_name)
        if not isinstance(kern_block, dict) or not isinstance(block, dict):
            befunde.append(
                f"{pfad.name}: Overlay fuehrt den Block {block_name!r}, den der "
                f"Kern nicht kennt. Wirkungslos."
            )
            continue
        for listen_name, ov_liste in block.items():
            kern_liste = kern_block.get(listen_name)
            if not isinstance(kern_liste, list):
                befunde.append(
                    f"{pfad.name}: Overlay fuehrt {block_name}.{listen_name}, der "
                    f"Kern nicht. Wirkungslos."
                )
                continue
            vorhanden = {e.get("code") for e in kern_liste if isinstance(e, dict)}
            for code in ov_liste:
                if code not in vorhanden:
                    befunde.append(
                        f"{pfad.name}: Overlay kennt {block_name}.{listen_name}"
                        f"[{code}], der Kern nicht. Wirkungslos."
                    )

    return befunde, f"geprueft gegen {erwartet}"


def main() -> int:
    dateien = sorted(CORE.glob("*.json")) + [p for p in ZUSATZ if p.exists()]
    if not dateien:
        print("FEHLER: keine Kataloge gefunden", file=sys.stderr)
        return 1

    befunde: list[str] = []
    zeilen: list[str] = []
    for pfad in dateien:
        f, lage = pruefe(pfad)
        befunde.extend(f)
        zeilen.append(f"    {pfad.name}: {lage}")

    for z in zeilen:
        print(z)
    if befunde:
        print("\nFEHLER: Kern und Werte-Overlay laufen auseinander.\n", file=sys.stderr)
        for b in befunde:
            print(f"  {b}", file=sys.stderr)
        return 1
    print(f"[check-catalog-overlay] OK — {len(dateien)} Kataloge geprueft.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
