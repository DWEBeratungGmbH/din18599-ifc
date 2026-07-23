#!/usr/bin/env python3
"""
add-mu-wet.py — Nachtrag ADR-032: zweite mu-Grenze (feuchter Bereich) in den
Material-Katalog. Idempotente Migration.

WAS DAS SKRIPT TUT
  1. Struktur (public, getrackt): fuegt jedem Eintrag in catalog/materials.json
     das Feld "mu_wet": null direkt hinter "mu" hinzu (additiv, alle null —
     der Zahlenwert lebt nur im gitignorierten Overlay).
  2. Werte (gitignored, catalog/values/materials.values.json):
     a) GENERIERTE Eintraege (ADR-032, aus build-material-variants.py): mu und
        mu_wet werden aus der Norm neu gesetzt. Fuer die aus DIN 4108-4 gelesenen
        Paare (feucht/trocken, aufsteigend) war das bisherige mu der UNTERE
        (feuchte) Wert -> Korrektur auf mu=trocken + mu_wet=feucht. Fuer die aus
        DIN EN ISO 10456 gelesenen (Holz/Stein: Spalte trocken zuerst) war mu
        bereits trocken -> nur mu_wet (Spalte feucht) ergaenzt.
     b) URSPRUENGLICHE Eintraege (Bestandskatalog, nicht generator-verwaltet):
        nur wo die Norm eine eindeutige Doppelgrenze hergibt UND der Bestandswert
        exakt einer Norm-Grenze entspricht (ORIGINALS_APPLY, je mit Quelle).
        Alles andere wird NICHT angefasst, sondern gemeldet (ORIGINALS_FLAG =
        Bestandswert passt zu keiner Norm-Grenze -> Master-Entscheidung;
        Einzelwerte ohne Doppelgrenze bleiben mu-only).

mu-Konvention (belegt): DIN 4108-4:2020 Tab. 1 Fussnote c / Tab. 2 Fussnote f
("jeweils der unguenstigere Wert; Anwendung siehe DIN 4108-3"). Zahlenpaare aus
DIN EN ISO 10456 Abschnitt 8.3: mu sinkt mit steigender Feuchte, d. h. dry-cup
(trocken, RH<50%) >= wet-cup (feucht, RH>=50%). Daher mu = trockener (hoeherer)
Wert, mu_wet = feuchter (niedrigerer). mu_wet weggelassen, wenn die Norm nur
einen Wert fuehrt oder dry==feucht (Engine faellt dann auf mu zurueck).

Aufruf:
  python3 scripts/add-mu-wet.py --dry-run   # voller Diff, schreibt nichts
  python3 scripts/add-mu-wet.py             # schreibt materials.json + Overlay
"""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MATERIALS_JSON = REPO / "catalog" / "materials.json"
VALUES_JSON = REPO / "catalog" / "values" / "materials.values.json"


def _load_bmv():
    spec = importlib.util.spec_from_file_location(
        "bmv", REPO / "scripts" / "build-material-variants.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# URSPRUENGLICHE Eintraege (Bestandskatalog) — nur wo Norm-Doppelgrenze eindeutig
# und Bestand-mu exakt einer Grenze entspricht. Format: id -> (mu_dry, mu_wet, quelle)
# ---------------------------------------------------------------------------
ORIGINALS_APPLY = {
    # Mauerwerk/Beton — DIN 4108-4:2020 Tab. 1 (bisher mu = feucht -> KORREKTUR)
    "MAT_AAC_500":          (10, 5,  "DIN 4108-4 Tab.1 Z.2.3 Porenbeton 5/10"),
    "MAT_AAC_600":          (10, 5,  "DIN 4108-4 Tab.1 Z.2.3 Porenbeton 5/10"),
    "MAT_BRICK_PERFORATED": (10, 5,  "DIN 4108-4 Tab.1 Z.4.1.2 Hochlochziegel 5/10"),
    "MAT_BRICK_POROUS":     (10, 5,  "DIN 4108-4 Tab.1 Z.4.1.2 Hochlochziegel (Poroton) 5/10"),
    # bereits mu = trocken -> nur mu_wet ergaenzt
    "MAT_BRICK_SOLID":      (10, 5,  "DIN 4108-4 Tab.1 Z.4.1.2 Vollziegel 5/10"),
    "MAT_CALCIUM_SILICATE": (25, 15, "DIN 4108-4 Tab.1 Z.4.2 Kalksandstein (hohe RDK) 15/25"),
    "MAT_GYPSUM_PLASTER":   (10, 4,  "DIN 4108-4 Tab.1 Z.1.1.2 Gipsputz 4/10"),
    "MAT_CORK":             (10, 5,  "DIN 4108-4 Tab.2 Z.5.9 Expandierter Kork (ICB) 5/10"),
    "MAT_WOOD_FIBER_040":   (5, 3,   "DIN 4108-4 Tab.2 Z.5.10 Holzfaserdaemmstoff (WF) 3/5"),
    # DIN EN ISO 10456 Tab. 3 (Spalte trocken zuerst; mu bereits trocken)
    "MAT_GYPSUM_BOARD":     (10, 4,  "DIN EN ISO 10456 Tab.3 Gipskartonplatte 10/4"),
    "MAT_WOOD_SPRUCE":      (50, 20, "DIN EN ISO 10456 Tab.3 Nutzholz 50/20"),
    "MAT_WOOD_OAK":         (50, 20, "DIN EN ISO 10456 Tab.3 Nutzholz 50/20"),
    "MAT_OSB":              (50, 30, "DIN EN ISO 10456 Tab.3 OSB-Platten 50/30"),
}

# GEMELDET, NICHT geaendert: Bestand-mu passt zu keiner Norm-Grenze (mehrdeutige
# Provenienz — koennte bewusste Projekt-Anpassung sein). id -> (empf_dry, empf_wet, grund)
ORIGINALS_FLAG = {
    "MAT_EPS_035":            (100, 20, "Bestand mu=50 != DIN 4108-4 Tab.2 EPS 20/100"),
    "MAT_EPS_032":            (100, 20, "Bestand mu=50 != DIN 4108-4 Tab.2 EPS 20/100"),
    "MAT_XPS_035":            (250, 80, "Bestand mu=100 != DIN 4108-4 Tab.2 XPS 80/250"),
    "MAT_PUR_024":            (200, 40, "Bestand mu=50 != DIN 4108-4 Tab.2 PUR 40/200"),
    "MAT_PERIMETER_INSULATION": (250, 80, "Bestand mu=150 (XPS); DIN 4108-4 Tab.2 XPS 80/250"),
    "MAT_LIME_CEMENT_PLASTER": (35, 15, "Bestand mu=19 != DIN 4108-4 Tab.1 Z.1.1.1 Kalkzementputz 15/35"),
    "MAT_THERMAL_PLASTER":     (20, 5,  "Bestand mu=10 != DIN 4108-4 Tab.2 Z.5.11 Waermedaemmputz 5/20"),
    "MAT_SCREED_CEMENT":       (35, 15, "Bestand mu=20 != DIN 4108-4 Tab.1 Z.1.3.2 Zementestrich 15/35"),
    "MAT_SCREED_ANHYDRITE":    (35, 15, "Bestand mu=10 != DIN 4108-4 Tab.1 Z.1.3.3 Anhydritestrich 15/35"),
    "MAT_CONCRETE_NORMAL":     (130, 80, "Bestand mu=100; DIN EN ISO 10456 Stahlbeton 2300/l2,3 = 130/80 (100 = mittlere RDK 100/60)"),
    "MAT_CONCRETE_LIGHT":      (None, None, "Bestand mu=10; Sektion mehrdeutig (2.2 Leichtbeton 70/150 vs 2.4.2 porig 5/15)"),
    "MAT_PLYWOOD":             (150, 50, "Bestand mu=50 = wet-cup von ISO 10456 Sperrholz 150/50 (vermutl. generischer Holz-Einzelwert)"),
    "MAT_PARQUET":             (50, 20, "Bestand mu=50; falls Nutzholz -> ISO 50/20, aber norm_ref TAB_7 (Bodenbelag, evtl. versiegelt)"),
}


def _rebuild_with_mu_wet(entry: dict) -> dict:
    """Neues Eintrags-Dict mit 'mu_wet': null direkt hinter 'mu' (Key-Reihenfolge
    erhalten, additiv). Vorhandenes mu_wet bleibt (idempotent)."""
    if "mu_wet" in entry:
        return entry
    out = {}
    for k, v in entry.items():
        out[k] = v
        if k == "mu":
            out["mu_wet"] = None
    if "mu_wet" not in out:  # Eintrag ohne mu (Luftschicht) -> unveraendert
        return entry
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    bmv = _load_bmv()
    _iso, gen_entries, gen_values = bmv.build(False)
    gen_ids = {e["id"] for e in gen_entries}

    cat = json.loads(MATERIALS_JSON.read_text(encoding="utf-8"))
    ov = json.loads(VALUES_JSON.read_text(encoding="utf-8"))
    entries = ov["entries"]

    fixes, adds, noops, flags, keeps, missing = [], [], [], [], [], []

    def apply(eid, new_mu, new_wet, quelle, bucket_note=""):
        cur = entries[eid]
        old_mu = cur.get("mu")
        old_wet = cur.get("mu_wet")
        action = None
        if old_mu != new_mu:
            action = ("FIX", eid, old_mu, new_mu, new_wet, quelle)
            fixes.append(action)
        elif new_wet is not None and old_wet != new_wet:
            action = ("ADD", eid, old_mu, new_mu, new_wet, quelle)
            adds.append(action)
        else:
            noops.append((eid, old_mu, new_mu, new_wet))
        if not args.dry_run:
            cur["mu"] = new_mu
            if new_wet is not None:
                cur["mu_wet"] = new_wet
            else:
                cur.pop("mu_wet", None)

    # --- 1) GENERIERTE Eintraege: mu/mu_wet aus der Norm (via build-material-variants)
    for eid in sorted(gen_ids):
        if eid not in entries:
            continue  # gehalten (Metalle, lambda>3) — nicht im aktiven Overlay
        v = gen_values[eid]
        apply(eid, v["mu"], v.get("mu_wet"), "generator (DIN 4108-4 / ISO 10456)")

    # --- 2) URSPRUENGLICHE Eintraege: nur belegte Doppelgrenzen
    for eid, (mu_dry, mu_wet, quelle) in ORIGINALS_APPLY.items():
        if eid not in entries:
            missing.append(eid); continue
        apply(eid, mu_dry, mu_wet, quelle)

    for eid, (rd, rw, grund) in ORIGINALS_FLAG.items():
        cur = entries.get(eid, {})
        flags.append((eid, cur.get("mu"), rd, rw, grund))

    # --- 3) Rest (Einzelwerte ohne Doppelgrenze): unveraendert, nur bilanziert
    handled = gen_ids | set(ORIGINALS_APPLY) | set(ORIGINALS_FLAG)
    for eid, v in entries.items():
        if eid in handled:
            continue
        keeps.append((eid, v.get("mu")))

    # --- 4) Struktur: mu_wet:null in materials.json (public), Key hinter mu
    struct_added = 0
    new_mats = []
    for e in cat["materials"]:
        if "mu" in e and "mu_wet" not in e:
            new_mats.append(_rebuild_with_mu_wet(e)); struct_added += 1
        else:
            new_mats.append(e)
    cat["materials"] = new_mats

    # ---------------------------------------------------------------- Bericht
    print("== Nachtrag mu_wet (zweite Diffusionsgrenze) ==\n")
    print(f"GENERIERT (ADR-032, {len(gen_ids & set(entries))} im Overlay):")
    print(f"  FIX  (mu feucht->trocken, +mu_wet): {sum(1 for f in fixes if 'generator' in f[5])}")
    print(f"  ADD  (mu bleibt, +mu_wet):          {sum(1 for a in adds if 'generator' in a[5])}")
    print(f"  NOOP (Einzelwert, kein mu_wet):     {len(noops)}")
    print(f"\nURSPRUENGLICH (Bestand):")
    print(f"  APPLY: {len(ORIGINALS_APPLY)}  (FIX {sum(1 for f in fixes if 'generator' not in f[5])}"
          f" / ADD {sum(1 for a in adds if 'generator' not in a[5])})")
    print(f"  FLAG (gemeldet, NICHT geaendert): {len(flags)}")
    print(f"  KEEP (Einzelwert/dampfdicht):     {len(keeps)}")
    if missing:
        print(f"  !! APPLY-id nicht im Overlay: {missing}")

    total_wet = sum(1 for v in entries.values() if v.get("mu_wet") is not None) \
        if not args.dry_run else \
        (sum(1 for f in fixes) + sum(1 for a in adds))
    print(f"\nStruktur materials.json: +{struct_added} x 'mu_wet': null")

    print("\n-- URSPRUENGLICH APPLY (Beleg) --")
    for eid in sorted(ORIGINALS_APPLY):
        if eid not in entries:
            continue
        mu_dry, mu_wet, q = ORIGINALS_APPLY[eid]
        was = "FIX" if any(f[1] == eid for f in fixes) else "ADD"
        print(f"  [{was}] {eid:26s} mu->{mu_dry:<5} mu_wet={mu_wet:<4} | {q}")

    print("\n-- URSPRUENGLICH FLAG (Master-Entscheidung, NICHT geaendert) --")
    for eid, curmu, rd, rw, grund in flags:
        emp = f"empf. {rd}/{rw}" if rd is not None else "empf. offen"
        print(f"  {eid:26s} Bestand mu={curmu!s:<6} {emp:<14} | {grund}")

    print("\n-- Stichprobe generierte FIX (8) --")
    for f in fixes[:8]:
        _, eid, oldmu, newmu, newwet, _ = f
        print(f"  {eid:30s} mu {oldmu}->{newmu}  mu_wet={newwet}")

    if args.dry_run:
        print("\n[dry-run] nichts geschrieben.")
        return 0

    MATERIALS_JSON.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n",
                              encoding="utf-8")
    VALUES_JSON.write_text(json.dumps(ov, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    n_wet = sum(1 for v in entries.values() if v.get("mu_wet") is not None)
    print(f"\ngeschrieben: materials.json (+{struct_added} Struktur), "
          f"Overlay ({n_wet} Eintraege mit Doppelgrenze).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
