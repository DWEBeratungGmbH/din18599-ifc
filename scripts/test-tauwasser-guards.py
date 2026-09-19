#!/usr/bin/env python3
"""
test-tauwasser-guards.py — Selbsttest der Unterscheidung im Tauwassernachweis.

WARUM ES DIESE DATEI GIBT
-------------------------
tools/tauwasser.py kennt seit dem 19.09.2026 DREI Nicht-Ergebnisse, und der
ganze Nutzen liegt darin, dass sie auseinandergehalten werden:

  Ergebnis.fehler                 Etwas ist kaputt (Eingabe, Overlay, Katalog).
  Ergebnis.katalogluecke_code     Die Norm laesst das Verfahren zu, Tabelle A.3
                                  fuehrt fuer den Fall keine Zeile. SCHLIESSBAR.
  Ergebnis.nicht_anwendbar_code   Die Norm schliesst das Verfahren aus (5.2.1).

Davor gab es die mittlere Lage nicht: fand die Auswahl keinen passenden
Eintrag, nahm sie still den allgemeinsten, und eine Wand zum niedrig beheizten
Treppenhaus wurde mit dem Aussenklima der Tauperiode gerechnet. Das Ergebnis
sah aus wie ein Nachweis.

Dieser Test prueft deshalb NICHT, ob Zahlen stimmen — das tut
tools/test_tauwasser.py am Normbeispiel aus Anhang B. Er prueft, ob die drei
Zustaende noch getrennt sind. Genau das ist die Eigenschaft, die beim naechsten
Umbau lautlos verloren geht, und sie laesst sich ohne eine einzige Normzahl
festnageln.

WIE ER OHNE NORMLIZENZ LAEUFT
-----------------------------
Wie scripts/test-catalog-guards.py: je Sabotage ein Wegwerf-Repo mit
SYNTHETISCHEN Werte-Overlays (jeder null-Platzhalter bekommt eine Dummy-Zahl).
Der Overlay-Synthesizer wird aus test-catalog-guards.py importiert statt
kopiert — zwei Umsetzungen derselben Sache driften lautlos, und eine davon
waere irgendwann falsch. Es verlaesst nie ein geschuetzter Zahlenwert das
Verzeichnis catalog/values/, und der Test laeuft identisch auf einer Maschine
mit Normlizenz und in der oeffentlichen CI.

Alle Aussagen des Pruefprogramms sind deshalb WERTFREI formuliert: "meldet
eine Luecke", "meldet keinen Ausschluss", "liefert keine Zahl" — nie "M_c
betraegt ...". Mit Dummy-Werten faellt ohnehin kein Tauwasser aus; das ist
kein Mangel, sondern der Grund, warum der Test ohne Lizenz funktioniert.

Aufruf:
    python3 scripts/test-tauwasser-guards.py
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

fehler = 0


def melde(name: str, bestanden: bool, detail: str = "") -> None:
    global fehler
    fehler += 0 if bestanden else 1
    print(f"{name:62} {'PASS' if bestanden else 'FAIL'}  {detail}")


# ---------------------------------------------------------------------------
# Wegwerf-Repo: Katalog-Fixture aus test-catalog-guards.py, plus tools/
# ---------------------------------------------------------------------------

def _katalog_fixture():
    """
    Laedt scripts/test-catalog-guards.py als Modul.

    Der Dateiname traegt Bindestriche und ist damit kein gueltiger Modulname —
    deshalb ueber importlib statt import. Bewusst wiederverwendet: der
    Overlay-Synthesizer ist hier NICHT der Prueflig (das ist tauwasser.py),
    sondern Werkzeug. Eine zweite Kopie waere eine zweite Wahrheit.
    """
    pfad = REPO / "scripts" / "test-catalog-guards.py"
    spec = importlib.util.spec_from_file_location("katalog_guard_test", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


FIXTURE = _katalog_fixture()


PRUEFPROGRAMM = '''
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent
sys.path.insert(0, str(WURZEL / "tools"))

from tauwasser import (  # noqa: E402
    _method_scope, berechne, lade_randbedingungen, periodenwahl,
)

# Irgendein mehrschichtiger Aufbau. Die Zahlen sind frei erfunden und
# bedeutungslos — geprueft wird die Fallunterscheidung, nicht das Ergebnis.
AUFBAU = [
    {"name": "innen", "thickness_m": 0.0125, "mu": 8, "lambda": 0.210},
    {"name": "daemmung", "thickness_m": 0.0800, "mu": 2, "lambda": 0.040},
    {"name": "tragschicht", "thickness_m": 0.3000, "mu": 10, "lambda": 0.790},
]

befunde = []


def pruefe(marke, bedingung, detail=""):
    if not bedingung:
        befunde.append(f"{marke}: {detail}")


def erg(et, adj):
    return berechne(AUFBAU, materialien={}, element_type=et, adjacency_type=adj)


kw = lade_randbedingungen()

MODUS = sys.argv[1] if len(sys.argv) > 1 else ""

if MODUS in ("ohne-overlay", "kein-eintrag"):
    # Ein DEFEKTER Katalog ist keine Luecke. Beide Defektarten werden hier
    # geprueft, weil sie an verschiedenen Stellen entschieden werden:
    #   ohne-overlay  Die Zahlen fehlen -> lade_randbedingungen() meldet es,
    #                 berechne() kommt gar nicht bis zur Auswahl.
    #   kein-eintrag  Die Zahlen sind da, aber der Katalog fuehrt fuer eine
    #                 Periodenart ueberhaupt keinen Eintrag -> das entscheidet
    #                 erst periodenwahl() ueber ohne_eintraege.
    # Wer die zweite Lage als Luecke ausgibt, behauptet, die Norm fuehre dafuer
    # nichts — dabei ist schlicht der Katalog unvollstaendig.
    e = erg("wall", "exterior")
    if MODUS == "ohne-overlay":
        pruefe("OVERLAY_FEHLT_NICHT_ERKANNT", not kw.ok, "Katalog meldet sich als ok")
    else:
        pruefe("KATALOG_UNLESBAR", kw.ok, str(kw.fehler[:2]))
    pruefe("DEFEKT_NICHT_ALS_FEHLER", e.fehler != [], "fehler[] ist leer")
    pruefe("DEFEKT_ALS_LUECKE_AUSGEGEBEN", e.katalogluecke_code is None,
           str(e.katalogluecke_code))
    pruefe("DEFEKT_ALS_AUSSCHLUSS_AUSGEGEBEN", e.nicht_anwendbar_code is None,
           str(e.nicht_anwendbar_code))
    print("\\n".join(befunde))
    raise SystemExit(1 if befunde else 0)

pruefe("KATALOG_UNLESBAR", kw.ok, str(kw.fehler[:2]))
if not kw.ok:
    print("\\n".join(befunde))
    raise SystemExit(1)

treffer = erg("wall", "exterior")
dachdecke = erg("ceiling", "attic_uninsulated")
luecke = erg("wall", "low_heated")
decke = erg("floor", "exterior")
ausschluss = erg("slab_ground", "ground_slab")

# --- 1. Treffer-Richtung: was rechenbar ist, bleibt rechenbar -------------
# Die wichtigste Richtung. Ein Waechter, der nur bestaetigt, dass irgendwo
# keine Zahl steht, ist teurer als keiner: er wuerde auch gruen bleiben, wenn
# die Auswahl gar nichts mehr findet.
for marke, e in (("TREFFER_VERSCHLUCKT_AUSSENWAND", treffer),
                 ("TREFFER_VERSCHLUCKT_DACHDECKE", dachdecke)):
    pruefe(marke,
           not e.katalog_ohne_randbedingungen
           and e.nicht_anwendbar_code is None and e.fehler == [],
           f"luecke={e.katalogluecke_code} aus={e.nicht_anwendbar_code} "
           f"fehler={e.fehler[:1]}")

# --- 2. Die Luecke wird als Luecke gemeldet ------------------------------
pruefe("LUECKE_NICHT_GEMELDET",
       luecke.katalogluecke_code == "keine_randbedingungen",
       str(luecke.katalogluecke_code))
pruefe("LUECKE_ALS_AUSSCHLUSS_AUSGEGEBEN", luecke.nicht_anwendbar_code is None,
       str(luecke.nicht_anwendbar_code))
pruefe("LUECKE_ALS_FEHLER_AUSGEGEBEN", luecke.ok and luecke.fehler == [],
       str(luecke.fehler[:1]))
pruefe("LUECKE_LIEFERT_TROTZDEM_EINE_ZAHL",
       luecke.m_c_gesamt == 0.0 and luecke.nachweis_erfuellt is None,
       f"M_c={luecke.m_c_gesamt} nachweis={luecke.nachweis_erfuellt}")
pruefe("LUECKE_OHNE_KLARTEXT",
       "Tabelle A.3" in luecke.bewertung and "KATALOGLUECKE" in luecke.bewertung,
       luecke.bewertung[:60])
pruefe("LUECKE_OHNE_PERIODENANGABE",
       set(luecke.katalogluecke_perioden)
       == {"tauperiode", "verdunstungsperiode"},
       str(luecke.katalogluecke_perioden))

# --- 3. Der Normausschluss bleibt ein Normausschluss ---------------------
pruefe("AUSSCHLUSS_VERLOREN",
       ausschluss.nicht_anwendbar_code == "erdberuehrte_bauteile",
       str(ausschluss.nicht_anwendbar_code))
pruefe("AUSSCHLUSS_ALS_LUECKE_AUSGEGEBEN",
       not ausschluss.katalog_ohne_randbedingungen,
       str(ausschluss.katalogluecke_code))

# --- 4. Die auskragende Decke gegen Aussenluft ---------------------------
pruefe("DECKE_NICHT_ALS_LUECKE",
       decke.katalog_ohne_randbedingungen and decke.nicht_anwendbar_code is None,
       f"luecke={decke.katalogluecke_code} aus={decke.nicht_anwendbar_code}")
pruefe("DECKE_BEFUND_NICHT_IM_KATALOG",
       "decke_gegen_aussenluft"
       in {f.get("code") for f in _method_scope().get("explicitly_in_scope", [])},
       "explicitly_in_scope fuehrt den Fall nicht")

# --- 5. Die drei Zustaende schliessen einander aus -----------------------
for marke, e in (("wand", treffer), ("luecke", luecke), ("decke", decke),
                 ("ausschluss", ausschluss), ("dachdecke", dachdecke)):
    gesetzt = sum([bool(e.fehler), e.katalog_ohne_randbedingungen,
                   e.normativ_nicht_vorgesehen])
    pruefe("ZUSTAENDE_NICHT_DISJUNKT", gesetzt <= 1, f"{marke}: {gesetzt} gesetzt")

# --- 6. Kein Fall darf zugleich drin und draussen stehen -----------------
bereich = _method_scope()
widerspruch = []
for fall in bereich.get("explicitly_in_scope", []):
    for et in (fall.get("applies_to_element_type") or [None]):
        for adj in (fall.get("applies_to_adjacency") or [None]):
            e = berechne(AUFBAU, materialien={}, element_type=et,
                         adjacency_type=adj)
            if e.normativ_nicht_vorgesehen:
                widerspruch.append((fall.get("code"), et, adj))
pruefe("METHOD_SCOPE_WIDERSPRUCH", widerspruch == [], str(widerspruch))

# --- 7. Die Auswahl selbst raet nicht ------------------------------------
w_luecke = periodenwahl(kw, "wall", "low_heated", None)
pruefe("AUSWAHL_RAET_WIEDER",
       w_luecke.tauperiode is None and w_luecke.verdunstungsperiode is None,
       f"{w_luecke.tauperiode} / {w_luecke.verdunstungsperiode}")
pruefe("AUSWAHL_HAELT_LUECKE_UND_DEFEKT_NICHT_AUSEINANDER",
       w_luecke.ohne_eintraege == []
       and set(w_luecke.ohne_treffer) == {"tauperiode", "verdunstungsperiode"},
       f"treffer={w_luecke.ohne_treffer} eintraege={w_luecke.ohne_eintraege}")
pruefe("AUSWAHL_FRISST_TREFFER",
       periodenwahl(kw, "wall", "exterior", None).vollstaendig,
       "wall/exterior findet keinen Eintrag mehr")

print("\\n".join(befunde))
raise SystemExit(1 if befunde else 0)
'''


def baue_repo(ziel: Path) -> None:
    """Katalog-Fixture inkl. synthetischer Overlays, dazu tools/ und das
    Pruefprogramm."""
    FIXTURE.baue_repo(ziel)
    shutil.copytree(REPO / "tools", ziel / "tools")
    (ziel / "pruefe_unterscheidung.py").write_text(PRUEFPROGRAMM,
                                                   encoding="utf-8")


def lauf(repo: Path, *argv: str) -> tuple[int, str]:
    p = subprocess.run(
        [sys.executable, str(repo / "pruefe_unterscheidung.py"), *argv],
        capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)


def mit_repo(fn):
    """Frisches Wegwerf-Repo je Sabotage. Rueckbau durch Wegwerfen, nie durch
    `git checkout -- <datei>`: das naehme im echten Baum jede andere
    unversionierte Aenderung mit."""
    with tempfile.TemporaryDirectory(prefix="tauwasser-guard-test-") as d:
        repo = Path(d) / "repo"
        baue_repo(repo)
        return fn(repo)


def json_aendern(pfad: Path, fn) -> None:
    d = json.loads(pfad.read_text(encoding="utf-8"))
    fn(d)
    pfad.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")


def text_aendern(pfad: Path, alt: str, neu: str) -> str | None:
    s = pfad.read_text(encoding="utf-8")
    if s.count(alt) != 1:
        return f"Anker nicht eindeutig ({s.count(alt)}x): {alt[:50]}"
    pfad.write_text(s.replace(alt, neu), encoding="utf-8")
    return None


def sabotage_code(name: str, alt: str, neu: str, marke: str) -> None:
    """Sabotage an tools/tauwasser.py."""
    def tue(repo: Path):
        problem = text_aendern(repo / "tools" / "tauwasser.py", alt, neu)
        if problem:
            melde(name, False, problem)
            return
        rc, aus = lauf(repo)
        passt = rc != 0 and marke in aus
        melde(name, passt, f"rc={rc} | " + (marke if passt else aus.strip()[:160]))
    mit_repo(tue)


def sabotage_katalog(name: str, mutator, marke: str) -> None:
    """Sabotage an catalog/core/moisture_conditions.json."""
    def tue(repo: Path):
        json_aendern(repo / "catalog" / "core" / "moisture_conditions.json",
                     mutator)
        rc, aus = lauf(repo)
        passt = rc != 0 and marke in aus
        melde(name, passt, f"rc={rc} | " + (marke if passt else aus.strip()[:160]))
    mit_repo(tue)


def kombi(name: str, mutator, modus: str, code: tuple | None = None,
          marke: str = "", erwarte_rot: bool = True) -> None:
    """
    Katalog-Mutation PLUS optionale Code-Sabotage in einem bestimmten Modus.

    Braucht es fuer den Defekt-Fall 'kein Eintrag der Periodenart': die Lage
    laesst sich nicht herstellen, indem man nur den Code oder nur den Katalog
    anfasst, und im Normalmodus wird sie gar nicht erreicht. Ohne diesen Weg
    waere die Unterscheidung Defekt/Luecke genau an der Stelle ungeprueft, an
    der sie entschieden wird.
    """
    def tue(repo: Path):
        json_aendern(repo / "catalog" / "core" / "moisture_conditions.json",
                     mutator)
        if code is not None:
            problem = text_aendern(repo / "tools" / "tauwasser.py", *code)
            if problem:
                melde(name, False, problem)
                return
        rc, aus = lauf(repo, modus)
        passt = (rc != 0 and marke in aus) if erwarte_rot else rc == 0
        melde(name, passt,
              f"rc={rc} | " + ((marke if erwarte_rot else "") if passt
                               else aus.strip()[:160]))
    mit_repo(tue)


def ohne_tauperiode(d):
    """Katalog fuehrt keinen einzigen Eintrag der Tauperiode mehr."""
    d["entries"] = [e for e in d["entries"]
                    if not e["code"].startswith("tauperiode")]


def main() -> int:
    print("--- Gegenrichtung zuerst: unsabotiert muss alles gruen sein ------")

    def basis(repo: Path):
        rc, aus = lauf(repo)
        melde("sauberes Wegwerf-Repo mit synthetischen Werten", rc == 0,
              f"rc={rc}" + ("" if rc == 0 else f" | {aus.strip()[:220]}"))
    mit_repo(basis)

    def ohne_overlay(repo: Path):
        for p in (repo / "catalog" / "values").glob("*.json"):
            p.unlink()
        rc, aus = lauf(repo, "ohne-overlay")
        melde("fehlendes Overlay bleibt DEFEKT, wird nicht zur Luecke", rc == 0,
              f"rc={rc}" + ("" if rc == 0 else f" | {aus.strip()[:220]}"))
    mit_repo(ohne_overlay)

    print()
    print("--- Der Rueckfall darf nicht zurueckkehren ------------------------")

    sabotage_code(
        "S1 Rueckfall auf den allgemeinsten Eintrag wieder eingebaut",
        "        if not passend:\n"
        "            wahl.ohne_treffer.append(art)\n"
        "            continue\n",
        "        if not passend:\n"
        "            wahl.ohne_treffer.append(art)\n"
        "            setattr(wahl, art,\n"
        "                    min(kandidaten, key=lambda r: (r.spezifitaet, r.code)))\n"
        "            continue\n",
        "LUECKE_NICHT_GEMELDET")

    # Der halbe Rueckfall ist der gefaehrlichere: eine der beiden Perioden wird
    # weiterhin geraten, die Meldung sagt aber immer noch "Katalogluecke". Nur
    # die Liste der fehlenden Perioden verraet ihn — deshalb wird sie geprueft
    # und nicht bloss das Vorhandensein des Codes.
    sabotage_code(
        "S1b halber Rueckfall: nur die Verdunstungsperiode wird geraten",
        "        if not passend:\n"
        "            wahl.ohne_treffer.append(art)\n"
        "            continue\n",
        "        if not passend:\n"
        "            wahl.ohne_treffer.append(art)\n"
        "            if art == 'verdunstungsperiode':\n"
        "                setattr(wahl, art,\n"
        "                        min(kandidaten, key=lambda r: (r.spezifitaet, r.code)))\n"
        "            continue\n",
        "LUECKE_OHNE_PERIODENANGABE")

    print()
    print("--- Luecke, Ausschluss und Defekt muessen getrennt bleiben --------")

    sabotage_code(
        "S2 Luecke als Normausschluss ausgegeben",
        '        erg.katalogluecke_code = "keine_randbedingungen"',
        '        erg.nicht_anwendbar_code = "keine_randbedingungen"\n'
        '        erg.katalogluecke_code = "keine_randbedingungen"',
        "LUECKE_ALS_AUSSCHLUSS_AUSGEGEBEN")

    sabotage_code(
        "S3 Luecke wieder in den Fehlerpfad geworfen",
        "    if fehlt:\n        erg.katalogluecke_code",
        '    if fehlt:\n        erg.fehler.append("Periode fehlt")\n'
        "        erg.katalogluecke_code",
        "LUECKE_ALS_FEHLER_AUSGEGEBEN")

    # Gegenprobe zuerst: ein Katalog ohne Tauperioden-Eintrag ist DEFEKT und
    # muss unsabotiert als Fehler durchkommen.
    kombi("S3b Gegenprobe: Katalog ohne Tauperiode meldet einen Fehler",
          ohne_tauperiode, "kein-eintrag", erwarte_rot=False)
    kombi("S3b Katalogdefekt als Luecke ausgegeben (statt als Fehler)",
          ohne_tauperiode, "kein-eintrag",
          code=("    defekt = [art for art in fehlt if art in wahl.ohne_eintraege]",
                "    defekt = []"),
          marke="DEFEKT_ALS_LUECKE_AUSGEGEBEN")

    sabotage_code(
        "S4 nachweis_erfuellt uebersieht die Luecke (liefert ein Urteil)",
        "        if (self.fehler or self.nicht_anwendbar_code is not None\n"
        "                or self.katalogluecke_code is not None):",
        "        if (self.fehler or self.nicht_anwendbar_code is not None):",
        "LUECKE_LIEFERT_TROTZDEM_EINE_ZAHL")

    print()
    print("--- Die Befunde am Katalog muessen stehen bleiben -----------------")

    def s_decke_entfernt(d):
        for f in d["method_scope"]["explicitly_in_scope"]:
            if f["code"] == "decke_gegen_aussenluft":
                f["code"] = "entfernt"
    sabotage_katalog("S5 Befund decke_gegen_aussenluft aus dem Katalog entfernt",
                     s_decke_entfernt, "DECKE_BEFUND_NICHT_IM_KATALOG")

    def s_widerspruch(d):
        d["method_scope"]["not_applicable"].insert(0, {
            "code": "SABOTAGE", "name_de": "Sabotage", "norm_cell": "5.2.1",
            "applies_to_element_type": ["floor"],
            "applies_to_adjacency": ["exterior"]})
    sabotage_katalog("S6 floor/exterior zugleich drin und draussen",
                     s_widerspruch, "METHOD_SCOPE_WIDERSPRUCH")

    def s_dachdecke_gefiltert(d):
        for f in d["method_scope"]["not_applicable"]:
            if f["code"] == "zu_unbeheizten_nebenraeumen_und_kellern":
                f["applies_to_adjacency"].append("attic_uninsulated")
    sabotage_katalog("S7 Decke unter nicht ausgebautem Dachraum weggefiltert",
                     s_dachdecke_gefiltert, "TREFFER_VERSCHLUCKT_DACHDECKE")

    def s_low_heated_gefiltert(d):
        for f in d["method_scope"]["not_applicable"]:
            if f["code"] == "zu_unbeheizten_nebenraeumen_und_kellern":
                f["applies_to_adjacency"].append("low_heated")
    sabotage_katalog("S8 niedrig beheizter Raum wieder ausgeschlossen",
                     s_low_heated_gefiltert, "LUECKE_NICHT_GEMELDET")

    print()
    print("--- DIE WICHTIGSTE RICHTUNG: der Waechter darf nicht nur nicken ---")
    # Ein Waechter, der nur bestaetigt, ist teurer als keiner. Faellt er hier
    # nicht, wuerde er auch gruen bleiben, wenn die Auswahl ueberhaupt nichts
    # mehr findet — und dann meldet jedes Bauteil brav "Katalogluecke".
    sabotage_code(
        "S9 Auswahl liefert nie einen Treffer (alles wird zur Luecke)",
        "        passend = [r for r in kandidaten",
        "        passend = []\n        _ = [r for r in kandidaten",
        "TREFFER_VERSCHLUCKT_AUSSENWAND")

    sabotage_code(
        "S9b passt() sagt immer ja (alles wird zum Treffer)",
        "            if erlaubt and wert is not None and wert not in erlaubt:\n"
        "                return False",
        "            if False:\n                return False",
        "LUECKE_NICHT_GEMELDET")

    print()
    print(f"{'ALLE SABOTAGEN HABEN GEGRIFFEN' if fehler == 0 else str(fehler) + ' SABOTAGE(N) UNENTDECKT'}")
    return 1 if fehler else 0


if __name__ == "__main__":
    raise SystemExit(main())
