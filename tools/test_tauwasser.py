#!/usr/bin/env python3
"""
test_tauwasser.py — Tests fuer den Tauwassernachweis nach DIN 4108-3.

Der Kern ist das Beispiel aus Anhang B der Norm: ein realer Aufbau mit zwei
Tauebenen, dessen Zwischen- und Endergebnisse in der Norm abgedruckt sind. Ein
Rechenkern, der dieses Beispiel nicht trifft, ist nicht einsatzfaehig — egal wie
gruen alle Einzeltests sind.

Die uebrigen Sollwerte sind so gewaehlt, dass sie sich auf Papier nachrechnen
lassen. Ein Test, dessen Erwartungswert aus demselben Code stammt, den er
prueft, testet nichts.

Aufruf:
    python3 tools/test_tauwasser.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tauwasser import (  # noqa: E402
    Randbedingungen,
    _method_scope,
    baue_feld,
    berechne,
    klassifiziere,
    lade_randbedingungen,
    nicht_anwendbar,
    periodenwahl,
    saettigungsdampfdruck,
    taupunkttemperatur,
    tauebenen,
    waehle_perioden,
)

# --- Anhang B: Aussenwand, Schichten von INNEN nach AUSSEN -----------------
# (Dicke [m], mu [-], lambda [W/(mK)])
#   1 Gipskarton     0,0125 /   8 / 0,210
#   2 Daemmstoff     0,0800 /   2 / 0,040
#   3 Vollziegel     0,3000 /  10 / 0,790
#   4 EPS            0,0600 /  25 / 0,035
#   5 Kunstharzputz  0,0080 / 150 / 1,000
ANHANG_B = [
    {"name": "Gipskarton", "thickness_m": 0.0125, "mu": 8, "lambda": 0.210},
    {"name": "Daemmstoff", "thickness_m": 0.0800, "mu": 2, "lambda": 0.040},
    {"name": "Vollziegel", "thickness_m": 0.3000, "mu": 10, "lambda": 0.790},
    {"name": "EPS", "thickness_m": 0.0600, "mu": 25, "lambda": 0.035},
    {"name": "Kunstharzputz", "thickness_m": 0.0080, "mu": 150, "lambda": 1.000},
]

class _FesteDruecke(Randbedingungen):
    """
    Randbedingung mit direkt vorgegebenem p_i/p_e.

    Anhang B nennt p_i = 1168 Pa und p_e = 321 Pa, nicht die relativen Feuchten.
    Statt phi rueckzurechnen (und dabei eine Rundung einzuschleppen, die das
    Beispiel nicht hat) werden die Druecke hier direkt gesetzt.
    """
    def __init__(self, p_i: float, p_e: float, **kwargs):
        super().__init__(**kwargs)
        self._p_i, self._p_e = p_i, p_e

    @property
    def p_i(self) -> float:
        return self._p_i

    @property
    def p_e(self) -> float:
        return self._p_e


# Randbedingungen des Beispiels. Bewusst explizit im Test und nicht aus dem
# Katalog gezogen: der Test soll den RECHENKERN pruefen, nicht das Overlay.
# Dass dieselben Werte auch im Overlay stehen, prueft Block 12.
RB_TAU_B = _FesteDruecke(1168.0, 321.0, code="anhang_b_tau", theta_i=20.0,
                         phi_i=0.5, theta_e=-5.0, phi_e=0.8, duration_days=90,
                         rsi=0.25, rse=0.04)
# Verdunstungsperiode nach Tabelle A.3 UND Anhang B, B.4.3: die Norm gibt hier
# keine Temperatur und keine relative Feuchte mehr vor (Fussnote a der Tabelle),
# sondern nur gerundete Teildruecke — p_i = p_e = 1200 Pa — und dazu den
# Saettigungsdampfdruck IM TAUWASSERBEREICH, 1700 Pa fuer die Aussenwand.
# theta/phi bleiben stehen, weil der Temperaturverlauf im Bauteil aus ihnen
# folgt (gleiche Temperatur innen wie aussen, also kein Gefaelle) — fuer die
# Druecke sind sie seit der Ausgabe 2018-10 nicht mehr massgeblich.
RB_VERD_B = Randbedingungen(code="anhang_b_verdunstung", theta_i=12.0, phi_i=0.70,
                            theta_e=12.0, phi_e=0.70, duration_days=90,
                            rsi=0.25, rse=0.04,
                            p_i_pa=1200.0, p_e_pa=1200.0,
                            p_sat_condensation_zone_pa=1700.0)


def nah(a, b, toleranz: float = 0.001) -> bool:
    return a is not None and abs(a - b) < toleranz


def relativ_nah(a, b, prozent: float = 1.0) -> bool:
    return a is not None and abs(a - b) <= abs(b) * prozent / 100.0


def main() -> int:
    fehler = 0

    def pruefe(name: str, bedingung: bool, detail: str = "") -> None:
        nonlocal fehler
        fehler += 0 if bedingung else 1
        print(f"{name:58} {'PASS' if bedingung else 'FAIL'}  {detail}")

    # --- 1. Saettigungsdampfdruck C.15/C.16 --------------------------------
    # 610,5 * exp(17,269*20/(237,3+20)) = 610,5 * exp(1,342325) = 2336,95 Pa.
    # Bewusst NICHT 2339 Pa: das ist der Wert der Magnus-Formel mit anderen
    # Beiwerten, der in vielen Tabellenwerken steht. Gerechnet wird, was C.15
    # vorgibt — sonst passt das Ergebnis nicht mehr zum Rest der Norm.
    pruefe("p_sat(20) = 2336,95 Pa (C.15)",
           nah(saettigungsdampfdruck(20.0), 2336.95, 0.05),
           f"{saettigungsdampfdruck(20.0):.2f}")
    # 610,5 * exp(21,875*(-5)/(265,5-5)) = 610,5 * exp(-0,419865) = 401,18 Pa.
    # Gegenprobe zu Anhang B: 0,80 * 401,18 = 320,9 Pa, dort mit 321 Pa
    # angegeben.
    pruefe("p_sat(-5) = 401,18 Pa (C.16)",
           nah(saettigungsdampfdruck(-5.0), 401.18, 0.05),
           f"{saettigungsdampfdruck(-5.0):.2f}")
    pruefe("p_sat(0) stetig", nah(saettigungsdampfdruck(0.0), 610.5, 0.001),
           f"{saettigungsdampfdruck(0.0):.2f}")

    # --- 2. Taupunkt ist die exakte Umkehrung ------------------------------
    # Mit dem gedruckten Beiwert 265,6 in C.18 waere dieser Test bei -15 Grad C
    # um rund 0,006 K daneben. Implementiert ist 265,5 (siehe Modul-Kommentar).
    schlimmster = max(abs(taupunkttemperatur(saettigungsdampfdruck(t)) - t)
                      for t in (-15.0, -5.0, -0.1, 0.0, 5.0, 12.0, 20.0, 30.0))
    pruefe("Taupunkt invertiert p_sat exakt (C.17/C.18)", schlimmster < 1e-9,
           f"groesste Abweichung {schlimmster:.2e} K")
    pruefe("Taupunkt(1168 Pa) = 9,26 Grad C",
           nah(taupunkttemperatur(1168.0), 9.26, 0.01),
           f"{taupunkttemperatur(1168.0):.3f}")

    # --- 3. Anhang B: Feld ------------------------------------------------
    # R = 0,059524 + 2,000000 + 0,379747 + 1,714286 + 0,008000 = 4,161557
    # R_T = 0,25 + 4,161557 + 0,04 = 4,451557 -> gerundet 4,452
    # s_d = 0,1 + 0,16 + 3,0 + 1,5 + 1,2 = 5,96
    # U = 1/4,451557 = 0,2246 -> gerundet 0,22
    feld, feld_fehler = baue_feld(ANHANG_B, {}, RB_TAU_B)
    pruefe("Anhang B: Feld rechenbar", not feld_fehler, str(feld_fehler))
    pruefe("Anhang B: R_T = 4,452 (m2K)/W", nah(feld.r_total, 4.452, 0.001),
           f"{feld.r_total:.4f}")
    pruefe("Anhang B: Summe s_d = 5,96 m", nah(feld.sd_total, 5.96, 0.001),
           f"{feld.sd_total:.3f}")
    pruefe("Anhang B: U = 0,22 W/(m2K)", nah(round(1 / feld.r_total, 2), 0.22),
           f"{1 / feld.r_total:.4f}")

    # Temperaturverteilung C.4: q = 25 / 4,451557 = 5,6160 W/m2
    #   theta_si = 20 - 5,6160*0,25          = 18,596
    #   nach Schicht 2 (s_d = 0,26): 20 - 5,6160*2,309524 = 7,030
    #   nach Schicht 4 (s_d = 4,76): 20 - 5,6160*4,403557 = -4,730
    pruefe("Anhang B: theta_si = 18,60 Grad C", nah(feld.theta[0], 18.596, 0.01),
           f"{feld.theta[0]:.3f}")
    pruefe("Anhang B: theta bei s_d 0,26 = 7,03 Grad C",
           nah(feld.theta[2], 7.030, 0.01), f"{feld.theta[2]:.3f}")
    pruefe("Anhang B: theta bei s_d 4,76 = -4,73 Grad C",
           nah(feld.theta[4], -4.730, 0.01), f"{feld.theta[4]:.3f}")

    # --- 4. Anhang B: Glaser-Konstruktion ---------------------------------
    ebenen = tauebenen(feld)
    fall, ebenen = klassifiziere(ebenen)
    pruefe("Anhang B: Fall c (zwei getrennte Tauebenen)", fall == "c",
           f"{fall}, Knoten {ebenen}")
    pruefe("Anhang B: Tauebenen bei s_d 0,26 und 4,76",
           [round(feld.sd[i], 3) for i in ebenen] == [0.26, 4.76],
           str([feld.sd[i] for i in ebenen]))

    # --- 5. Anhang B: Massenbilanz (der Abnahmetest) ----------------------
    #
    # TOLERANZ 1 %, und woher die Abweichung kommt:
    #   Norm-Beispiel:  M_c1 = 0,783   M_c gesamt = 0,872 kg/m2
    #   dieses Modul:   M_c1 = 0,780   M_c gesamt = 0,869 kg/m2   (-0,3 %)
    #
    # Ursache ist p_c2, der Saettigungsdruck in der aeusseren Tauebene: das
    # gedruckte Beispiel rechnet mit 409 Pa, dieses Modul mit 410,5 Pa. Das
    # entspricht einem Temperaturunterschied von rund 0,04 K in dieser Ebene
    # (-4,730 gegen -4,775 Grad C) und ruehrt daher, dass das Normbeispiel die
    # Zwischenwerte der Temperatur- und Drucktabelle gerundet weiterverwendet,
    # waehrend hier durchgehend ungerundet gerechnet wird. Bemerkenswert: 409 Pa
    # ist exakt der Saettigungsdruck der AUSSENOBERFLAECHE (-4,775 Grad C) —
    # die gedruckte Tabelle fuehrt fuer die letzten beiden Knoten offenbar
    # denselben gerundeten Wert.
    #
    # Es wird bewusst NICHTS hingebogen, um 0,783 zu treffen: die Formeln stehen
    # so in A.5 bis A.9, und die Eingangswerte stehen so in Anhang B. Eine
    # Konstante, die die Differenz schliesst, waere eine Luege ueber die
    # Genauigkeit des Verfahrens.
    erg = berechne(ANHANG_B, materialien={}, rb_tau=RB_TAU_B,
                   rb_verdunstung=RB_VERD_B, element_type="wall",
                   adjacency_type="exterior")
    pruefe("Anhang B: Nachweis rechenbar", erg.ok, str(erg.fehler))
    pruefe("Anhang B: M_c1 = 0,783 kg/m2 (1 %)",
           relativ_nah(erg.m_c[0], 0.783, 1.0), f"{erg.m_c[0]:.4f}")
    pruefe("Anhang B: M_c gesamt = 0,872 kg/m2 (1 %)",
           relativ_nah(erg.m_c_gesamt, 0.872, 1.0), f"{erg.m_c_gesamt:.4f}")
    pruefe("Anhang B: M_c2 = M_c - M_c1",
           nah(erg.m_c[0] + erg.m_c[1], erg.m_c_gesamt, 1e-9),
           f"{erg.m_c[1]:.4f}")

    # --- 6. Anhang B: Verdunstungsperiode ---------------------------------
    # Randbedingungen woertlich aus B.4.3: p_i = p_e = 1200 Pa und p_sat in
    # BEIDEN Tauwasserebenen 1700 Pa (Aussenwand). Nicht aus theta/phi
    # zurueckgerechnet — die Ausgabe 2018-10 gibt fuer diese Periode gar keine
    # Temperatur mehr an.
    #   g_ev1 = 2e-10 * (1700-1200)/0,26  = 3,84615e-7 kg/(m2s)
    #   g_ev2 = 2e-10 * (1700-1200)/1,20  = 8,33333e-8 kg/(m2s)
    #   t_ev1 = 0,7797/3,84615e-7 = 2,0272e6 s = 23,5 d
    #   t_ev2 = 0,0889/8,33333e-8 = 1,0668e6 s = 12,3 d -> Ebene 2 zuerst trocken
    # Beide unter 90 d, also A.24 bis A.26. M_ev2 = M_c2 (mehr war nicht da).
    #   M_ev1 = g_ev1*t_ev2 + (g_ev1 + 2e-10*(1700-1200)/5,70)*(t_ev - t_ev2)
    #         = 0,4103 + (3,84615e-7 + 1,75439e-8)*6,7092e6
    #         = 0,4103 + 2,6982 = 3,109 kg/m2
    pruefe("Anhang B: M_ev2 = M_c2 (Ebene 2 trocknet vorzeitig aus, A.24)",
           nah(erg.m_ev[1], erg.m_c[1], 1e-9),
           f"M_ev2={erg.m_ev[1]:.4f} M_c2={erg.m_c[1]:.4f}")
    pruefe("Anhang B: M_ev1 = 3,109 kg/m2 (A.25)",
           relativ_nah(erg.m_ev[0], 3.109, 1.0), f"{erg.m_ev[0]:.4f}")
    pruefe("Anhang B: Tauwasser wird vollstaendig abgegeben (M_ev >= M_c)",
           erg.kriterium_verdunstung is True,
           f"M_ev={erg.m_ev_gesamt:.3f} >= M_c={erg.m_c_gesamt:.3f}")
    # Der Daemmstoff (mu 2, lambda 0,04) ist Mineralwolle, also nicht kapillar
    # wasseraufnahmefaehig — ohne w-Wert greift der strengere Grenzwert. 0,78
    # kg/m2 liegen darueber, das Massenkriterium ist verletzt. Der Aufbau ist
    # im Normbeispiel ein Rechenbeispiel, kein Musterbauteil.
    pruefe("Anhang B: Massenkriterium verletzt (M_c1 > 0,5 kg/m2)",
           erg.kriterium_masse is False, f"Grenzwerte {erg.grenzwerte}")
    pruefe("Anhang B: Gesamtnachweis damit nicht erfuellt",
           erg.nachweis_erfuellt is False, erg.bewertung)

    # --- 7. Fall b: eine Tauebene, von Hand nachgerechnet ------------------
    # Zwei Schichten, Grenze dazwischen ist die einzige Tauebene.
    #   1: d 0,02  mu 100  lambda 1,0  -> R 0,02   s_d 2,0
    #   2: d 0,20  mu 1    lambda 0,04 -> R 5,00   s_d 0,2
    # R_T = 0,25 + 5,02 + 0,04 = 5,31 ; q = 25/5,31 = 4,70810
    # theta an der Grenze = 20 - 4,70810*(0,25+0,02) = 18,7288 Grad C
    #   -> p_sat = 2160,0 Pa ... liegt weit ueber p_i, also KEIN Tauwasser.
    # Deshalb umgekehrt aufgebaut: Dampfbremse AUSSEN.
    #   1: d 0,20  mu 1    lambda 0,04 -> R 5,00   s_d 0,2
    #   2: d 0,02  mu 100  lambda 1,0  -> R 0,02   s_d 2,0
    # theta an der Grenze = 20 - 4,70810*(0,25+5,00) = -4,7175 Grad C
    #   p_sat = 610,5*exp(21,875*(-4,7175)/(265,5-4,7175)) = 410,9 Pa
    #   s_dc = 0,2 ; s_dT = 2,2
    #   g_c = 2e-10*[(1168-410,9)/0,2 - (410,9-321)/2,0]
    #       = 2e-10*[3785,5 - 44,95] = 7,4811e-7 kg/(m2s)
    #   M_c = 7,4811e-7 * 7,776e6 s = 5,817 kg/m2
    fall_b = [
        {"thickness_m": 0.20, "mu": 1, "lambda": 0.04, "capillary_active": False},
        {"thickness_m": 0.02, "mu": 100, "lambda": 1.0, "capillary_active": True},
    ]
    erg_b = berechne(fall_b, materialien={}, rb_tau=RB_TAU_B,
                     rb_verdunstung=RB_VERD_B)
    pruefe("Fall b: erkannt", erg_b.fall == "b", erg_b.fall)
    pruefe("Fall b: p_c = 410,9 Pa", nah(erg_b.p_c[0], 410.9, 0.5),
           f"{erg_b.p_c[0]:.2f}")
    pruefe("Fall b: M_c = 5,817 kg/m2 (A.3/A.4)",
           relativ_nah(erg_b.m_c_gesamt, 5.817, 0.5), f"{erg_b.m_c_gesamt:.4f}")
    # Verdunstung, A.12/A.13: p_c = 1700 (Tabelle A.3, Wand) ; p_i = p_e = 1200
    #   g_ev = 2e-10*[(1700-1200)/0,2 + (1700-1200)/2,0]
    #        = 2e-10*[2500 + 250] = 5,5000e-7
    #   M_ev = 5,5000e-7 * 7,776e6 = 4,277 kg/m2  -> kleiner als M_c
    pruefe("Fall b: M_ev = 4,277 kg/m2 (A.12/A.13, PLUS statt Minus)",
           relativ_nah(erg_b.m_ev_gesamt, 4.277, 0.5),
           f"{erg_b.m_ev_gesamt:.4f}")
    pruefe("Fall b: Verdunstungskriterium verletzt (M_ev < M_c)",
           erg_b.kriterium_verdunstung is False,
           f"{erg_b.m_ev_gesamt:.3f} < {erg_b.m_c_gesamt:.3f}")

    # --- 8. Kein Tauwasser: Dampfbremse innen ------------------------------
    innen_gebremst = [
        {"thickness_m": 0.02, "mu": 1000, "lambda": 1.0},
        {"thickness_m": 0.20, "mu": 1, "lambda": 0.04},
    ]
    erg_ok = berechne(innen_gebremst, materialien={}, rb_tau=RB_TAU_B,
                      rb_verdunstung=RB_VERD_B)
    pruefe("Dampfbremse innen: kein Tauwasser",
           erg_ok.fall == "keine_kondensation" and erg_ok.m_c_gesamt == 0.0,
           erg_ok.fall)
    pruefe("Dampfbremse innen: Nachweis erfuellt",
           erg_ok.nachweis_erfuellt is True, erg_ok.bewertung)

    # --- 9. Fall d: zusammenhaengender Tauwasserbereich --------------------
    # Ein Bereich entsteht, wenn ZWEI BENACHBARTE Knoten auf der unteren Huelle
    # liegen — dann folgt der Dampfdruckverlauf der Saettigungslinie ueber eine
    # ganze Schicht. Dafuer muss die mittlere Schicht flacher abfallen als die
    # innere und steiler als die aeussere (bezogen auf s_d).
    #   1 Daemmung  0,10 / mu 1  / lambda 0,04 -> R 2,50  s_d 0,10
    #   2 Daemmung  0,04 / mu 2  / lambda 0,04 -> R 1,00  s_d 0,08
    #   3 Ziegel    0,24 / mu 10 / lambda 0,80 -> R 0,30  s_d 2,40
    # R_T = 0,25 + 3,80 + 0,04 = 4,09 ; q = 25/4,09 = 6,11247 W/m2
    #   theta(s_d 0,10) = 20 - 6,11247*2,75 = 3,1907 -> p_sat = 767,70 Pa
    #   theta(s_d 0,18) = 20 - 6,11247*3,75 = -2,9218 -> p_sat = 478,60 Pa
    # A.10/A.11:
    #   g_c = 2e-10*[(1168-767,70)/0,10 - (478,60-321)/(2,58-0,18)]
    #       = 2e-10*[4003,0 - 65,67] = 7,8747e-7 kg/(m2s)
    #   M_c = 7,8747e-7 * 7,776e6 s = 6,123 kg/m2
    fall_d = [
        {"thickness_m": 0.10, "mu": 1, "lambda": 0.04},
        {"thickness_m": 0.04, "mu": 2, "lambda": 0.04},
        {"thickness_m": 0.24, "mu": 10, "lambda": 0.80},
    ]
    erg_d = berechne(fall_d, materialien={}, rb_tau=RB_TAU_B,
                     rb_verdunstung=RB_VERD_B)
    pruefe("Fall d: Bereich statt zwei Ebenen erkannt", erg_d.fall == "d",
           f"{erg_d.fall}, s_d {erg_d.ebenen_sd}")
    pruefe("Fall d: Bereichsraender s_d 0,10 und 0,18",
           [round(s, 3) for s in erg_d.ebenen_sd] == [0.10, 0.18],
           str(erg_d.ebenen_sd))
    pruefe("Fall d: M_c = 6,123 kg/m2 (A.10/A.11)",
           len(erg_d.m_c) == 1 and relativ_nah(erg_d.m_c_gesamt, 6.123, 0.5),
           f"M_c={erg_d.m_c_gesamt:.4f}")
    # A.27/A.28: die Masse sitzt rechnerisch in der Bereichsmitte
    # s_dcm = 0,10 + 0,5*(0,18-0,10) = 0,14. p_c = 1700 Pa nach Tabelle A.3,
    # p_i = p_e = 1200 Pa:
    #   g_ev = 2e-10*[(1700-1200)/0,14 + (1700-1200)/(2,58-0,14)]
    #        = 2e-10*[3571,43 + 204,92] = 7,55269e-7 kg/(m2s)
    #   M_ev = 7,55269e-7 * 7,776e6 s = 5,873 kg/m2
    pruefe("Fall d: M_ev = 5,873 kg/m2 (A.27/A.28)",
           len(erg_d.m_ev) == 1 and relativ_nah(erg_d.m_ev_gesamt, 5.873, 0.5),
           f"M_ev={erg_d.m_ev_gesamt:.4f}")

    # --- 10. Klassifizierung isoliert --------------------------------------
    pruefe("Klassifizierung: [] -> keine_kondensation",
           klassifiziere([]) == ("keine_kondensation", []))
    pruefe("Klassifizierung: [3] -> b", klassifiziere([3]) == ("b", [3]))
    pruefe("Klassifizierung: [2,5] -> c", klassifiziere([2, 5]) == ("c", [2, 5]))
    pruefe("Klassifizierung: [2,3] -> d (benachbart)",
           klassifiziere([2, 3]) == ("d", [2, 3]))
    pruefe("Klassifizierung: [2,3,4] -> d ueber den ganzen Lauf",
           klassifiziere([2, 3, 4]) == ("d", [2, 4]))
    pruefe("Klassifizierung: [1,3,6] -> nicht abgedeckt",
           klassifiziere([1, 3, 6])[0] == "nicht_abgedeckt")

    # --- 11. Fehlerfaelle melden statt still rechnen -----------------------
    erg_f = berechne([{"thickness_m": 0.2, "lambda": 0.04}], materialien={},
                     rb_tau=RB_TAU_B, rb_verdunstung=RB_VERD_B)
    pruefe("Schicht ohne mu -> Fehler statt Annahme",
           not erg_f.ok and any("mu" in f for f in erg_f.fehler),
           str(erg_f.fehler[:1]))

    # --- 12. Overlay: Randbedingungen kommen aus dem Katalog ---------------
    kw = lade_randbedingungen()
    pruefe("Katalog moisture_conditions vollstaendig geladen", kw.ok,
           str(kw.fehler[:1]))
    if kw.ok:
        tau = next(r for r in kw.perioden.values()
                   if r.code.startswith("tauperiode"))
        verd = next(r for r in kw.perioden.values()
                    if r.code.startswith("verdunstungsperiode"))
        # Gegenprobe zum Normbeispiel: p_i = 0,50*p_sat(20) = 1169,7 Pa und
        # p_e = 0,80*p_sat(-5) = 321,4 Pa. Anhang B nennt 1168 und 321 — die
        # Differenz von 1,7 Pa ist die Rundung der abgedruckten Tabellenwerte.
        pruefe("Overlay Tauperiode: p_i ~ 1168 Pa (0,5 %)",
               relativ_nah(tau.p_i, 1168.0, 0.5), f"{tau.p_i:.1f}")
        pruefe("Overlay Tauperiode: p_e ~ 321 Pa (0,5 %)",
               relativ_nah(tau.p_e, 321.0, 0.5), f"{tau.p_e:.1f}")
        pruefe("Overlay Verdunstung: kein Temperaturgefaelle (A.14-A.26)",
               verd.theta_i == verd.theta_e, f"{verd.theta_i}/{verd.theta_e}")
        pruefe("Overlay: delta_0 in der Groessenordnung 1e-10",
               kw.delta_0 is not None and 1e-10 <= kw.delta_0 <= 3e-10,
               str(kw.delta_0))
        # Anhang B mit den Katalog-Randbedingungen statt den gerundeten
        # Druecken: das Ergebnis darf sich nur im Promillebereich verschieben.
        erg_kat = berechne(ANHANG_B, materialien={}, element_type="wall",
                           adjacency_type="exterior")
        pruefe("Anhang B mit Katalog-Randbedingungen: M_c weiterhin ~0,87 (1 %)",
               relativ_nah(erg_kat.m_c_gesamt, 0.872, 1.0),
               f"{erg_kat.m_c_gesamt:.4f}")

    # --- 13. Massenkriterium folgt der Bauteilsituation --------------------
    erg_innen = berechne(fall_b, materialien={}, rb_tau=RB_TAU_B,
                         rb_verdunstung=RB_VERD_B, element_type="wall",
                         adjacency_type="same_zone")
    pruefe("Innenwand: Massenkriterium nach 5.2.2 nicht angewendet",
           erg_innen.kriterium_masse is None,
           str(erg_innen.kriterium_masse))

    # --- 14. Anwendungsgrenzen nach 5.2.1 ----------------------------------
    # 5.2.1 zaehlt auf, wofuer das Periodenbilanzverfahren NICHT anzuwenden ist,
    # darunter erdberuehrte Bauteile und Bauteile zu unbeheizten Nebenraeumen
    # sowie Kellern. Der Nachweis muss das als Festlegung melden, nicht als
    # fehlenden Katalogeintrag — und er darf in diesen Faellen keine Zahl
    # liefern, die wie ein Ergebnis aussieht.
    erg_boden = berechne(fall_b, materialien={}, element_type="slab_ground",
                         adjacency_type="ground_slab")
    pruefe("5.2.1: Bodenplatte gegen Erdreich -> normativ nicht vorgesehen",
           erg_boden.normativ_nicht_vorgesehen
           and erg_boden.nicht_anwendbar_code == "erdberuehrte_bauteile",
           str(erg_boden.nicht_anwendbar_code))
    pruefe("5.2.1: das ist kein Fehler, sondern eine Festlegung",
           erg_boden.ok and erg_boden.m_c_gesamt == 0.0
           and erg_boden.nachweis_erfuellt is None,
           f"ok={erg_boden.ok} M_c={erg_boden.m_c_gesamt}")
    pruefe("5.2.1: Begruendung nennt die Fundstelle",
           "5.2.1" in erg_boden.bewertung and "Anhang D" in erg_boden.bewertung,
           erg_boden.bewertung[:60])

    erg_kellerwand = berechne(fall_b, materialien={}, element_type="wall",
                              adjacency_type="ground_basement_heated")
    pruefe("5.2.1: Kelleraussenwand ebenfalls ausgeschlossen",
           erg_kellerwand.nicht_anwendbar_code == "erdberuehrte_bauteile",
           str(erg_kellerwand.nicht_anwendbar_code))
    erg_kellerdecke = berechne(fall_b, materialien={}, element_type="floor",
                               adjacency_type="unheated")
    pruefe("5.2.1: Decke zum unbeheizten Keller ausgeschlossen",
           erg_kellerdecke.nicht_anwendbar_code
           == "zu_unbeheizten_nebenraeumen_und_kellern",
           str(erg_kellerdecke.nicht_anwendbar_code))
    # Gegenprobe in der ANDEREN Richtung: die Decke unter einem nicht
    # ausgebauten Dachraum steht in Tabelle A.3 ausdruecklich drin und darf
    # NICHT mit "unbeheizter Nebenraum" weggefiltert werden. Ein Ausschluss-
    # Waechter, der nur in einer Richtung geprueft wird, filtert zu viel.
    erg_dachdecke = berechne(fall_b, materialien={}, element_type="ceiling",
                             adjacency_type="attic_uninsulated")
    pruefe("5.2.1 Gegenprobe: Decke unter nicht ausgebautem Dachraum bleibt drin",
           erg_dachdecke.nicht_anwendbar_code is None
           and erg_dachdecke.m_c_gesamt > 0.0,
           f"code={erg_dachdecke.nicht_anwendbar_code} M_c={erg_dachdecke.m_c_gesamt:.3f}")

    # Zweite Gegenprobe (19.09.2026): der niedrig beheizte Raum. 5.2.1 nennt
    # "unbeheizt, unter 20 Grad C GEKUEHLT" und "unbeheizte NEBENRAEUME sowie
    # Keller". Ein Raum mit 12 bis 19 Grad C (DIN V 18599-2 Tab. 5 Z. 4, z.B.
    # Treppenhaus) ist beheizt und wird nicht gekuehlt — keiner der beiden
    # Spiegelstriche trifft ihn. Er stand trotzdem im Filter und wurde
    # weggeschnitten.
    erg_low = berechne(fall_b, materialien={}, element_type="wall",
                       adjacency_type="low_heated")
    pruefe("5.2.1 Gegenprobe: niedrig beheizter Raum wird NICHT weggefiltert",
           erg_low.nicht_anwendbar_code is None
           and not erg_low.normativ_nicht_vorgesehen,
           f"code={erg_low.nicht_anwendbar_code}")

    # --- 14a. Katalogluecke gegen Normfestlegung (19.09.2026) -------------
    # Er trifft dabei keine eigene Zeile aus Tabelle A.3. Bis zum 19.09.2026
    # fiel die Auswahl dafuer still auf den allgemeinen Wand-Eintrag zurueck —
    # die Wand zum Treppenhaus wurde mit -5 Grad C Aussenklima gerechnet und das
    # Ergebnis sah aus wie ein Nachweis. Jetzt kommt ein BENANNTES Ergebnis.
    pruefe("Katalogluecke: keine Zahl, wo Tabelle A.3 schweigt",
           erg_low.katalog_ohne_randbedingungen
           and erg_low.katalogluecke_code == "keine_randbedingungen"
           and erg_low.m_c_gesamt == 0.0
           and erg_low.nachweis_erfuellt is None,
           f"code={erg_low.katalogluecke_code} M_c={erg_low.m_c_gesamt}")
    # Die entscheidende Eigenschaft: Luecke und Normausschluss sind
    # UNTERSCHEIDBAR. Waeren beide dasselbe Feld, ginge genau die Information
    # verloren, die man zum Schliessen der Luecke braucht.
    pruefe("Katalogluecke ist NICHT dasselbe wie normativ nicht vorgesehen",
           erg_low.katalog_ohne_randbedingungen
           and not erg_low.normativ_nicht_vorgesehen
           and erg_boden.normativ_nicht_vorgesehen
           and not erg_boden.katalog_ohne_randbedingungen,
           f"low={erg_low.katalogluecke_code}/{erg_low.nicht_anwendbar_code} "
           f"boden={erg_boden.katalogluecke_code}/"
           f"{erg_boden.nicht_anwendbar_code}")
    pruefe("Katalogluecke: kein Fehler, aber auch kein Nachweis",
           erg_low.ok and erg_low.nachweis_erfuellt is None,
           f"ok={erg_low.ok} nachweis={erg_low.nachweis_erfuellt}")
    pruefe("Katalogluecke: Klartext nennt Tabelle A.3 und benennt sie als Luecke",
           "Tabelle A.3" in erg_low.bewertung
           and "KATALOGLUECKE" in erg_low.bewertung
           and "5.2.1" in erg_low.bewertung,
           erg_low.bewertung[:80])
    pruefe("Katalogluecke: die fehlende Periode wird benannt",
           set(erg_low.katalogluecke_perioden)
           == {"tauperiode", "verdunstungsperiode"},
           str(erg_low.katalogluecke_perioden))
    # Gegenrichtung: die Auswahl selbst raet nicht mehr.
    if kw.ok:
        _, v_low = waehle_perioden(kw, "wall", "low_heated", None)
        pruefe("Auswahl ohne Treffer: None statt geratenem Eintrag",
               v_low is None, str(v_low))
        wahl_low = periodenwahl(kw, "wall", "low_heated", None)
        pruefe("Auswahl trennt Luecke ('kein Treffer') von Defekt "
               "('kein Eintrag')",
               set(wahl_low.ohne_treffer)
               == {"tauperiode", "verdunstungsperiode"}
               and wahl_low.ohne_eintraege == [],
               f"{wahl_low.ohne_treffer} / {wahl_low.ohne_eintraege}")
        # UND die Gegenprobe in der anderen Richtung: wo ein Eintrag passt,
        # wird weiter gerechnet. Ein Wegfall des Rueckfalls, der auch die
        # Treffer verschluckt, waere kein Fortschritt.
        wahl_wand = periodenwahl(kw, "wall", "exterior", None)
        codes = [r.code if r else None
                 for r in (wahl_wand.tauperiode, wahl_wand.verdunstungsperiode)]
        pruefe("Gegenprobe: Fall MIT Treffer waehlt weiterhin aus",
               wahl_wand.vollstaendig and wahl_wand.ohne_treffer == []
               and codes[0] == "tauperiode_standard", " / ".join(map(str, codes)))
    erg_wand_gegenprobe = berechne(fall_b, materialien={}, element_type="wall",
                                   adjacency_type="exterior")
    pruefe("Gegenprobe: Aussenwand rechnet weiterhin eine Zahl",
           not erg_wand_gegenprobe.katalog_ohne_randbedingungen
           and erg_wand_gegenprobe.m_c_gesamt > 0.0,
           f"M_c={erg_wand_gegenprobe.m_c_gesamt:.3f}")

    # Gegenrichtung zur Gegenprobe: floor_suspended BLEIBT ausgeschlossen. Die
    # Decke gegen einen beluefteten Kriechkeller ist ein Bauteil zu einem
    # unbeheizten Keller (Spiegelstrich 4) und wird von Tabelle A.3 nicht
    # genannt. Dass sie in surface_resistances unter exterior_downward liegt,
    # traegt fuer DIN 4108-3 nichts bei.
    erg_kriech = berechne(fall_b, materialien={}, element_type="floor",
                          adjacency_type="floor_suspended")
    pruefe("5.2.1: Decke gegen beluefteten Kriechkeller bleibt ausgeschlossen",
           erg_kriech.nicht_anwendbar_code
           == "zu_unbeheizten_nebenraeumen_und_kellern",
           str(erg_kriech.nicht_anwendbar_code))

    # --- 14c. Die auskragende Decke gegen Aussenluft (19.09.2026) ---------
    # Durchfahrt, Erker, ausgekragtes Geschoss — ein voellig normales Bauteil
    # (DIN V 18599-2 Tab. 5 Z. 1 fuehrt "Decke ueber Aussenluft" neben
    # Aussenwand, Fenster und Dach). 5.2.1 schliesst sie NICHT aus. Tabelle A.3
    # nennt sie aber auch nicht: die Wand-Zeile sagt "Waende", ihre
    # Decken-Haelfte sagt "unter nicht ausgebauten Dachraeumen". Beides muss im
    # Ergebnis sichtbar sein — sonst sieht die Luecke aus wie ein Verbot.
    erg_auskragend = berechne(fall_b, materialien={}, element_type="floor",
                              adjacency_type="exterior")
    pruefe("T-A.3: auskragende Decke gegen Aussenluft ist NICHT ausgeschlossen",
           erg_auskragend.nicht_anwendbar_code is None,
           str(erg_auskragend.nicht_anwendbar_code))
    pruefe("T-A.3: sie ist aber auch nicht abgedeckt -> benannte Luecke",
           erg_auskragend.katalogluecke_code == "keine_randbedingungen"
           and erg_auskragend.m_c_gesamt == 0.0,
           f"code={erg_auskragend.katalogluecke_code} "
           f"M_c={erg_auskragend.m_c_gesamt}")
    pruefe("T-A.3: sie landet NICHT mehr im Fehlerpfad",
           erg_auskragend.ok and erg_auskragend.fehler == [],
           str(erg_auskragend.fehler))
    # Der Befund steht im KATALOG, nicht nur im Testkommentar. Sonst ist er beim
    # naechsten Leser wieder eine offene Frage.
    bereich = _method_scope()
    im_geltungsbereich = {f.get("code")
                          for f in bereich.get("explicitly_in_scope", [])}
    pruefe("T-A.3: der Befund ist im Katalog festgeschrieben, nicht nur im Code",
           "decke_gegen_aussenluft" in im_geltungsbereich,
           str(sorted(im_geltungsbereich)))
    # Und die Gegenprobe, die den ganzen Block traegt: was in
    # explicitly_in_scope steht, darf nicht gleichzeitig ausgeschlossen sein.
    # Ein Katalog, der sich selbst widerspricht, ist schlimmer als einer, der
    # schweigt.
    widerspruch = []
    for fall in bereich.get("explicitly_in_scope", []):
        for et in (fall.get("applies_to_element_type") or [None]):
            for adj in (fall.get("applies_to_adjacency") or [None]):
                if nicht_anwendbar(et, adj) is not None:
                    widerspruch.append((fall.get("code"), et, adj))
    pruefe("method_scope: kein Fall steht zugleich drin und draussen",
           widerspruch == [], str(widerspruch))

    # --- 14b. Anwendungsgrenzen mit Schwellwert (5.2.1) -------------------
    # Zwei Spiegelstriche haengen an Zahlen statt an der Bauteilsituation:
    # die Hoehenlage und die Innendaemmung auf einschaligen Aussenwaenden.
    # Beide waren bis zum 19.09.2026 gar nicht modelliert — ausgerechnet der
    # zweite ist der haeufigste Anlass, ueberhaupt einen Glaser zu rechnen.
    hoch = berechne(fall_b, materialien={}, element_type="wall",
                    adjacency_type="exterior",
                    kontext={"site_altitude_m": 1200})
    pruefe("5.2.1 Schwellwert: Gebaeude in grosser Hoehe -> nicht anzuwenden",
           hoch.nicht_anwendbar_code == "hoehenlage",
           str(hoch.nicht_anwendbar_code))
    tief = berechne(fall_b, materialien={}, element_type="wall",
                    adjacency_type="exterior",
                    kontext={"site_altitude_m": 120})
    pruefe("5.2.1 Schwellwert Gegenprobe: Tieflage bleibt rechenbar",
           tief.nicht_anwendbar_code is None and tief.m_c_gesamt > 0.0,
           f"code={tief.nicht_anwendbar_code}")
    pruefe("5.2.1 Schwellwert: erledigter Fall erzeugt keine offene Frage",
           not any("hoehenlage" in o for o in tief.offene_anwendungsgrenzen),
           str(tief.offene_anwendungsgrenzen))

    # Innendaemmung: drei Teilbedingungen, davon eine bewusst nicht modelliert.
    voll = berechne(fall_b, materialien={}, element_type="wall",
                    adjacency_type="exterior",
                    kontext={"site_altitude_m": 120,
                             "interior_insulation_r": 1.4,
                             "wall_construction": "single_leaf",
                             "interior_insulation_hygric": "sorptive_capillary"})
    pruefe("5.2.1 Schwellwert: Innendaemmung ueber Grenzwert, einschalig, "
           "sorptiv -> nicht anzuwenden",
           voll.nicht_anwendbar_code == "innendaemmung_sorptiv_kapillar",
           str(voll.nicht_anwendbar_code))
    duenn = berechne(fall_b, materialien={}, element_type="wall",
                     adjacency_type="exterior",
                     kontext={"site_altitude_m": 120,
                              "interior_insulation_r": 0.4,
                              "wall_construction": "single_leaf",
                              "interior_insulation_hygric": "sorptive_capillary"})
    pruefe("5.2.1 Schwellwert Gegenprobe: unterhalb des R-Grenzwerts rechenbar",
           duenn.nicht_anwendbar_code is None, str(duenn.nicht_anwendbar_code))
    zweischalig = berechne(fall_b, materialien={}, element_type="wall",
                           adjacency_type="exterior",
                           kontext={"site_altitude_m": 120,
                                    "interior_insulation_r": 1.4,
                                    "wall_construction": "cavity",
                                    "interior_insulation_hygric":
                                        "sorptive_capillary"})
    pruefe("5.2.1 Schwellwert Gegenprobe: nicht einschalig -> kein Ausschluss",
           zweischalig.nicht_anwendbar_code is None,
           str(zweischalig.nicht_anwendbar_code))

    # DIE WICHTIGE RICHTUNG: fehlt die nicht modellierbare Angabe, darf weder
    # ausgeschlossen NOCH stillschweigend durchgewunken werden.
    offen = berechne(fall_b, materialien={}, element_type="wall",
                     adjacency_type="exterior",
                     kontext={"site_altitude_m": 120,
                              "interior_insulation_r": 1.4,
                              "wall_construction": "single_leaf"})
    pruefe("5.2.1 Schwellwert: unbekannte Sorptivitaet wird nicht geraten",
           offen.nicht_anwendbar_code is None, str(offen.nicht_anwendbar_code))
    pruefe("5.2.1 Schwellwert: die offene Frage wird benannt",
           any("innendaemmung_sorptiv_kapillar" in o
               and "interior_insulation_hygric" in o
               for o in offen.offene_anwendungsgrenzen),
           str(offen.offene_anwendungsgrenzen))
    # Und sie taucht NICHT bei jedem beliebigen Bauteil auf — sonst waere sie
    # Rauschen statt Hinweis.
    pruefe("5.2.1 Schwellwert: ohne Anlass keine offene Frage",
           erg_dachdecke.offene_anwendungsgrenzen == [],
           str(erg_dachdecke.offene_anwendungsgrenzen))

    # --- 15. Verdunstungsperiode: Wand gegen dunkles Dach ------------------
    # Tabelle A.3 fuehrt drei Zeilen zum Saettigungsdampfdruck im
    # Tauwasserbereich. Waende, Decken unter nicht ausgebauten Dachraeumen und
    # verschattete oder helle Daecher teilen sich eine Zeile; unverschattete
    # Daecher mit dunkler Deckung bekommen einen eigenen, hoeheren Wert.
    if kw.ok:
        _, v_wand = waehle_perioden(kw, "wall", "exterior", None)
        _, v_dach_hell = waehle_perioden(kw, "roof", "exterior",
                                         "shaded_or_light_covering")
        _, v_dach_dunkel = waehle_perioden(kw, "roof", "exterior",
                                           "unshaded_dark_covering",
                                           "habitable")
        pruefe("Tab. A.3: Wand bekommt die allgemeine Verdunstungsperiode",
               v_wand.code == "verdunstungsperiode_standard", v_wand.code)
        pruefe("Tab. A.3, 5.2.1: verschattetes/helles Dach rechnet wie die Wand",
               v_dach_hell.code == "verdunstungsperiode_standard",
               v_dach_hell.code)
        pruefe("Tab. A.3: unverschattetes dunkles Dach hat einen eigenen Eintrag",
               v_dach_dunkel.code
               == "verdunstungsperiode_dach_unverschattet_dunkel",
               v_dach_dunkel.code)
        pruefe("Tab. A.3: das dunkle Dach darf mehr abgeben (hoeherer p_sat)",
               v_dach_dunkel.p_sat_condensation_zone_pa
               > v_wand.p_sat_condensation_zone_pa,
               f"{v_dach_dunkel.p_sat_condensation_zone_pa} gegen "
               f"{v_wand.p_sat_condensation_zone_pa}")
        pruefe("Tab. A.3: Teildruecke innen und aussen sind gleich",
               nah(v_wand.p_i, v_wand.p_e, 1e-9), f"{v_wand.p_i}/{v_wand.p_e}")
        # Wirkung im Ergebnis: derselbe Aufbau, nur als dunkles Dach gerechnet,
        # gibt mehr ab. Ohne die Eintrags-Auswahl waere der Unterschied
        # unsichtbar gewesen.
        erg_wand = berechne(ANHANG_B, materialien={}, element_type="wall",
                            adjacency_type="exterior")
        erg_dach = berechne(ANHANG_B, materialien={}, element_type="roof",
                            adjacency_type="exterior",
                            roof_exposure="unshaded_dark_covering",
                            room_occupancy="habitable")
        pruefe("Dunkles Dach gibt mehr ab als dieselbe Wand",
               erg_dach.m_ev_gesamt > erg_wand.m_ev_gesamt,
               f"{erg_dach.m_ev_gesamt:.3f} gegen {erg_wand.m_ev_gesamt:.3f}")
        pruefe("Tauperiode bleibt davon unberuehrt",
               nah(erg_dach.m_c_gesamt, erg_wand.m_c_gesamt, 1e-9),
               f"{erg_dach.m_c_gesamt:.4f}")

        # --- 15b. Halbsatz "die Aufenthaltsraeume gegen Aussenluft
        # abschliessen" aus Tabelle A.3. Ohne ihn bekaeme ein dunkles Flachdach
        # ueber einem Lager den hoeheren Saettigungsdampfdruck und damit eine zu
        # grosse Verdunstungsmasse — der Nachweis bestuende zu leicht. Beide
        # Richtungen pruefen: der Rueckfall muss greifen, wenn die Nutzung
        # ausdruecklich KEIN Aufenthaltsraum ist UND wenn sie unbekannt ist.
        _, v_dach_lager = waehle_perioden(kw, "roof", "exterior",
                                          "unshaded_dark_covering",
                                          "non_habitable")
        pruefe("Tab. A.3: dunkles Dach ueber Nicht-Aufenthaltsraum faellt "
               "auf den Wand-Wert zurueck",
               v_dach_lager.code == "verdunstungsperiode_standard",
               v_dach_lager.code)
        _, v_dach_unbekannt = waehle_perioden(kw, "roof", "exterior",
                                              "unshaded_dark_covering", None)
        pruefe("Tab. A.3: unbekannte Nutzung -> sicherer Wert, nicht geraten",
               v_dach_unbekannt.code == "verdunstungsperiode_standard",
               v_dach_unbekannt.code)
        pruefe("Tab. A.3: der Rueckfall ist der NIEDRIGERE p_sat",
               v_dach_unbekannt.p_sat_condensation_zone_pa
               < v_dach_dunkel.p_sat_condensation_zone_pa,
               f"{v_dach_unbekannt.p_sat_condensation_zone_pa} gegen "
               f"{v_dach_dunkel.p_sat_condensation_zone_pa}")

    print()
    print(f"{'ALLE TESTS BESTANDEN' if fehler == 0 else str(fehler) + ' TEST(S) FEHLGESCHLAGEN'}")
    return 1 if fehler else 0


if __name__ == "__main__":
    raise SystemExit(main())
