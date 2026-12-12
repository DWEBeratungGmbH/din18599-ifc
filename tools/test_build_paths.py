#!/usr/bin/env python3
"""
test_build_paths.py — Tests fuer die Eigentuemer-Anmerkungen (x-owner, Schema 4.0.2).

Prueft das Artefakt schema/v4.0/paths.json und den Generator scripts/build-paths.py:

  - jeder Pfad hat genau einen Eigentuemer aus {revit, evebi, akte, berechnung}
  - die Menge der revit-Pfade entspricht exakt der Golden-Liste (Spec GA-M, A4)
  - je Revit-Objekt ist die Zuordnung der direkten Felder unabhaengig von der
    Golden-Liste als Tabelle festgehalten (A4); ein neues Feld ohne Entscheidung
    laesst den Test rot werden (Abnahme S-02)
  - der Generator bricht bei widerspruechlichem Eigentuemer und bei x-owner an
    einer mehrfach referenzierten Definition ab (E11)
  - paths.json ist aktuell; 4.0.0- und 4.0.1-Beispiele validieren unveraendert

Aufruf:
    python3 tools/test_build_paths.py        (auch mit pytest lauffaehig)
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PATHS = REPO / "schema" / "v4.0" / "paths.json"
SCHEMA = REPO / "schema" / "v4.0" / "sidecar.schema.json"
GOLDEN = Path(__file__).resolve().parent / "golden_revit_paths.txt"

_spez = importlib.util.spec_from_file_location(
    "build_paths", REPO / "scripts" / "build-paths.py")
bp = importlib.util.module_from_spec(_spez)
_spez.loader.exec_module(bp)

MENGE = {"revit", "evebi", "akte", "berechnung"}
R, E, A, B = "revit", "evebi", "akte", "berechnung"


def _owner() -> dict[str, str]:
    return {p["path"]: p["owner"] for p in json.loads(
        PATHS.read_text(encoding="utf-8"))["paths"]}


def _felder(owner: str, namen: str) -> dict[str, str]:
    return {n: owner for n in namen.split()}


# A4, Spalte fuer Spalte: direkte Felder je Revit-Objekt und ihr Eigentuemer.
A4_TABELLE: dict[str, dict[str, str]] = {
    "meta": {
        **_felder(R, "true_north_offset_deg azimuth_reference ve_method validation source"),
        **_felder(A, "project_name building_uid created_at updated_at ifc_file_ref norm_editions catalogs"),
    },
    "input.building": {
        **_felder(R, "ngf_m2 bgf_m2 ve_m3 envelope_area_m2 storeys_above_ground "
                     "storeys_below_ground terrain_elevation_m"),
        **_felder(A, "type subtype address construction_year renovation_year "
                     "airtightness thermal_mass ground_geometry"),
        **_felder(B, "envelope_kpis av_ratio"),
    },
    "input.storeys[]": _felder(
        R, "id name elevation_m height_m below_ground levels footprint_outer ifc_guid"),
    "input.rooms[]": {
        **_felder(R, "id dwe_uid ifc_guid name number storey_ref room_type_ref "
                     "zone_memberships heating_status area_ngf_m2 height_m "
                     "volume_ve_m3 volume_reported_m3 footprint_structural"),
        **_felder(A, "outside_thermal_envelope ventilation_function "
                     "theta_heizlast_standard_c theta_heizlast_override_c "
                     "theta_override_reason"),
    },
    "input.zones[]": {
        **_felder(R, "id name zone_type usage_profile_ref conditioned area_m2 volume_m3"),
        **_felder(A, "parent_zone_ref thermal_mass usage_profile_norm_edition "
                     "used_profile_values"),
    },
    "input.element_groups[]": {
        **_felder(R, "id name element_type fingerprint member_elements"),
        **_felder(E, "construction_ref catalog_ref catalog_source u_value delta_u_wb"),
        "din_code": A, "aggregates": B,
    },
    "input.boundaries[]": {
        **_felder(R, "id element_group_ref space_a space_b adjacency_type "
                     "measurement_reference area_18599 orientation tilt "
                     "relevant_18599 relevant_heizlast geometry_3d "
                     "source_element section_key openings"),
        **_felder(E, "fx fx_source area_heizlast"),
        **_felder(A, "shading ground edges geometry"),
    },
    "input.boundaries[].openings[]": {
        **_felder(R, "id opening_type description count width_m height_m area_m2 "
                     "measurement_rule orientation tilt ifc_guid sill_height_m "
                     "geometry_3d"),
        **_felder(E, "construction_ref window_construction_ref geg_reference_row"),
        "shading": A,
    },
}

GANZ_REVIT = ["schema_info", "input.openings_index"]
LISTEN_REVIT = ["input.storeys", "input.rooms", "input.zones",
                "input.element_groups", "input.boundaries",
                "input.boundaries[].openings"]
OBERSTE = {
    "input.constructions": E, "input.window_constructions": E, "input.systems": E,
    "input.climate": A, "input.primary_energy_factors": A,
    "input.energy_certificate": A, "input.targets": A,
    "scenarios": A, "documents": A, "funding": A, "roadmap": A,
    "sla_context": A, "output": B,
}


def test_jeder_pfad_hat_einen_eigentuemer_aus_der_menge():
    daten = json.loads(PATHS.read_text(encoding="utf-8"))
    pfade = [p["path"] for p in daten["paths"]]
    assert len(pfade) == len(set(pfade)) == daten["count"] == 704
    fremd = [p for p in daten["paths"] if p.get("owner") not in MENGE]
    assert not fremd, fremd[:5]


def test_paths_json_ist_aktuell():
    erwartet = json.dumps(bp.baue_artefakt(), indent=2, ensure_ascii=False) + "\n"
    assert PATHS.read_text(encoding="utf-8") == erwartet, \
        "python3 scripts/build-paths.py laufen lassen"


def test_s01_s03_abnahme():
    o = _owner()
    assert o["input.element_groups[].construction_ref"] == E
    assert o["input.rooms[].area_ngf_m2"] == R
    assert o["input.boundaries[].openings[].window_construction_ref"] == E
    assert o["input.boundaries[].openings[].width_m"] == R
    # beide zeigen auf dieselbe Definition shading, haben aber je ein eigenes Eigentum
    assert o["input.boundaries[].shading"] == A
    assert o["input.boundaries[].openings[].shading"] == A
    # Kinder von shading erben je Pfad
    assert all(v == A for k, v in o.items()
               if k.startswith("input.boundaries[].shading."))


def test_a4_tabelle_direkte_felder_exakt():
    o = _owner()
    for objekt, felder in A4_TABELLE.items():
        # Direkte Kinder des Objekts im Artefakt (Pfad + "." + Name, ohne weitere Punkte)
        vorhanden = {p[len(objekt) + 1:] for p in o
                     if p.startswith(objekt + ".")
                     and "." not in p[len(objekt) + 1:]
                     and "[" not in p[len(objekt) + 1:]}
        assert vorhanden == set(felder), (
            objekt, "neu:", sorted(vorhanden - set(felder)),
            "fehlt:", sorted(set(felder) - vorhanden))
        for name, soll in felder.items():
            assert o[f"{objekt}.{name}"] == soll, (objekt, name)


def test_a4_ganze_bereiche_und_listen():
    o = _owner()
    for p in GANZ_REVIT:
        teil = [k for k in o if k == p or k.startswith(p + ".") or k.startswith(p + "[")]
        assert teil and all(o[k] == R for k in teil), p
    for p in LISTEN_REVIT:
        assert o[p] == R and o[p + "[]"] == R, p
    for p, soll in OBERSTE.items():
        teil = [k for k in o if k == p or k.startswith(p + ".") or k.startswith(p + "[")]
        assert teil and all(o[k] == soll for k in teil), p


def test_golden_revit_pfade_exakt():
    golden = [z for z in GOLDEN.read_text(encoding="utf-8").splitlines()
              if z and not z.startswith("#")]
    ist = sorted(p for p, w in _owner().items() if w == R)
    assert ist == sorted(golden), (
        "neu:", sorted(set(ist) - set(golden)),
        "entfallen:", sorted(set(golden) - set(ist)))
    assert any(p.startswith("input.boundaries[].openings[].") for p in golden)


def test_s02_neues_feld_in_rooms_wird_nicht_still_geerbt():
    s = json.loads(SCHEMA.read_text(encoding="utf-8"))
    s["definitions"]["room"]["properties"]["neues_feld"] = {"type": "string"}
    pfade = {p["path"]: p["owner"] for p in bp.sammle_pfade(s)}
    # Das Feld taucht in Golden-Liste und A4-Tabelle nicht auf: beide Tests schlagen an
    golden = {z for z in GOLDEN.read_text(encoding="utf-8").splitlines()
              if z and not z.startswith("#")}
    revit = {p for p, w in pfade.items() if w == R}
    assert revit != golden
    assert pfade["input.rooms[].neues_feld"] in MENGE


# --- Generator: Fehlerfaelle ------------------------------------------------

def _mini(**erg) -> dict:
    s = {"x-owner": "akte", "type": "object",
         "properties": {"a": {"type": "string"}}, "definitions": {}}
    s.update(erg)
    return s


def _fehler(schema: dict) -> str:
    try:
        bp.sammle_pfade(schema)
    except bp.EigentumFehler as e:
        return str(e)
    raise AssertionError("EigentumFehler erwartet")


def test_build_fehler_widerspruechlicher_eigentuemer():
    s = _mini(allOf=[
        {"properties": {"p": {"x-owner": "revit", "type": "string"}}},
        {"properties": {"p": {"x-owner": "evebi", "type": "string"}}},
    ])
    assert "zwei Eigentuemer" in _fehler(s)


def test_build_gleicher_eigentuemer_ueber_zwei_aeste_ist_ok():
    s = _mini(allOf=[
        {"properties": {"p": {"x-owner": "revit", "type": "string"}}},
        {"properties": {"p": {"x-owner": "revit", "type": "string"}}},
    ])
    assert {p["path"]: p["owner"] for p in bp.sammle_pfade(s)}["p"] == "revit"


def test_build_fehler_x_owner_an_mehrfach_referenzierter_definition():
    s = _mini(properties={"a": {"$ref": "#/definitions/d"},
                          "b": {"$ref": "#/definitions/d"}},
              definitions={"d": {"x-owner": "revit", "type": "object",
                                 "properties": {"f": {"type": "string"}}}})
    assert "mehrfach referenziert" in _fehler(s)


def test_build_fehler_x_owner_im_inneren_einer_mehrfach_referenzierten_definition():
    s = _mini(properties={"a": {"$ref": "#/definitions/d"},
                          "b": {"$ref": "#/definitions/d"}},
              definitions={"d": {"type": "object", "properties": {
                  "f": {"x-owner": "revit", "type": "string"}}}})
    assert "mehrfach referenziert" in _fehler(s)


def test_build_fehler_transitiv_mehrfach():
    s = _mini(properties={"a": {"$ref": "#/definitions/outer"},
                          "b": {"$ref": "#/definitions/outer"}},
              definitions={
                  "outer": {"type": "object", "properties": {
                      "i": {"$ref": "#/definitions/inner"}}},
                  "inner": {"x-owner": "revit", "type": "object",
                            "properties": {"f": {"type": "string"}}}})
    assert "mehrfach referenziert" in _fehler(s)


def test_build_x_owner_neben_ref_an_mehrfach_referenzierter_definition_ist_ok():
    s = _mini(properties={"a": {"x-owner": "revit", "$ref": "#/definitions/d"},
                          "b": {"x-owner": "evebi", "$ref": "#/definitions/d"}},
              definitions={"d": {"type": "object",
                                 "properties": {"f": {"type": "string"}}}})
    o = {p["path"]: p["owner"] for p in bp.sammle_pfade(s)}
    assert (o["a"], o["a.f"], o["b"], o["b.f"]) == ("revit", "revit", "evebi", "evebi")


def test_build_fehler_unbekannter_wert_und_fehlende_wurzel():
    s = _mini()
    s["properties"]["a"]["x-owner"] = "kunde"
    assert "kein erlaubter Wert" in _fehler(s)
    s2 = _mini()
    del s2["x-owner"]
    assert "keinen Eigentuemer" in _fehler(s2)


def test_echtes_schema_traegt_kein_x_owner_an_definitionen_mit_mehreren_kontexten():
    s = json.loads(SCHEMA.read_text(encoding="utf-8"))
    kontexte = bp._kontexte_je_definition(s)
    mehrfach = {n for n, k in kontexte.items() if k > 1}
    assert {"shading", "adjacency_type", "heating_system", "polygon_3d_set",
            "ring_3d"} <= mehrfach
    bp.pruefe_eigentuemer(s)
    kaputt = copy.deepcopy(s)
    kaputt["definitions"]["shading"]["x-owner"] = "akte"
    try:
        bp.pruefe_eigentuemer(kaputt)
    except bp.EigentumFehler:
        pass
    else:
        raise AssertionError("EigentumFehler erwartet")


def test_beispiele_validieren_unveraendert():
    beispiele = [
        ("beispiel1/energy.din18599.json", "4.0.0"),
        ("din18599test-v4-draft/energy.din18599.json", None),
        ("quaderhaus-geometrie.json", "4.0.1"),
    ]
    for rel, version in beispiele:
        pfad = REPO / "examples" / "v4.0" / rel
        if version:
            assert json.loads(pfad.read_text("utf-8"))["schema_info"]["version"] == version
        r = subprocess.run([sys.executable, str(REPO / "tools" / "dwe_validate.py"),
                            str(pfad)], capture_output=True, text=True)
        assert r.returncode == 0, (rel, r.stdout[-500:], r.stderr[-500:])


def main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    fehl = 0
    for n, f in tests:
        try:
            f()
            print(f"  {n:90} PASS")
        except Exception as e:  # noqa: BLE001 — Testlauf soll alle Faelle melden
            fehl += 1
            print(f"  {n:90} FAIL: {str(e)[:300]}")
    print(f"\n{len(tests) - fehl}/{len(tests)} Pruefungen bestanden")
    return 1 if fehl else 0


if __name__ == "__main__":
    raise SystemExit(main())
