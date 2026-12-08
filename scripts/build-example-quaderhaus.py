#!/usr/bin/env python3
"""
build-example-quaderhaus.py — erzeugt examples/v4.0/quaderhaus-geometrie.json

Synthetischer Golden fuer die Geometriefelder des Schemas 4.0.1 (Paket B).
Rein ERFUNDEN: kein Bezug zu einem realen Gebaeude. Er ist die gemeinsame
Referenz fuer drei Repos (din18599-ifc, DWEapp, dwe-revit) und hat genau eine
Aufgabe: jedes neue Feld einmal sinnvoll befuellt zu zeigen, geometrisch
stimmig, ohne Warnung des Validators.

Haus: Quader 10,00 m x 8,00 m (Aussenmass), Kellergeschoss + Erdgeschoss, Flachdach.
    Projekt-z:  UK Bodenplatte -3,30 | OKRD0 KG -3,00 | OKRD KG = OKRD0 EG 0,00
                OKRD EG (Dach) 2,75 | Gelaende -1,00 (schneidet das KG)
    Waende:     aussen 0,40 m, innen 0,20 m (Achse x = 5,00)
    Raeume:     KG 1 Raum, EG 2 Raeume (durch die Innenwand getrennt) — so steht
                die Decke ueber dem KG unter zwei Raeumen (Spec 3.5, SOURCE_KEY)
    Fenster:    1 Stueck in der Suedwand des EG, Bruestung 0,90 m ab OKFF0
    Gelaendeschnitt: die KG-Aussenwaende sind an z = -1,00 in 'ground' und
                'exterior' geteilt (B-D8)

Massbezug laut Spec 3.3: Aussenwand und Dach und Bodenplatte nach Aussenmass
(outer), Innenwand und Decke zwischen Raeumen nach Achse (axis). Ringe sind
BRUTTO, 4 Nachkommastellen, Normale aus space_a heraus.

Aufruf:
    python3 scripts/build-example-quaderhaus.py
"""
import json
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ZIEL = REPO / "examples" / "v4.0" / "quaderhaus-geometrie.json"

# --- Masse --------------------------------------------------------------------
X1, Y1 = 10.0, 8.0                 # Aussenmass
T_AUSSEN, T_INNEN = 0.40, 0.20
XM = 5.0                           # Achse der Innenwand
Z_BODEN_UK = -3.30                 # UK Bodenplatte
Z_KG_OKRD0, Z_KG_OKFF0 = -3.00, -2.95
Z_KG_UKRD, Z_KG_OKRD = -0.20, 0.00
Z_EG_OKRD0, Z_EG_OKFF0 = 0.00, 0.05
Z_EG_UKRD, Z_EG_OKRD = 2.55, 2.75
Z_EG_OKFF_OBEN = 2.80
Z_GELAENDE = -1.00
AX = T_AUSSEN / 2                  # Achse der Aussenwaende: 0,20 m nach innen


def r4(x: float) -> float:
    return round(x + 0.0, 4)       # +0.0 vermeidet "-0.0"


def pt(x, y, z):
    return [r4(x), r4(y), r4(z)]


def ifc_guid(name: str) -> str:
    """Deterministische, offensichtlich synthetische 22-stellige IFC-GlobalId."""
    zeichen = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
    zahl = uuid.uuid5(uuid.NAMESPACE_URL, "urn:quaderhaus:" + name).int
    return "".join(zeichen[(zahl >> (6 * i)) & 63] for i in range(22))


def newell(ring):
    nx = ny = nz = 0.0
    for i, (x1, y1, z1) in enumerate(ring):
        x2, y2, z2 = ring[(i + 1) % len(ring)]
        nx += (y1 - y2) * (z1 + z2)
        ny += (z1 - z2) * (x1 + x2)
        nz += (x1 - x2) * (y1 + y2)
    return nx, ny, nz


def polygon_3d(ring, normal):
    """polygon_3d_set mit EINEM Polygon; Ring so gedreht, dass Newell == normal."""
    n = newell(ring)
    if n[0] * normal[0] + n[1] * normal[1] + n[2] * normal[2] < 0:
        ring = list(reversed(ring))
    return {
        "coordinate_system": "project",
        "polygons": [{"outer": ring}],
        "normal": [r4(k) for k in normal],
    }


def flaeche(ring):
    n = newell(ring)
    return (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5 / 2


def rechteck_xz(y, x0, x1, z0, z1):
    return [pt(x0, y, z0), pt(x1, y, z0), pt(x1, y, z1), pt(x0, y, z1)]


def rechteck_yz(x, y0, y1, z0, z1):
    return [pt(x, y0, z0), pt(x, y1, z0), pt(x, y1, z1), pt(x, y0, z1)]


def rechteck_xy(z, x0, x1, y0, y1):
    return [pt(x0, y0, z), pt(x1, y0, z), pt(x1, y1, z), pt(x0, y1, z)]


def footprint(z, x0, x1, y0, y1):
    """polygon_2d_set, gegen den Uhrzeigersinn von oben."""
    return {"z_m": r4(z), "polygons": [{"outer": [
        [r4(x0), r4(y0)], [r4(x1), r4(y0)], [r4(x1), r4(y1)], [r4(x0), r4(y1)]]}]}


# --- Gruppen (Fingerprint im Projektsystem) ---------------------------------------
GRUPPEN = [
    ("AW-S", "wall", (0, -1, 0), 0.0), ("AW-N", "wall", (0, 1, 0), Y1),
    ("AW-W", "wall", (-1, 0, 0), 0.0), ("AW-O", "wall", (1, 0, 0), X1),
    ("IW-01", "wall", (1, 0, 0), XM),
    # Bodenplatte: n = (0,0,-1) auf z = -3,30, also dist = +3,30 entlang der Normalen
    ("BP-KG", "slab_basement", (0, 0, -1), 3.30),
    ("DE-KG", "ceiling", (0, 0, 1), Z_KG_OKRD),
    ("DA-01", "roof", (0, 0, 1), Z_EG_OKRD),
]


def gruppe(gid, typ, n, dist):
    return {
        "id": gid, "name": gid, "element_type": typ,
        "fingerprint": {
            "normal_x": n[0], "normal_y": n[1], "normal_z": n[2], "dist_m": dist,
            "coordinate_system": "project",
            "tolerance": {"angle_tolerance_deg": 1.0, "dist_tolerance_m": 0.02},
        },
    }


# --- Quell-Bauteile -------------------------------------------------------------
def wand(name):
    return {"source_id": ifc_guid(name), "source_kind": "ifc_guid"}


def element(eid):
    return {"source_id": str(eid), "source_kind": "revit_element_id"}


ID_DECKE_KG, ID_BODENPLATTE, ID_DACH = 910002, 910001, 910003


def baue() -> dict:
    grenzen = []

    def grenze(gid, gruppe_ref, a, b, art, ring, normal, quelle, abschnitt,
               bezug, relevant, tilt, orientation=None, oeffnungen=None,
               heizlast=True):
        geo = polygon_3d(ring, normal)
        netto = flaeche(ring) - sum(o["area_m2"] for o in (oeffnungen or []))
        g = {
            "id": gid, "element_group_ref": gruppe_ref,
            "space_a": a, "space_b": b, "adjacency_type": art,
            "measurement_reference": bezug,
            "area_18599": round(netto, 4),
            "tilt": tilt,
            "relevant_18599": relevant, "relevant_heizlast": heizlast,
            "geometry_3d": geo, "source_element": quelle, "section_key": abschnitt,
        }
        if orientation is not None:
            g["orientation"] = orientation
        if oeffnungen:
            g["openings"] = oeffnungen
        grenzen.append(g)

    # ---- KG: Waende, geteilt am Gelaendeschnitt (B-D8) ----
    seiten = [  # name, gruppe, normale, azimut, Ring-Funktion (z0, z1)
        ("S", "AW-S", (0, -1, 0), 180.0, lambda z0, z1: rechteck_xz(0.0, 0.0, X1, z0, z1)),
        ("N", "AW-N", (0, 1, 0), 0.0, lambda z0, z1: rechteck_xz(Y1, 0.0, X1, z0, z1)),
        ("W", "AW-W", (-1, 0, 0), 270.0, lambda z0, z1: rechteck_yz(0.0, 0.0, Y1, z0, z1)),
        ("O", "AW-O", (1, 0, 0), 90.0, lambda z0, z1: rechteck_yz(X1, 0.0, Y1, z0, z1)),
    ]
    for kuerzel, gref, n, az, ring in seiten:
        q = wand(f"wand-kg-{kuerzel}")
        grenze(f"B-KG-{kuerzel}-ERD", gref, "R-KG-01", None, "ground_basement_heated",
               ring(Z_KG_OKRD0, Z_GELAENDE), n, q, "ground", "outer", True, 90.0, az)
        grenze(f"B-KG-{kuerzel}-AUS", gref, "R-KG-01", None, "exterior",
               ring(Z_GELAENDE, Z_KG_OKRD), n, q, "exterior", "outer", True, 90.0, az)

    # ---- KG: Bodenplatte gegen Erdreich, auf UK Bodenplatte (KE) ----
    grenze("B-KG-BODEN", "BP-KG", "R-KG-01", None, "ground_slab",
           rechteck_xy(Z_BODEN_UK, 0.0, X1, 0.0, Y1), (0, 0, -1),
           element(ID_BODENPLATTE), "ground", "outer", True, 180.0)

    # ---- Decke ueber dem KG, UNTER ZWEI Raeumen (DI, Achsmass) ----
    for r, (x0, x1) in (("R-EG-01", (AX, XM)), ("R-EG-02", (XM, X1 - AX))):
        grenze(f"B-DE-{r[-2:]}", "DE-KG", "R-KG-01", r, "same_zone",
               rechteck_xy(Z_KG_OKRD, x0, x1, AX, Y1 - AX), (0, 0, 1),
               element(ID_DECKE_KG), "room", "axis", False, 0.0)

    # ---- EG: Aussenwaende, je Raum ein Abschnitt (Raumwechsel der Gegenseite
    # gibt es nicht, geteilt wird wegen space_a) ----
    fenster_ring = rechteck_xz(0.0, 1.50, 3.00, Z_EG_OKFF0 + 0.90, Z_EG_OKFF0 + 0.90 + 1.20)
    fenster = {
        "id": "O-910100", "opening_type": "window", "count": 1,
        "width_m": 1.5, "height_m": 1.2, "area_m2": 1.8,
        "measurement_rule": "clear_structural",
        "ifc_guid": ifc_guid("fenster-eg-s"), "sill_height_m": 0.9,
        "geometry_3d": polygon_3d(fenster_ring, (0, -1, 0)),
    }
    eg = lambda gid, gref, r, n, az, ring, q, oeff=None: grenze(  # noqa: E731
        gid, gref, r, None, "exterior", ring, n, q, "exterior", "outer", True,
        90.0, az, oeff)
    eg("B-EG-S-01", "AW-S", "R-EG-01", (0, -1, 0), 180.0,
       rechteck_xz(0.0, 0.0, XM, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-S"), [fenster])
    eg("B-EG-S-02", "AW-S", "R-EG-02", (0, -1, 0), 180.0,
       rechteck_xz(0.0, XM, X1, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-S"))
    eg("B-EG-N-01", "AW-N", "R-EG-01", (0, 1, 0), 0.0,
       rechteck_xz(Y1, 0.0, XM, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-N"))
    eg("B-EG-N-02", "AW-N", "R-EG-02", (0, 1, 0), 0.0,
       rechteck_xz(Y1, XM, X1, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-N"))
    eg("B-EG-W-01", "AW-W", "R-EG-01", (-1, 0, 0), 270.0,
       rechteck_yz(0.0, 0.0, Y1, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-W"))
    eg("B-EG-O-02", "AW-O", "R-EG-02", (1, 0, 0), 90.0,
       rechteck_yz(X1, 0.0, Y1, Z_EG_OKRD0, Z_EG_OKRD), wand("wand-eg-O"))

    # ---- Innenwand (WI, Achse): space_a = R-EG-01, Normale +x ----
    grenze("B-EG-IW", "IW-01", "R-EG-01", "R-EG-02", "same_zone",
           rechteck_yz(XM, AX, Y1 - AX, Z_EG_OKRD0, Z_EG_OKRD), (1, 0, 0),
           wand("wand-eg-innen"), "room", "axis", False, 90.0, 90.0)

    # ---- Flachdach (DF), Aussenmass, je Raum ein Teil ----
    for r, (x0, x1) in (("R-EG-01", (0.0, XM)), ("R-EG-02", (XM, X1))):
        grenze(f"B-DA-{r[-2:]}", "DA-01", r, None, "exterior",
               rechteck_xy(Z_EG_OKRD, x0, x1, 0.0, Y1), (0, 0, 1),
               element(ID_DACH), "exterior", "outer", True, 0.0)

    huelle = sum(g["area_18599"] for g in grenzen if g["relevant_18599"])

    raum = lambda rid, name, nr, sto, a, x0, x1, y0, y1, z, h: {  # noqa: E731
        "id": rid, "dwe_uid": "QH-" + rid, "name": name, "number": nr,
        "storey_ref": sto, "room_type_ref": "WOHNRAUM",
        "zone_memberships": [{"zone_type": "thermal", "zone_id": "Z-THERM-01"},
                             {"zone_type": "dwelling_unit", "zone_id": "Z-WE1"}],
        "heating_status": "heated",
        "area_ngf_m2": round((x1 - x0) * (y1 - y0), 4), "height_m": h,
        "volume_ve_m3": round((x1 - x0) * (y1 - y0) * h, 4),
        "footprint_structural": footprint(z, x0, x1, y0, y1),
    }
    ri = T_AUSSEN
    raeume = [
        raum("R-KG-01", "Keller", "K.01", "S-KG", 0, ri, X1 - ri, ri, Y1 - ri, Z_KG_OKRD0, 2.75),
        raum("R-EG-01", "Wohnraum West", "1.01", "S-EG", 0, ri, XM - T_INNEN / 2, ri, Y1 - ri, Z_EG_OKRD0, 2.50),
        raum("R-EG-02", "Wohnraum Ost", "1.02", "S-EG", 0, XM + T_INNEN / 2, X1 - ri, ri, Y1 - ri, Z_EG_OKRD0, 2.50),
    ]

    sidecar = {
        "schema_info": {"url": "https://din18599-ifc.de/schema/v4.0/sidecar", "version": "4.0.1"},
        "meta": {
            "project_name": "Quaderhaus (synthetisch)",
            "building_uid": "quaderhaus-0000-0000-0000-000000000001",
            "created_at": "2026-12-08T09:00:00Z",
            "norm_editions": {"din_18599": "2018-09", "din_277": "2021-08", "geg": "2024"},
            "true_north_offset_deg": 0.0,
            "azimuth_reference": "geographic",
            "ve_method": "approximation",
            "source": {"origin": "MANUAL", "tool": "scripts/build-example-quaderhaus.py",
                       "tool_version": "1.0.0"},
        },
        "input": {
            "building": {
                "type": "residential", "subtype": "Synthetischer Quader, Golden fuer Schema 4.0.1",
                "ngf_m2": round(sum(r["area_ngf_m2"] for r in raeume), 4),
                "bgf_m2": 160.0,
                "ve_m3": round(sum(r["volume_ve_m3"] for r in raeume), 4),
                "envelope_area_m2": round(huelle, 4),
                "storeys_above_ground": 1, "storeys_below_ground": 1,
                "terrain_elevation_m": Z_GELAENDE,
            },
            "storeys": [
                {"id": "S-KG", "name": "Kellergeschoss", "elevation_m": Z_KG_OKRD0,
                 "height_m": 2.75, "below_ground": True,
                 "levels": {
                     "structural_floor_bottom_m": Z_BODEN_UK,
                     "structural_floor_m": Z_KG_OKRD0, "finished_floor_m": Z_KG_OKFF0,
                     "structural_ceiling_bottom_m": Z_KG_UKRD,
                     "structural_ceiling_top_m": Z_KG_OKRD},
                 "footprint_outer": footprint(Z_KG_OKRD0, 0.0, X1, 0.0, Y1)},
                {"id": "S-EG", "name": "Erdgeschoss", "elevation_m": Z_EG_OKRD0,
                 "height_m": 2.50, "below_ground": False,
                 "levels": {
                     "structural_floor_m": Z_EG_OKRD0, "finished_floor_m": Z_EG_OKFF0,
                     "structural_ceiling_bottom_m": Z_EG_UKRD,
                     "structural_ceiling_top_m": Z_EG_OKRD,
                     "finished_floor_above_m": Z_EG_OKFF_OBEN},
                 "footprint_outer": footprint(Z_EG_OKRD0, 0.0, X1, 0.0, Y1)},
            ],
            "rooms": raeume,
            "zones": [
                {"id": "Z-THERM-01", "name": "Beheizte Zone", "zone_type": "thermal",
                 "usage_profile_ref": "WG_R2", "conditioned": True,
                 "area_m2": round(sum(r["area_ngf_m2"] for r in raeume), 4)},
                {"id": "Z-WE1", "name": "Wohneinheit 1", "zone_type": "dwelling_unit"},
            ],
            "element_groups": [gruppe(*g) for g in GRUPPEN],
            "boundaries": grenzen,
            "openings_index": [
                {"opening_ref": o["id"], "boundary_ref": g["id"],
                 "element_group_ref": g["element_group_ref"], "room_ref": g["space_a"],
                 "opening_type": o["opening_type"], "area_m2": o["area_m2"],
                 "orientation": g["orientation"], "tilt": g["tilt"],
                 "geg_reference_row": "2"}
                for g in grenzen for o in g.get("openings", [])
            ],
        },
    }
    return sidecar


def main() -> int:
    ZIEL.write_text(json.dumps(baue(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    d = json.loads(ZIEL.read_text(encoding="utf-8"))
    print(f"{ZIEL.relative_to(REPO)}: {len(d['input']['boundaries'])} Grenzen, "
          f"{len(d['input']['rooms'])} Raeume, "
          f"Huelle {d['input']['building']['envelope_area_m2']} m2")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
