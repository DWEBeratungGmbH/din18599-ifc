#!/usr/bin/env python3
"""
test_dwe_validate.py — Negativtests fuer den Validator.

Jede Regel bekommt ein gezielt kaputtes Sidecar und muss anschlagen. Zusaetzlich
die Gegenprobe: keiner dieser Codes darf im sauberen Referenz-Beispiel auftauchen
(sonst ist die Regel ein Falsch-Positiv-Generator).

Ohne diese Tests verrottet der Validator lautlos — eine Regel, die nie ausloest,
sieht genauso aus wie eine, die funktioniert.

Aufruf:
    python3 tools/test_dwe_validate.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dwe_validate import lade_kataloge, validiere  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
BEISPIEL = REPO / "examples" / "v4.0" / "beispiel1" / "energy.din18599.json"
QUADERHAUS = REPO / "examples" / "v4.0" / "quaderhaus-geometrie.json"

GEOMETRIE_CODES = [
    "GEOMETRY_AREA_MISMATCH", "GEOMETRY_NOT_PLANAR", "GEOMETRY_NORMAL_MISMATCH",
    "GEOMETRY_TILT_MISMATCH", "OPENING_OUTSIDE_BOUNDARY", "LEVELS_ORDER",
    "SOURCE_KEY_DUPLICATE",
]


def _grenze(**kwargs) -> dict:
    """Minimale Boundary, per kwargs gezielt verbogen."""
    basis = {
        "id": "B1",
        "element_group_ref": "AW-NO-01",
        "space_a": "R-WE1-01",
        "adjacency_type": "exterior",
    }
    basis.update(kwargs)
    return basis


def baue_faelle(basis: dict) -> list[tuple[str, dict, str]]:
    faelle: list[tuple[str, dict, str]] = []

    d = copy.deepcopy(basis)
    d["input"]["rooms"][0]["room_type_ref"] = "SCHWIMMHALLE"
    faelle.append(("unbekannter room_type_ref", d, "ROOM_TYPE_UNRESOLVED"))

    d = copy.deepcopy(basis)
    d["input"]["rooms"][0]["zone_memberships"][0]["zone_id"] = "Z-GIBTS-NICHT"
    faelle.append(("Zone existiert nicht", d, "ZONE_UNRESOLVED"))

    d = copy.deepcopy(basis)
    d["input"]["element_groups"][0]["construction_ref"] = "C-FAKE"
    faelle.append(("construction_ref ins Leere", d, "CONSTRUCTION_UNRESOLVED"))

    # Zwei Gruppen auf derselben Ebene mit gleichem Typ waeren in Wahrheit eine.
    d = copy.deepcopy(basis)
    d["input"]["element_groups"][1]["fingerprint"] = copy.deepcopy(
        d["input"]["element_groups"][0]["fingerprint"]
    )
    faelle.append(("Fingerprint-Kollision", d, "FINGERPRINT_COLLISION"))

    # Der Befund aus der Revit-Testphase: raumbegrenzendes Toposolid
    # verfaelscht die gemeldeten Raumvolumina still (-2,9 Prozent).
    d = copy.deepcopy(basis)
    for raum in d["input"]["rooms"][:12]:
        if "volume_ve_m3" in raum:
            raum["volume_reported_m3"] = round(raum["volume_ve_m3"] * 0.971, 2)
    faelle.append(("Toposolid raumbegrenzend", d, "TOPOSOLID_ROOM_BOUNDING"))

    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [
        _grenze(adjacency_type="low_heated", space_b="R-WE2-01",
                measurement_reference="outer")
    ]
    faelle.append(("Massbezug widerspricht adjacency_type", d,
                   "MEASUREMENT_REFERENCE_MISMATCH"))

    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [_grenze(space_b="R-WE2-01")]
    faelle.append(("exterior mit Gegenraum", d, "BOUNDARY_SPACE_B_UNEXPECTED"))

    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [_grenze(adjacency_type="unheated")]
    faelle.append(("unheated ohne Gegenraum", d, "BOUNDARY_SPACE_B_MISSING"))

    # internal_unheated ist eine INNERE Grenzflaeche — space_b ist Pflicht.
    # Die Regel kommt aus dem Katalog (space_b_required), nicht aus Code.
    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [_grenze(adjacency_type="internal_unheated")]
    faelle.append(("internal_unheated ohne Gegenraum", d,
                   "BOUNDARY_SPACE_B_MISSING"))

    # Lichtes Rohbaumass an einer bilanzrelevanten Flaeche: die Huellflaeche
    # waere zu klein gerechnet, calc_ready bleibt gesperrt.
    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [
        _grenze(measurement_reference="clear_structural", relevant_18599=True)
    ]
    faelle.append(("clear_structural an bilanzrelevanter Flaeche", d,
                   "MEASUREMENT_CLEAR_RELEVANT"))

    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [
        _grenze(geometry={"type": "z_range", "z_from": 4.2, "z_to": 0.0})
    ]
    faelle.append(("z_to nicht groesser z_from", d, "Z_RANGE_INVALID"))

    d = copy.deepcopy(basis)
    d["input"]["boundaries"] = [
        _grenze(openings=[{"id": "O1", "opening_type": "window"}])
    ]
    d["input"]["openings_index"] = [{"opening_ref": "O-GEISTER", "boundary_ref": "B1"}]
    faelle.append(("openings_index stimmt nicht", d, "OPENINGS_INDEX_INCONSISTENT"))

    d = copy.deepcopy(basis)
    d["input"]["rooms"][0]["theta_heizlast_standard_c"] = 20
    d["input"]["rooms"][0]["theta_heizlast_override_c"] = 26
    faelle.append(("theta-Override groesser 3 K", d, "THETA_OVERRIDE_LARGE"))

    d = copy.deepcopy(basis)
    d["input"]["building"]["envelope_area_m2"] = 500.0
    d["input"]["boundaries"] = [_grenze(area_18599=300.0, relevant_18599=True)]
    faelle.append(("Huellflaeche ausserhalb Toleranz", d, "ENVELOPE_AREA_MISMATCH"))

    # Raum ausserhalb der thermischen Huelle in einer thermischen Zone. Der
    # Default kommt aus dem Katalog, ohne dass am Raum ein Feld gesetzt ist.
    d = copy.deepcopy(basis)
    d["input"]["rooms"].append({
        "id": "R-TER-01", "name": "Terrasse", "storey_ref": "S-EG",
        "room_type_ref": "AUSSENBEREICH", "heating_status": "unheated",
        "zone_memberships": [{"zone_type": "thermal", "zone_id": "Z-THERM-01"}],
        "area_ngf_m2": 24.0,
    })
    faelle.append(("Aussenbereich in thermischer Zone", d,
                   "ROOM_OUTSIDE_ENVELOPE_IN_ZONE"))

    d = copy.deepcopy(basis)
    d["input"]["rooms"].append({
        "id": "R-WIG-01", "name": "Wintergarten", "storey_ref": "S-EG",
        "room_type_ref": "WINTERGARTEN", "heating_status": "heated",
        "zone_memberships": [], "area_ngf_m2": 12.0,
    })
    faelle.append(("Wintergarten ausserhalb Huelle als beheizt", d,
                   "ROOM_OUTSIDE_ENVELOPE_HEATED"))

    return faelle


def pruefe_override(basis: dict, kataloge: dict) -> bool:
    """
    Der Katalog-Default muss am Raum ueberschreibbar sein — ein beheizter
    Wintergarten innerhalb der Huelle ist ein zulaessiger Fall.
    """
    from dwe_validate import validiere  # lokal, damit der Import oben schlank bleibt

    d = copy.deepcopy(basis)
    d["input"]["rooms"].append({
        "id": "R-WIG-02", "name": "Wintergarten beheizt", "storey_ref": "S-EG",
        "room_type_ref": "WINTERGARTEN", "outside_thermal_envelope": False,
        "heating_status": "heated", "area_ngf_m2": 12.0,
        "zone_memberships": [{"zone_type": "thermal", "zone_id": "Z-THERM-01"}],
    })
    codes = {b.code for b in validiere(d, kataloge).befunde}
    return "ROOM_OUTSIDE_ENVELOPE_IN_ZONE" not in codes


def pruefe_fingerprint_grenzfaelle() -> list[tuple[str, bool]]:
    """Grenzfaelle des Kollisions-Checks.

    Der Check vergleicht Winkelabstaende, nicht gerundete Werte. Fall A ist
    genau der, den die frueher vorgesehene Rundungs-Gleichheit uebersehen
    haette: 0,4 Grad Abstand liegen innerhalb der 1-Grad-Toleranz, fallen aber
    bei 2 Dezimalen in verschiedene Buckets.
    """
    import math

    from dwe_validate import Ergebnis, pruefe_fingerprint_kollisionen

    def gruppe(gid, grad, dist, typ="wall", winkel_tol=1.0):
        return {
            "id": gid, "element_type": typ,
            "fingerprint": {
                "normal_x": math.sin(math.radians(grad)),
                "normal_y": math.cos(math.radians(grad)),
                "normal_z": 0.0,
                "dist_m": dist,
                "tolerance": {"angle_tolerance_deg": winkel_tol,
                              "dist_tolerance_m": 0.02},
            },
        }

    def roh(gid, nx, ny, dist):
        """Gruppe mit direkt gesetzter Normale (fuer den Kanonisierungsfall)."""
        return {
            "id": gid, "element_type": "wall",
            "fingerprint": {
                "normal_x": nx, "normal_y": ny, "normal_z": 0.0, "dist_m": dist,
                "tolerance": {"angle_tolerance_deg": 1.0,
                              "dist_tolerance_m": 0.02},
            },
        }

    faelle = [
        ("0,4 Grad -- Rundung haette getrennt",
         [gruppe("W1", 0.0, 4.20), gruppe("W2", 0.4, 4.21)], True),
        ("antiparallel, dist gespiegelt",
         [roh("W3", 1.0, 0.0, 5.0), roh("W4", -1.0, 0.0, -5.0)], True),
        ("1,8 Grad -- ausserhalb der Toleranz",
         [gruppe("W5", 0.0, 4.20), gruppe("W6", 1.8, 4.20)], False),
        ("gleiche Ebene, anderer Bauteiltyp",
         [gruppe("W7", 0.0, 4.20), gruppe("D1", 0.0, 4.20, typ="roof")], False),
        ("ungleiche Toleranzen -- Maximum gilt",
         [gruppe("W8", 0.0, 4.20), gruppe("W9", 1.4, 4.20, winkel_tol=2.0)], True),
        ("gleiche Ebene, 5 cm auseinander",
         [gruppe("WA", 0.0, 4.20), gruppe("WB", 0.0, 4.25)], False),
    ]

    ergebnisse = []
    for name, gruppen, erwartet_treffer in faelle:
        erg = Ergebnis()
        pruefe_fingerprint_kollisionen({g["id"]: g for g in gruppen}, erg)
        getroffen = any(b.code == "FINGERPRINT_COLLISION" for b in erg.befunde)
        ergebnisse.append((name, getroffen == erwartet_treffer))
    return ergebnisse


def pruefe_geometrie_3d_faelle(golden: dict, kataloge: dict) -> list[tuple[str, bool]]:
    """Gut- und Schlecht-Faelle der 3D-Geometrieregeln (Schema 4.0.1, Spec 5).

    Jede Regel bekommt einen Fall, der anschlagen MUSS, und einen, der knapp
    INNERHALB der Toleranz liegt und NICHT anschlagen darf. Basis ist der
    Golden (Quaderhaus), der selbst frei von diesen Codes sein muss.
    """
    def codes(doc: dict) -> set:
        return {b.code for b in validiere(doc, kataloge).befunde}

    def grenze(doc: dict, gid: str) -> dict:
        return next(b for b in doc["input"]["boundaries"] if b["id"] == gid)

    def geschoss(doc: dict, sid: str) -> dict:
        return next(x for x in doc["input"]["storeys"] if x["id"] == sid)

    ergebnisse: list[tuple[str, bool]] = []

    def fall(name: str, doc: dict, code: str, soll_treffer: bool) -> None:
        ergebnisse.append((f"{code}: {name}", (code in codes(doc)) == soll_treffer))

    sauber = codes(golden)
    ergebnisse.append(("Golden frei von Geometrie-Codes",
                       not (sauber & set(GEOMETRIE_CODES))))

    # --- GEOMETRY_AREA_MISMATCH: Toleranz 1 % bzw. 0,05 m2 (das Groessere) ---
    code = "GEOMETRY_AREA_MISMATCH"
    d = copy.deepcopy(golden); grenze(d, "B-EG-S-01")["area_18599"] += 0.10   # 0,8 %
    fall("0,8 % Abweichung liegt in der Toleranz", d, code, False)
    d = copy.deepcopy(golden); grenze(d, "B-EG-S-01")["area_18599"] += 0.30   # 2,5 %
    fall("2,5 % Abweichung schlaegt an", d, code, True)
    # Oeffnung nicht abgezogen: brutto statt netto in area_18599
    d = copy.deepcopy(golden); grenze(d, "B-EG-S-01")["area_18599"] = 13.75
    fall("Oeffnungsflaeche nicht abgezogen", d, code, True)

    # --- GEOMETRY_NOT_PLANAR: 5 mm ---
    code = "GEOMETRY_NOT_PLANAR"
    d = copy.deepcopy(golden)
    grenze(d, "B-EG-S-02")["geometry_3d"]["polygons"][0]["outer"][2][1] += 0.004
    fall("4 mm aus der Ebene liegt in der Toleranz", d, code, False)
    d = copy.deepcopy(golden)
    grenze(d, "B-EG-S-02")["geometry_3d"]["polygons"][0]["outer"][2][1] += 0.020
    fall("20 mm aus der Ebene schlaegt an", d, code, True)

    # --- GEOMETRY_NORMAL_MISMATCH: 1 Grad; Azimut bei Waenden ---
    code = "GEOMETRY_NORMAL_MISMATCH"
    d = copy.deepcopy(golden)
    grenze(d, "B-EG-S-02")["geometry_3d"]["polygons"][0]["outer"].reverse()
    fall("umgekehrter Umlaufsinn (Normale zeigt in space_a hinein)", d, code, True)
    d = copy.deepcopy(golden); grenze(d, "B-EG-S-02")["orientation"] = 180.5
    fall("Azimut 0,5 Grad daneben liegt in der Toleranz", d, code, False)
    d = copy.deepcopy(golden); grenze(d, "B-EG-S-02")["orientation"] = 90.0
    fall("Azimut 90 Grad daneben schlaegt an", d, code, True)
    d = copy.deepcopy(golden); d["meta"]["true_north_offset_deg"] = 35.0
    fall("Nordversatz ohne angepasste orientation schlaegt an", d, code, True)
    # Gegenprobe: mit passend verschobenen orientation-Werten ist der Versatz gueltig
    d = copy.deepcopy(golden); d["meta"]["true_north_offset_deg"] = 35.0
    for b in d["input"]["boundaries"]:
        if b.get("tilt") == 90.0 and b.get("orientation") is not None:
            b["orientation"] = (b["orientation"] + 35.0) % 360.0
    fall("Nordversatz mit passender orientation ist gueltig", d, code, False)

    # --- GEOMETRY_TILT_MISMATCH: 1 Grad ---
    code = "GEOMETRY_TILT_MISMATCH"
    d = copy.deepcopy(golden); grenze(d, "B-DA-01")["tilt"] = 0.5
    fall("Neigung 0,5 Grad daneben liegt in der Toleranz", d, code, False)
    d = copy.deepcopy(golden); grenze(d, "B-DA-01")["tilt"] = 10.0
    fall("Dach mit tilt 10 statt 0 schlaegt an", d, code, True)

    # --- OPENING_OUTSIDE_BOUNDARY: Ebene und aeusserer Ring, 5 mm ---
    code = "OPENING_OUTSIDE_BOUNDARY"
    def fenster(doc):
        return grenze(doc, "B-EG-S-01")["openings"][0]["geometry_3d"]["polygons"][0]["outer"]
    d = copy.deepcopy(golden)
    for p in fenster(d):
        p[0] = round(p[0] - 1.5, 4)             # buendig an der Wandkante x = 0
    fall("Fenster buendig an der Wandkante", d, code, False)
    d = copy.deepcopy(golden)
    for p in fenster(d):
        p[0] = round(p[0] - 1.503, 4)           # 3 mm ueber die Kante
    fall("3 mm ueber der Wandkante liegt in der Toleranz", d, code, False)
    d = copy.deepcopy(golden)
    for p in fenster(d):
        p[0] = round(p[0] + 4.0, 4)             # x 5,5 bis 7,0: neben der Wand
    fall("Fenster neben dem Ring der Grenze", d, code, True)
    d = copy.deepcopy(golden)
    for p in fenster(d):
        p[1] = 0.02                             # 20 mm vor der Wandebene
    fall("Fenster 20 mm vor der Ebene", d, code, True)

    # --- LEVELS_ORDER: 1 mm ---
    code = "LEVELS_ORDER"
    d = copy.deepcopy(golden)
    lv = geschoss(d, "S-EG")["levels"]
    lv["finished_floor_m"] = lv["structural_floor_m"]            # '<=' erlaubt Gleichheit
    fall("OKRD0 gleich OKFF0 ist erlaubt", d, code, False)
    d = copy.deepcopy(golden)
    lv = geschoss(d, "S-EG")["levels"]
    lv["finished_floor_m"] = lv["structural_ceiling_bottom_m"] - 0.002
    fall("OKFF0 knapp unter UKRD ist erlaubt", d, code, False)
    d = copy.deepcopy(golden)
    lv = geschoss(d, "S-EG")["levels"]
    lv["finished_floor_m"] = lv["structural_ceiling_bottom_m"]   # '<' verlangt echt kleiner
    fall("OKFF0 gleich UKRD verletzt die strenge Ordnung", d, code, True)
    d = copy.deepcopy(golden)
    geschoss(d, "S-EG")["levels"]["structural_floor_m"] = 0.30   # ueber OKFF0
    fall("OKRD0 ueber OKFF0", d, code, True)
    d = copy.deepcopy(golden)
    geschoss(d, "S-KG")["levels"]["structural_floor_bottom_m"] = -2.5  # ueber OKRD0
    fall("UK Bodenplatte ueber OKRD0 des untersten Geschosses", d, code, True)
    d = copy.deepcopy(golden)
    geschoss(d, "S-EG")["levels"]["structural_floor_m"] = -0.30
    geschoss(d, "S-EG")["levels"]["finished_floor_m"] = -0.25   # EG ragt ins KG-Deckenpaket
    fall("Geschosse ueberlappen", d, code, True)

    # --- SOURCE_KEY_DUPLICATE: (Bauteil, ungeordnetes Raumpaar, section_key) ---
    code = "SOURCE_KEY_DUPLICATE"
    quellen = [b["source_element"]["source_id"] for b in golden["input"]["boundaries"]
               if b["id"] in ("B-DE-01", "B-DE-02")]
    ergebnisse.append(("SOURCE_KEY_DUPLICATE: Golden enthaelt die Decke unter zwei Raeumen",
                       len(set(quellen)) == 1 and len(quellen) == 2))
    fall("eine Decke unter zwei Raeumen ist kein Duplikat", golden, code, False)
    d = copy.deepcopy(golden)
    kopie = copy.deepcopy(grenze(d, "B-DE-01")); kopie["id"] = "B-DE-01-DOPPELT"
    d["input"]["boundaries"].append(kopie)
    fall("echtes Duplikat (gleiches Bauteil, Raumpaar, Abschnitt)", d, code, True)
    d = copy.deepcopy(golden)
    kopie = copy.deepcopy(grenze(d, "B-DE-01")); kopie["id"] = "B-DE-01-GEDREHT"
    kopie["space_a"], kopie["space_b"] = kopie["space_b"], kopie["space_a"]
    d["input"]["boundaries"].append(kopie)
    fall("Duplikat mit vertauschtem space_a/space_b (Raumpaar ungeordnet)", d, code, True)
    d = copy.deepcopy(golden)
    kopie = copy.deepcopy(grenze(d, "B-DE-01")); kopie["id"] = "B-DE-01-ABSCHNITT"
    kopie["section_key"] = "room@0.0"
    d["input"]["boundaries"].append(kopie)
    fall("gleiches Bauteil und Raumpaar, anderer Abschnitt", d, code, False)
    d = copy.deepcopy(golden)
    b = grenze(d, "B-DE-01"); b["space_a"], b["space_b"] = b["space_b"], b["space_a"]
    fall("Raumtausch allein aendert den Schluessel nicht", d, code, False)
    # Bauteil ohne Gegenraum: statt des zweiten Raums zaehlt die Angrenzungsart
    d = copy.deepcopy(golden)
    kopie = copy.deepcopy(grenze(d, "B-KG-S-ERD")); kopie["id"] = "B-KG-S-ERD-DOPPELT"
    d["input"]["boundaries"].append(kopie)
    fall("Duplikat ohne Gegenraum (Angrenzungsart als Ersatz)", d, code, True)

    return ergebnisse


def main() -> int:
    if not BEISPIEL.exists():
        print(f"Referenz-Beispiel fehlt: {BEISPIEL}", file=sys.stderr)
        print("Erst erzeugen: python3 scripts/build-example-beispiel1.py", file=sys.stderr)
        return 2

    kataloge = lade_kataloge()
    if not kataloge:
        print("Keine Kataloge unter catalog/core/ gefunden.", file=sys.stderr)
        return 2

    basis = json.loads(BEISPIEL.read_text(encoding="utf-8"))
    faelle = baue_faelle(basis)

    def codes(sidecar: dict) -> set:
        return {b.code for b in validiere(sidecar, kataloge).befunde}

    print(f"{'Fall':42} {'erwarteter Code':32} Ergebnis")
    print("-" * 92)
    fehlgeschlagen = 0
    for name, doc, erwartet in faelle:
        ok = erwartet in codes(doc)
        fehlgeschlagen += 0 if ok else 1
        print(f"{name:42} {erwartet:32} {'PASS' if ok else 'FAIL'}")

    # Gegenprobe: das saubere Beispiel darf keinen dieser Codes ausloesen.
    sauber = codes(basis)
    falsch_positiv = sorted({e for _, _, e in faelle if e in sauber})
    print()
    print("Falsch-Positive im sauberen Beispiel:", ", ".join(falsch_positiv) or "keine")
    fehlgeschlagen += len(falsch_positiv)

    override_ok = pruefe_override(basis, kataloge)
    print(f"Katalog-Default am Raum ueberschreibbar: "
          f"{'PASS' if override_ok else 'FAIL'}")
    fehlgeschlagen += 0 if override_ok else 1

    # Das Referenz-Beispiel muss die dokumentierte Stufe erreichen.
    erg = validiere(basis, kataloge)
    erwartete_stufe = "enriched"
    stufe_ok = erg.erreichte_stufe == erwartete_stufe
    print(f"Referenz-Beispiel erreicht '{erg.erreichte_stufe}' "
          f"(erwartet '{erwartete_stufe}'): {'PASS' if stufe_ok else 'FAIL'}")
    fehlgeschlagen += 0 if stufe_ok else 1

    print()
    print("Fingerprint-Kollision, Grenzfaelle:")
    fp_faelle = pruefe_fingerprint_grenzfaelle()
    for name, ok in fp_faelle:
        print(f"  {name:48} {'PASS' if ok else 'FAIL'}")
        fehlgeschlagen += 0 if ok else 1

    print()
    print("3D-Geometrie (Schema 4.0.1), Gut- und Schlecht-Faelle:")
    if not QUADERHAUS.exists():
        print(f"Golden fehlt: {QUADERHAUS}", file=sys.stderr)
        print("Erst erzeugen: python3 scripts/build-example-quaderhaus.py", file=sys.stderr)
        return 2
    golden = json.loads(QUADERHAUS.read_text(encoding="utf-8"))
    geo_faelle = pruefe_geometrie_3d_faelle(golden, kataloge)
    for name, ok in geo_faelle:
        print(f"  {name:100} {'PASS' if ok else 'FAIL'}")
        fehlgeschlagen += 0 if ok else 1
    # Ein Sidecar ohne Geometrie bleibt gueltig und frei von diesen Codes.
    ohne = codes(basis) & set(GEOMETRIE_CODES)
    ohne_ok = not ohne
    print(f"  {'Sidecar ohne Geometrie loest keine Geometrie-Regel aus':100} "
          f"{'PASS' if ohne_ok else 'FAIL'}")
    fehlgeschlagen += 0 if ohne_ok else 1

    print()
    gesamt = len(faelle) + 3 + len(fp_faelle) + len(geo_faelle) + 1
    print(f"{gesamt - fehlgeschlagen}/{gesamt} Pruefungen bestanden")
    return 1 if fehlgeschlagen else 0


if __name__ == "__main__":
    raise SystemExit(main())
