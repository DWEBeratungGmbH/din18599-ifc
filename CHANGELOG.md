# Changelog

Alle wichtigen Änderungen an diesem Projekt werden in dieser Datei dokumentiert.

Das Format basiert auf [Keep a Changelog](https://keepachangelog.com/de/1.0.0/),
und dieses Projekt folgt [Semantic Versioning](https://semver.org/lang/de/).

---

## [Unreleased] - Schema v4.0 (.dwe-Container)

### Added

- **Prosa-Richtung im Rechtsschutz-Waechter (19.09.2026)** —
  `check-catalog-structure.py` sah bisher nur Zahlen in Zahlenfeldern. Ein
  Normwert in einem `note_de`, `name_de` oder `description` ging still durch,
  und genau so stand der tabellierte Saettigungsdampfdruck der
  Verdunstungsperiode ausgeschrieben im Fliesstext von `moisture_conditions` —
  ein DIN-Tabellenwert in einer Datei unter Apache 2.0. Die Stelle ist
  umformuliert (jetzt "die erste der drei Zeilen … die mit dem NIEDRIGEREN
  Wert"), und der Waechter kennt die Richtung. **Trennung ueber die EINHEIT,
  nicht ueber die Zahl:** ein Normwert ist eine physikalische Groesse und
  traegt eine Einheit; Abschnitte, Tabellen, Zeilen, Normausgaben,
  Katalogversionen, Datumsangaben und Zaehlungen tragen nie eine. Gemessen am
  Ist-Bestand trifft die Regel acht Stellen im gesamten oeffentlichen Katalog
  und keine einzige Abschnitts-, Jahres- oder Tabellennummer. Die sieben
  legitimen stehen mit Begruendung in `PROSA_AUSNAHMEN` — eine Ausnahme ohne
  Grund ist ein Fehler, und eine, die nichts mehr trifft, ebenfalls (sonst
  deckt sie nach einer Umformulierung lautlos etwas anderes; genau das ist beim
  Bau zweimal sofort passiert). Neu `--prosa` zum Anzeigen der Kandidaten.
  Sechs neue Sabotagen in `test-catalog-guards.py`, darunter die
  Fehlalarm-Richtung.

- **`scripts/test-tauwasser-guards.py` — Selbsttest der Unterscheidung
  (19.09.2026)** — nagelt fest, dass Katalogluecke, Normausschluss und
  Katalogdefekt drei getrennte Zustaende bleiben. Prueft KEINE Zahlen (das tut
  `test_tauwasser.py` am Normbeispiel aus Anhang B), sondern die
  Fallunterscheidung — und ist deshalb wertfrei formulierbar: Wegwerf-Repo mit
  synthetischen Overlays, laeuft ohne Normlizenz in der oeffentlichen CI. 14
  Pruefungen, darunter zwei Gegenproben und zwei Fehlalarm-Sabotagen (Auswahl
  findet nie einen Treffer / `passt()` sagt immer ja). Beide CI-Selbsttests
  haengen jetzt im Workflow `catalog-guard.yml`.

- **Benannte Katalogluecke statt geratener Randbedingungen (19.09.2026)** —
  `tools/tauwasser.py` unterscheidet jetzt DREI Nicht-Ergebnisse statt zwei:
  `Ergebnis.fehler` (etwas ist kaputt), der neue
  `Ergebnis.katalogluecke_code` (die Norm laesst das Verfahren zu, Tabelle A.3
  fuehrt fuer diese Bauteilsituation aber keine Zeile) und das bestehende
  `Ergebnis.nicht_anwendbar_code` (die Norm schliesst das Verfahren nach 5.2.1
  aus). Neu dazu `Ergebnis.katalog_ohne_randbedingungen`,
  `Ergebnis.katalogluecke_perioden`, die Auswahl-Begruendung
  `tauwasser.periodenwahl()` und `tauwasser.Periodenwahl` (`ohne_treffer`
  gegen `ohne_eintraege`). Die Trennung ist der Punkt: nur die mittlere Lage ist
  schliessbar, und wer sie mit dem Normausschluss zusammenwirft, verliert genau
  die Information, die man zum Schliessen braucht. Die CLI beschriftet beide
  Nicht-Ergebnisse ausdruecklich (`NICHT ANWENDBAR` gegen `KATALOGLUECKE`) und
  kennt neu `--room-occupancy` — ohne die Angabe war die Dach-Zeile mit dem
  hoeheren Saettigungsdampfdruck ueber die CLI gar nicht erreichbar.

- **Auskragende Decke gegen Aussenluft am Normtext geklaert (19.09.2026)** —
  Neuer Eintrag `decke_gegen_aussenluft` in
  `moisture_conditions.method_scope.explicitly_in_scope` (Katalog 1.2.0). Befund:
  DIN 4108-3:2018-10, 5.2.1 schliesst sie NICHT aus — keiner der neun
  Spiegelstriche trifft sie, und DIN V 18599-2 Tabelle 5 Zeile 1 fuehrt
  "Decke ueber Aussenluft" mit F_x = 1,0 neben Aussenwand, Fenster und Dach.
  Tabelle A.3 deckt sie aber auch nicht ab: die Zeile gilt woertlich fuer
  "Waende, die Aufenthaltsraeume gegen Aussenluft abschliessen; Decken unter
  nicht ausgebauten Dachraeumen". Sie den Waenden zuzuschlagen waere eine
  stille Annahme — 5.2.1 spricht die entsprechende Uebertragung fuer
  verschattete und helle Daecher ausdruecklich aus, und dass dieser Satz noetig
  war, ist der Beleg, dass sie nicht von selbst gilt. Deshalb als **benannte
  Luecke festgeschrieben** statt modelliert; ein Test haelt beide Richtungen
  fest (nicht ausgeschlossen UND nicht abgedeckt), ein zweiter, dass kein Fall
  gleichzeitig in `explicitly_in_scope` und in `not_applicable` steht.

- **Schwellwerte der Anwendungsgrenzen modelliert (19.09.2026)** — `method_scope`
  wertet jetzt die beiden Spiegelstriche aus DIN 4108-3:2018-10, 5.2.1 aus, die an
  einer Zahl haengen statt an der Bauteilsituation: die Hoehenlage des Gebaeudes und
  die Innendaemmung oberhalb eines Waermedurchlasswiderstands auf einschaligen
  Aussenwaenden. Die bisherige Begruendung, ein Schwellwert sei eine Normzahl und
  gehoere deshalb nicht in den Kern, trug nicht — JEDE andere Normzahl des Katalogs
  liegt bereits im Overlay. Neu ist deshalb `condition` (und
  `additional_conditions`) am Eintrag: Feldname, Vergleichsoperator, Einheit und
  Herkunft stehen oeffentlich im Kern, der Zahlenwert steht in
  `catalog/values/moisture_conditions.2018-10.values.json`. Besonders wichtig ist
  der zweite Fall: die innengedaemmte einschalige Aussenwand ist der haeufigste
  Anlass, ueberhaupt einen Glaser zu rechnen, und das Normbeispiel in Anhang B ist
  selbst eine. **Bewusst halb modelliert:** die Teilbedingung "ausgepraegte
  sorptive und kapillare Eigenschaften" ist in der Norm mit keinem Grenzwert
  hinterlegt und im Materialkatalog nicht gefuehrt; sie bleibt als benannte
  Aufrufer-Angabe stehen. Fehlt sie, meldet `Ergebnis.offene_anwendungsgrenzen`
  die offene Frage, statt sie in eine Richtung zu entscheiden.

- **Dritter Erdreich-Fall: Waermestrom nach oben (19.09.2026)** — DIN V 18599-2:2018-09,
  6.1.4.3 zaehlt fuer Bauteile an Erdreich oder Kellerraeume drei Uebergangswiderstaende
  auf (abwaerts, AUFWAERTS, vertikal), jeweils mit Rse = 0. Der Katalog fuehrte nur
  zwei; die erdueberschuettete Decke ueber einem beheizten Keller war gar nicht
  aufloesbar. Neuer Eintrag `ground_contact_upward` in `surface_resistances` (1.3.0).
  **Benannte Luecke auf der Fx-Seite:** Tabelle 6 Zeile 11 lautet "Waende und Boeden
  beheizter Kellerraeume gegen Erdreich" — Decken sind dort nicht genannt, und die
  Tabelle fuehrt fuer sie keine Zeile. Der Hinweis steht an
  `adjacency_types.ground_basement_heated` (1.1.0).

- **Zwei neue Katalog-Waechter plus Selbsttest (19.09.2026)** —
  `scripts/check-catalog-selection.py` verlangt von jedem Katalog mit
  `applies_to_*`-Abgrenzung einen `selection`-Block mit
  `strategy: most_specific` und spielt die Laufzeit-Auswahl fuer jede
  Wertekombination nach; zwei Eintraege, die gleich spezifisch passen, sind ein
  Katalogfehler und kein Sortierproblem. `scripts/check-catalog-overlay.py` prueft
  die Gegenrichtung zu `check-catalog-structure.py`: gleiche `catalog_version` in
  Kern und Overlay, jeder Kern-Platzhalter mit Overlay-Wert, kein Overlay-Eintrag
  ohne Kern-Gegenstueck. Fehlt das Overlay, wird der Katalog ausdruecklich
  uebersprungen statt still. `scripts/test-catalog-guards.py` sabotiert beide
  Waechter plus den bestehenden Strukturguard in einem Wegwerf-Repo mit
  synthetischen Overlays — elf Sabotagen, und zusaetzlich die Gegenrichtung
  (sauberer Baum gruen, fehlendes Overlay kein Fehlalarm). CI faehrt alle drei
  plus den Selbsttest, dazu erstmals die Entry-Schema-Validierung und die
  bisher fehlenden Testdateien `test_tauwasser`, `test_thermal_corrections`,
  `test_ventilated_air_layers`.

### Fixed

- **`waehle_perioden()` riet, wo sie nicht raten durfte (19.09.2026)** — fand
  die Auswahl keinen passenden Eintrag, nahm sie still den ALLGEMEINSTEN
  (`if not passend: return min(kandidaten, ...)`). Folge: eine Wand zum niedrig
  beheizten Treppenhaus wurde mit dem Aussenklima der Tauperiode gerechnet und
  lieferte eine Zahl, die wie ein Nachweis aussah. Der Rueckfall ist ersatzlos
  entfernt; an seine Stelle tritt die benannte Katalogluecke (siehe *Added*).
  Betroffen sind nicht nur die fuenf bekannten Faelle: nachgezaehlt am Katalog
  sind es **75 von 135** Kombinationen aus `element_type` und
  `adjacency_type` — 6 haben einen echten Treffer, 54 sind nach 5.2.1
  ausgeschlossen, der Rest lief bis heute in den Rueckfall. Darunter auch
  `column`, `beam` und `other` gegen jede Angrenzung, `slab_*` gegen
  Aussenluft und `floor`/`attic_uninsulated`. **Die DWEapp verweigert denselben
  Fall bereits mit Test und Bildschirmtext** — die Divergenz ist damit auf der
  Python-Seite aufgeloest, nicht auf der App-Seite.

- **`low_heated` war zu Unrecht ausgeschlossen (19.09.2026)** — der niedrig
  beheizte Raum stand in `method_scope.not_applicable` und wurde damit vom
  Tauwassernachweis weggefiltert. DIN 4108-3:2018-10, 5.2.1 traegt das nicht: die
  beiden in Frage kommenden Spiegelstriche nennen Raeume, die "unbeheizt, unter
  20 Grad C GEKUEHLT oder mit hoher Feuchtelast beaufschlagt" sind, und Bauteile zu
  "unbeheizten NEBENRAEUMEN sowie Kellern". Ein Raum mit 12 bis 19 Grad C
  (DIN V 18599-2 Tab. 5 Z. 4, z.B. Treppenhaus) ist beheizt und wird nicht gekuehlt;
  der eigene Katalog behandelt ihn ueber ein eigenes Fx ebenfalls als beheizt.
  `low_heated` ist entfernt und steht jetzt in der neuen Liste
  `method_scope.explicitly_in_scope` — mit der benannten Luecke, dass Tabelle A.3
  fuer ihn keine eigenen Klimarandbedingungen fuehrt (er trifft den allgemeinen
  Wand-Eintrag, das Massenkriterium nach 5.2.2 c) wird nicht angewendet).

- **Begruendung fuer `floor_suspended` und `attic_uninsulated` war inkonsistent
  (19.09.2026)** — `attic_uninsulated` blieb im Verfahren mit dem Argument, die
  Dachraumdecke liege "rechnerisch auf Aussenklima", waehrend `floor_suspended`
  ausgeschlossen war, obwohl es in `surface_resistances` als Aussenbauteil gefuehrt
  wird. Beides zusammen war eine Sonderloesung. Das Ergebnis bleibt, die
  Begruendung ist ersetzt: massgeblich ist NICHT die U-Wert-Randbedingung, sondern
  ob DIN 4108-3 den Fall benennt. Tabelle A.3 und 5.2.2 c) nennen "Decken unter
  nicht ausgebauten Dachraeumen" woertlich; die Decke gegen einen beluefteten
  Kriechkeller nennen sie nicht, und sie faellt unmittelbar unter Spiegelstrich 4.
  Fuer den Nachweis sind die Uebergangswiderstaende nach A.2.2 ohnehin in allen
  vier Faellen 0,25/0,04 — die ISO-6946-Zuordnung kann darueber gar nichts sagen.
  Der verbleibende Widerspruch in `surface_resistances` (floor_suspended mit
  Rse = 0,04 statt Rsi beidseitig nach 6.7.1 bzw. Rse = 0 nach 6.1.4.3) ist als
  offener Punkt am Eintrag vermerkt und bewusst NICHT geaendert: er verschoebe
  U-Werte im Bestand.

- **Reihenfolge-Abhaengigkeit der Periodenauswahl aufgeloest (19.09.2026)** — der
  Eintrag `verdunstungsperiode_dach_unverschattet_dunkel` stand bewusst HINTER dem
  allgemeinen, damit Konsumenten mit "erster Treffer gewinnt" den sicheren
  Wand-Wert treffen. Das schuetzt nicht, es zementiert: alphabetisch sortiert steht
  "dach" vor "standard", und derselbe Konsument springt still auf den guenstigeren
  Wert. Der Hinweis ist ersetzt durch einen maschinenlesbaren `selection`-Block
  (`strategy: most_specific`, `tie_breaker: none`), geprueft von
  `check-catalog-selection.py`. Auf der Python-Seite haengt nichts mehr an der
  Dateireihenfolge: `waehle_perioden()` faellt nicht mehr auf `kandidaten[0]`
  zurueck, sondern auf den ALLGEMEINSTEN Eintrag, und
  `waehle_uebergangswiderstaende()` nimmt nicht mehr `treffer[0]`.

- **Dach-Verdunstungsperiode war zu weit gefasst (19.09.2026)** — Tabelle A.3
  schraenkt die Zeile mit dem hoeheren Saettigungsdampfdruck ein auf
  "Unverschattete Daecher mit dunklen Deckungen/Abdichtungen, die AUFENTHALTSRAEUME
  gegen Aussenluft abschliessen". Der Halbsatz fehlte; ein dunkles Flachdach ueber
  einem Lager bekam den hoeheren Wert und damit eine zu grosse Verdunstungsmasse —
  in die unsichere Richtung. Neues Feld `applies_to_room_occupancy`
  (`habitable`/`non_habitable`). Gibt der Aufrufer die Nutzung nicht an, passt der
  Eintrag nicht und die Auswahl faellt auf den niedrigeren Wert zurueck.
  Gegenrichtung bewusst offen gelassen: die 1700-Pa-Zeile gilt woertlich ebenfalls
  nur fuer Waende vor Aufenthaltsraeumen, traegt aber KEINE Einschraenkung — sie ist
  der sichere Rueckfall, und die Ausweitung ueber den Wortlaut ist am Eintrag
  benannt.

- **`catalog_version` von Kern und Overlay war auseinandergelaufen (19.09.2026)** —
  Kern `moisture_conditions` 1.1.0 und `surface_resistances` 1.2.0 gegen Overlay
  1.0.0, `materials` gegen `catalog_version: null`. Die Overlays sind nachgezogen;
  `check-catalog-overlay.py` laesst es nicht wieder passieren. Neu ist dabei
  `values_overlay.optional_placeholders`: Platzhalter, die absichtlich leer bleiben
  (Fx bei `method: table`/`computed`, `mu_wet` ohne Wet-Cup-Wert), erklaeren sich
  im Katalog selbst statt in einer Ausnahmeliste im Waechter.

- **`check-catalog-structure.py` las Punktpfade nicht (19.09.2026)** — die
  Extra-Pruefung holte Felder mit `eintrag.get(feld)`; ein Pfad wie
  `condition.value` haette dort nie etwas gefunden und waere still gruen geblieben.
  Nachgewiesen: mit der alten Lesart bleibt der Guard gruen, obwohl der
  Hoehenlagen-Schwellwert im oeffentlichen Kern steht. Jetzt ueber `hole()`, und
  `scripts/test-catalog-guards.py` haelt die Sabotage fest.

- **Entry-Schema `adjacency_types` kannte `internal_unheated` nicht (19.09.2026)** —
  das `code`-Enum versicherte, "deckungsgleich mit dem adjacency_type-Enum im
  Sidecar-Schema" zu sein, kannte den Eintrag aber nicht, den der Katalog seit dem
  22.07.2026 fuehrt. Gefunden, als die Entry-Schemata erstmals gegen die echten
  Kataloge liefen — ein Schema, das nie gegen Daten laeuft, ist Dekoration.

- **`test_u_value.py` meldete eine feste Pruefungszahl (19.09.2026)** — `gesamt = 38`
  stand als Konstante im Code. Drei neue Pruefungen liefen, und die Schlusszeile
  meldete weiter "38/38". Eine Bilanz, die nicht zaehlt, kann auch nicht melden,
  dass ein ganzer Block ausgefallen ist. Wird jetzt mitgezaehlt.

- **Dach-Verdunstungsperiode (18.09.2026)** — Tabelle A.3 fuehrt fuer die
  Verdunstungsperiode drei Zeilen zum Saettigungsdampfdruck im Tauwasserbereich:
  Waende gegen Aussenluft und Decken unter nicht ausgebauten Dachraeumen teilen
  sich eine Zeile mit verschatteten oder hellen Daechern (5.2.1 sagt das
  ausdruecklich), unverschattete Daecher mit dunkler Deckung oder Abdichtung haben
  eine eigene. Im Katalog fehlte die dritte Zeile ganz. Neuer Eintrag
  `verdunstungsperiode_dach_unverschattet_dunkel` plus das optionale Feld
  `applies_to_roof_exposure`. Der neue Eintrag steht bewusst HINTER dem
  allgemeinen: Konsumenten, die schlicht die erste Verdunstungsperiode nehmen,
  treffen weiter den Wand-Fall statt still auf den guenstigeren Dachwert zu
  springen. `moisture_conditions` auf 1.1.0.

- **Anwendungsgrenzen des Periodenbilanzverfahrens (18.09.2026)** — neuer Block
  `method_scope` in `moisture_conditions`. DIN 4108-3:2018-10, 5.2.1 zaehlt auf,
  wofuer das Glaser-Verfahren NICHT anzuwenden ist, darunter erdberuehrte Bauteile
  und Bauteile zu unbeheizten Nebenraeumen sowie Kellern; 5.3.1 haelt zusaetzlich
  fest, dass es zur Beurteilung der Bauteile nach 5.3 nicht geeignet ist. Bisher
  hatte eine Bodenplatte im Katalog schlicht keine Nachweisperiode — eine Luecke,
  die wie ein Versehen aussah. Der Block macht daraus eine Aussage: Konsumenten
  koennen "normativ nicht vorgesehen" von "nicht gefunden" unterscheiden und auf
  Anhang D verweisen. Reine Struktur, keine Normzahlen; die Schwellwerte aus 5.2.1
  (Hoehenlage, R der Innendaemmung) bleiben bewusst unmodelliert.

- **ADR-032 Material-Varianten-Klassifikation (23.07.2026)** — der Material-Katalog
  bekommt vier additive, optionale Klassifikationsfelder: `family` (Picker-Leaf
  innerhalb der `category`, z. B. „Porenbeton"), `density_class` (Rohdichteklassen-
  Label, z. B. „RDK 0,50"), `mortar_type` (Enum `NM|LM21|LM36|DM`, nur Mauerwerk) und
  `lambda_class` (WLG-Stufe, z. B. „WLG 035"). Es sind gemeinfreie Struktur/Labels,
  keine geschützten Normwerte. Neu: Entry-Schema `schema/v4.0/catalogs/materials.schema.json`
  (materials war der einzige Katalog ohne eigenes Schema). `catalog/materials.json`
  auf 1.1.0 angehoben; alle 48 Materialien mit `family` getaggt, 2 Luftschichten
  bleiben ungetaggt (kein Material laut ADR-032). `density_class`/`lambda_class` nur
  wo aus dem Namen ableitbar (2 bzw. 9 Einträge), nie aus den Overlay-Werten;
  `mortar_type` auf dem mörtelagnostischen Bestand bewusst leer (Varianten-Matrix ist
  Content-Arbeit `energiekatalog`). λ/µ/ρ/c bleiben unberührt im privaten Overlay.
  Rückwärtskompatibel: bestehende Sidecars/Seeds brechen nicht.

### Fixed

- **Kellerwand gegen Erdreich rechnete zu guenstig (18.09.2026)** — der Eintrag
  `ground_contact` in `surface_resistances` trug `heat_flow: downward` (R_si 0,17),
  galt ueber `applies_to_element_type` aber auch fuer `wall`. Ein Eintrag bediente
  damit zwei Waermestromrichtungen. DIN EN ISO 6946:2018-03, 6.8 macht R_si
  ausschliesslich an der Richtung des Waermestroms fest (Tabelle 7: aufwaerts 0,10 /
  horizontal 0,13 / abwaerts 0,17); was aussen anschliesst, entscheidet nur ueber
  R_se. Eine erdberuehrte Wand hat horizontalen Waermestrom. Neuer Eintrag
  `ground_contact_wall` (horizontal, R_se = 0 nach Tabelle 7 ANMERKUNG 1);
  `ground_contact` bleibt fuer `floor`/`slab_ground`/`slab_basement`. Wirkung:
  R_T einer Kelleraussenwand sinkt um 0,04 (m2K)/W, der U-Wert steigt entsprechend —
  bei einer ungedaemmten Wand (R etwa 0,13) von 3,33 auf 3,84 W/(m2K).

- **Wand gegen Glasvorbau wurde als Aussenbauteil gerechnet (18.09.2026)** —
  `exterior_horizontal` fuehrte neben `exterior` auch `glass_single`,
  `glass_double` und `glass_triple`, ein Bauteil zur unbeheizten Glaszone bekam
  damit R_se = 0,04. DIN EN ISO 6946:2018-03, 6.7.1 sagt woertlich, dass fuer eine
  Komponente zwischen Innenraum und unbeheiztem Raum R_si auf BEIDEN Seiten gilt,
  und 6.10.3 ANMERKUNG 1 zaehlt Wintergaerten ausdruecklich zu den unbeheizten
  Raeumen; R_se = 0,04 ist nach Tabelle 7 ANMERKUNG 2 ohnehin fuer v = 4 m/s
  hergeleitet. Die Verglasungsstufe ist eine Eigenschaft der Pufferzone und wirkt
  ueber F_x (`adjacency_types`, DIN V 18599-2 Tabelle 5 Zeilen 5 bis 7), nicht ueber
  den Uebergangswiderstand. Die drei `glass_*`-Angrenzungen sind deshalb von
  `exterior_horizontal` nach `internal_horizontal`, `internal_upward` und
  `internal_downward` gewandert.

  `surface_resistances` geht mit beiden Korrekturen auf 1.2.0: zwei additive
  Schritte (neuer Eintrag, verschobene Zuordnung), kein entfernter oder
  umbenannter Code, also Minor und nicht Major.

- **Verdunstungsperiode rechnete mit Werten der Vorgaengerausgabe (18.09.2026)** —
  `moisture_conditions` beschrieb die Verdunstungsperiode ueber theta/phi
  (12 Grad C / 70 %, Form der Ausgabe DIN 4108-3:2001). Die Ausgabe 2018-10 gibt
  fuer diese Periode weder Temperatur noch relative Feuchte an (Tabelle A.3,
  Fussnote a), sondern gerundete Teildruecke — und dazu einen tabellierten
  Saettigungsdampfdruck im Tauwasserbereich. Die Rueckrechnung aus theta/phi trifft
  den Teildruck der Tabelle nicht. Neue, additive und optionale Felder `p_i_pa`,
  `p_e_pa` und `p_sat_condensation_zone_pa`; wo gesetzt, haben sie Vorrang.
  Gegenprobe ist das Normbeispiel selbst: B.4.3 und B.5.3 rechnen mit genau diesen
  Groessen. `tools/tauwasser.py` verwendet sie, das Ergebnis der Verdunstungs-
  periode steigt dadurch (Anhang-B-Beispiel: M_ev1 von 2,61 auf 3,11 kg/m2).

- **`output.base` als `required` markiert (23.07.2026)** — die `output`-Definition
  listete `base` explizit unter `properties` neben der `patternProperties`-Index-
  Signatur (`[k] -> output_snapshot`). Der Codegen (json2ts) erzeugte daraus ein
  optionales `base?` neben der Index-Signatur, was TypeScript im DWEapp-Konsumenten
  als TS2411 ablehnt (optionale benannte Property nicht der Index-Signatur zuweisbar).
  `base` ist der Ist-Zustands-Anker (Szenarien sind Deltas dagegen), also fachlich
  Pflicht; `output` selbst bleibt top-level optional. Löst den Typgenerator-Konflikt
  ohne Semantikverlust. Nötig für den DWEapp-Sidecar-v4.0-Flip (ADR-029).

### Security

- **`catalog/materials.json` entwertet (22.07.2026)** — 48 der 50 Einträge trugen
  Bemessungswerte aus DIN 4108-4 Tabelle 1 ff. (λ, μ, ρ, c) und standen im
  PUBLIC-Repo. Die frühere Einstufung als „Grenzfall, DIN 4108-4 abgeleitet"
  in `docs/v4/KATALOG_BESTANDSANALYSE.md` war falsch: es sind die Tabellenwerte
  selbst, referenziert als `DIN_4108-4_TAB_2` bis `TAB_8`.
  220 Zahlen wandern per `scripts/split-catalog-values.py` nach
  `catalog/values/materials.values.json` (gitignored). Struktur, Namen,
  Kategorien, Einheiten und `norm_ref` bleiben öffentlich.
- **Guard-Lücke geschlossen** — `materials.json` liegt in `catalog/` statt
  `catalog/core/` und nennt seine Liste `materials` statt `entries`; beide
  Prüfungen sahen die Datei deshalb nie. `check-catalog-structure.py` kennt
  jetzt `SONDERFAELLE` für Kataloge außerhalb von `core/`,
  `split-catalog-values.py` unterstützt abweichende Datei-, Listen- und
  Schlüsselnamen. Regressionstest: ein wieder eingetragener λ-Wert wird
  abgelehnt.
- **Hinweis zur Historie:** Die Git-Historie dieses öffentlichen Repos enthält
  die Werte weiterhin — Entfernen im HEAD genügt dafür nicht. Ob eine
  Historien-Bereinigung nötig ist, wird mit DIN Media bzw. anwaltlich geklärt.
  Gleiche Behandlung wie beim 605-KB-Befund.

### Added

- **`schema/v4.0/manifest.schema.json`** — Container-Manifest der `.dwe`-Datei (ZIP):
  Inhaltsverzeichnis, SHA256-Checksummen, GUID-Konsistenzprüfung IFC↔Sidecar,
  Validierungsgrad. Einzige Datei, die ein Konsument lesen muss, um zu entscheiden
  ob er den Container verarbeiten kann.
- **`schema/v4.0/sidecar.schema.json`** — Sidecar v4.0, Greenfield-Neuentwurf:
  - **`input.boundaries[]`** — Angrenzungsmatrix analog IfcRelSpaceBoundary 2nd Level.
    Wird extern berechnet und lebt im Sidecar; IFC-SpaceBoundaries sind Best-Effort
    und nie Rechengrundlage. Splits bei Raumwechsel, Wechsel der Angrenzungsart
    (Pflicht) und optional Materialwechsel. Geometrie als `z_range` oder `polygon`.
  - **`input.element_groups[]`** — Bauteilgruppen als berechnete Zwischenebene mit
    Koplanaritäts-Fingerprint im Projektsystem. DIN 18599 rechnet auf Gruppen-,
    Heizlast auf Boundary-Ebene. Fachdaten hängen an der Gruppe, nie an der Instanz.
  - **`rooms[].zone_memberships[]`** — Mehrfach-Zonenzugehörigkeit (thermal,
    dwelling_unit, ventilation, fire, acoustic) statt fester Einzel-Refs.
  - **`meta.norm_editions{}`** — Norm-Edition als projektweiter Default je Norm-Teil.
    Referenzen bleiben ohne Editions-Suffix stabil.
  - **`meta.catalogs[]`** + `catalog_ref`/`catalog_source` — reproduzierbare
    Katalogstände; ergänzt durch `zone.used_profile_values`-Snapshot.
  - **`meta.true_north_offset_deg`** + `azimuth_reference: "geographic"` — alle
    exportierten Azimute sind bereits geo-korrigiert, der Fingerprint bleibt im
    Projektsystem.
  - **`meta.ve_method`** — Ermittlungsmethode des beheizten Volumens ist immer zu
    dokumentieren; `room.volume_reported_m3` ist ausdrücklich nur Plausibilitätswert.
  - `adjacency_type`-Enum mit 15 Werten (Fx und Maßbezug im Katalog, nicht im Schema),
    `opening_type`-Enum mit 9 Werten, 5 Validierungsstufen `draft` … `calc_ready`.

- **`schema/v4.0/paths.json`** — generierte Pfad-Whitelist des Sidecars (615 Pfade,
  22 davon abgeleitet). Macht aus der Präfix-Konvention „abgeleitete Pfade nicht
  schreiben" eine prüfbare Liste. Zwei Konsumenten haben denselben Semantikbedarf —
  DWEapps `applyDotPath` und der Python-Export — deshalb liegt das Artefakt im
  Standard-Repo statt in einem der beiden. Erzeugt von `scripts/build-paths.py`,
  per `--check` in der CI verriegelt. Die Semantik kommt aus dem Schema
  (`readOnly`), nicht aus dem Generator.
- **`readOnly: true`** (Draft-07-Standardkeyword) auf `input.openings_index`,
  `element_groups[].aggregates` und `openings[].geg_reference_row`. Vererbt sich
  auf den Teilbaum und ist damit die Quelle für die `readonly`-Spalte in `paths.json`.

- **W1 — Hüllen- und Geometrie-Kennwerte** (Entscheidungen 22.07.2026):
  `building.airtightness` (n50/q50, Beiblatt 3 T.6.4.2), `building.thermal_mass`
  mit Zonen-Override `zone.thermal_mass` (T.6.6), `building.ground_geometry`
  (B'/P/Einbindetiefe, T.6.5.3/T.6.5.4) plus `boundaries[].ground` je Fläche, und
  `building.envelope_kpis` (H'T, mittlere U-Werte, Fensterflächenanteil) als
  `readOnly`. Der Klassen-Zahlenwert der Gebäudeschwere steht im Katalog, nicht
  im Schema — er ist editionsabhängig.
- **`adjacency_type: "internal_unheated"`** — Grenzfläche zwischen zwei unbeheizten
  Räumen innerhalb der Akte. Nie bilanzrelevant, wird für die vollständige
  Topologie-Dokumentation mitgeführt. Als **innere** Grenze mit
  `space_b_required: true` im Katalog, damit `BOUNDARY_SPACE_B_MISSING` greift.
- **`MEASUREMENT_CLEAR_RELEVANT`** — neue Validator-Warnung: Maßbezug
  `clear_structural` an einer Fläche mit `relevant_18599: true` sperrt
  `calc_ready`, weil die Hüllfläche dann zu klein gerechnet wäre.

### Changed

- **`measurement_reference` um `clear_structural` erweitert** — lichtes Rohbaumaß als
  Übergangszustand für Flächen, deren Umrechnung noch aussteht. Bewusst so benannt
  wie `opening.measurement_rule = "clear_structural"`: dieselbe Sache heißt an beiden
  Stellen gleich. Die Feldbeschreibung sagt jetzt „im Regelfall deterministisch aus
  `adjacency_type`" statt „deterministisch" — der neue Wert ist die dokumentierte
  Ausnahme und wird deshalb von `MEASUREMENT_REFERENCE_MISMATCH` ausgenommen.
- **`building.ngf_m2` / `ve_m3` / `envelope_area_m2`** — Beschreibungen geschärft.
  Sie lasen sich wie abgeleitete Größen („Summe der boundaries[]", „aggregiert aus
  rooms[]"), sind aber **deklarierte** Werte, die der Validator gegen die berechnete
  Summe hält (`ENVELOPE_AREA_MISMATCH`, `NGF_MISMATCH`, `VE_MISMATCH`). Als `readOnly`
  markiert verglichen sie sich gegen ihre eigene Quelle und die Stufe `balanced` wäre
  wertlos — der Unterschied zu `envelope_kpis` steht jetzt an beiden Feldern.
- **`fingerprint.tolerance.normal_decimals` → `angle_tolerance_deg`.** Rundungs-
  Dezimalen sind kein Toleranzmaß: gleich gerundete Werte trennen zwei Wände schon
  ab rund 0,3°, vereinigen aber nie zwei Wände über eine Rundungsgrenze hinweg. Die
  Regel war nicht transitiv und hatte bei `normal_x ≈ 0` einen Vorzeichen-Kipppunkt.
  Die Gruppierung vergleicht jetzt den Winkelabstand zum Gruppen-Repräsentanten;
  `normal_*`/`dist_m` werden in voller Rechenpräzision serialisiert. `tolerance` ist
  auf `additionalProperties: false` gesetzt — ein Sidecar mit `normal_decimals`
  fällt laut durch, statt lautlos den 1°-Default zu bekommen.
  Kein Versions-Bump: v4.0 ist unveröffentlicht, die Änderung fällt in 4.0.0.
- **`FINGERPRINT_COLLISION`** vergleicht Ebenen über den Winkelabstand statt über
  Gleichheit gerundeter Werte. Die Paar-Toleranz ist das Maximum beider Gruppen
  (sonst hängt der Befund von der Listenreihenfolge ab), `|n_a · n_b|` fängt den
  Kanonisierungs-Kipppunkt mit ab, und die Vorsortierung nach Bauteiltyp und
  `|dist|` hält den Aufwand bei vielen Gruppen im Rahmen. Sechs Grenzfälle sind
  in `tools/test_dwe_validate.py` abgesichert.
- **CI (`catalog-guard.yml`)** — der Schema-Check läuft nicht mehr über zwei hart
  verdrahtete Dateien, sondern über `schema/**/*.schema.json` plus die
  `v*-complete.json`. Bewusst kein `**/*.json`: unter `schema/` liegen auch reine
  Datendateien, bei denen `check_schema` vakuum „ok" sagt. Ergänzt um einen Guard
  auf `v3.0-complete.json` (DWEapp liest sie an vier Stellen) und `v3.1-complete.json`,
  sowie um eine Validierung von `catalog/core/*.json` gegen
  `catalog-envelope.schema.json` — das trifft die `catalog_version`-Falle am realen
  Objekt statt vakuum am Schema.

### Removed

- **Schema v3.2 verworfen.** Es war nie in einem Release dokumentiert und hatte zwei
  Defekte: `schema_info.url`-const und `version`-Pattern (`^3\.1\.\d+$`) wurden nie
  hochgezogen — das Schema lehnte seine eigene Version ab — und `step_refs[]` verwies
  auf `scenarios[].steps[].id`, was in keiner Version existierte. Beide v3.2-Felder
  (`funding_entry.step_refs[]`, `status_erweitert`) sind in v4.0 übernommen, `steps[]`
  dort erstmals als echte Struktur unter `scenarios[]` definiert.
- **v2.1 / v2.2 / v2.3** samt zugehörigen Migrations-Dokumenten nach
  `archive/schema-legacy/` verschoben.

### Notes

- v3.0 und v3.1 bleiben eingefroren in Betrieb, bis DWEapp auf v4.0 umgestellt ist.
  DWEapp generiert seine TS-Typen aus **v3.0** (`scripts/schema-check.mjs`) — diese
  Datei darf bis dahin nicht entfernt werden.
- v4.0 ist bewusst **kein** abwärtskompatibler Diff auf v3.x. Ein Migrationsskript ist
  keine Release-Pflicht; die Parser-Anpassung ist ein eigenes Arbeitspaket.
- Katalog-Format ist noch offen — siehe [docs/v4/KATALOG_BESTANDSANALYSE.md](docs/v4/KATALOG_BESTANDSANALYSE.md).

---

## [3.1.0] - 2026-04-13

### Added

#### Schema v3.1 (abwärtskompatibel zu v3.0)

- **`input.energy_certificate`** — Energieausweis-Daten (Typ `VERBRAUCH` oder `BEDARF`),
  alle Felder optional. `source` = `MANUAL_ENTRY | PDF_UPLOAD | NEXTCLOUD_LINK` für
  Audit-Trail (typischer Fall: Energieberater tippt Werte aus einem PDF ab).
- **`input.targets`** — freie Zielwerte (`FINAL_ENERGY_KWH_M2A`, `PRIMARY_ENERGY_KWH_M2A`,
  `CO2_KG_M2A`, `HEATING_ENERGY_KWH_M2A`, `OTHER`) mit Jahr und Source-Typ. Gedacht für
  den "nur IFC vorhanden"-Fall, wo noch keine Messwerte existieren.

### Changed

- `schema_info.$id` const + `version` pattern auf v3.1 hochgezogen.

### Migration

Siehe [schema/MIGRATION_v3.0_to_v3.1.md](schema/MIGRATION_v3.0_to_v3.1.md).
Jedes valide v3.0-Sidecar ist auch ein valides v3.1-Sidecar — keine Änderung an
bestehenden Dateien nötig.

---

## [3.0.0] - 2026-04-10

### 🏛️ Gebäudeakte-Release

**Additiv zu v2.3 — jedes valide v2.3-Sidecar ist auch ein valides v3.0-Sidecar.**
Erweitert das Schema um die für die energetische Gebäudeakte nötigen Sektionen
(Dokumente, Förderungen, Sanierungsfahrplan, SLA-Kontext).

### Added

#### Schema v3.0 — neue Top-Level-Sektionen

- **`documents[]`** — Pläne, Nachweise, Fotos, Rechnungen, Förderdokumente als
  Cloud-Links. Nutzt logische `storage_ref`-Pfade, die ein Storage-Resolver-Service
  auf Nextcloud, S3 o.ä. auflöst (Provider-Wechsel = nur Resolver-Config ändern).
- **`funding[]`** — Förderungen (BEG, KfW, BAFA) als Hybrid-Modell: technische
  Zuordnung im Sidecar + `erpnext_ref` zum ERPNext-Datensatz (Source of Truth für
  Finanzen) + `snapshot` mit letztem Sync-Stand (n8n-Workflow).
- **`roadmap`** — Sanierungsfahrplan mit priorisierten Schritten (`steps[]`), inkl.
  geplantem Jahr, Status, Priorität und geschätzten Kosten.
- **`sla_context`** — Brücke zur SLA-Sandbox: abgeleitete Parameter (BGF, WE, BT,
  Gebäudeart) und Mapping von Sidecar-Szenarien auf SLA-Szenarien + Maßnahmen.

#### Neue Definitions

`document`, `funding_entry`, `roadmap_step` — wiederverwendbare Strukturen für die
neuen Sektionen.

#### Datenbank (`database/schema.sql`)

- Statistik-Spalten auf `din18599.sidecars`: `document_count`, `funding_count`,
  `roadmap_step_count` (beim Import befüllt, vermeiden JSONB-Aggregation in Listen).
- Spiegelung der Stat-Felder in `din18599.v_projects_overview`.
- Helper-Funktionen für direkten Zugriff ohne Client-Side-JSONB-Logik:
  - `din18599.get_documents(sidecar_id)`
  - `din18599.get_funding(sidecar_id)`
  - `din18599.get_roadmap_steps(sidecar_id)`
  - `din18599.sum_approved_funding(sidecar_id)`

### Changed

- `schema_info.$id` auf `https://din18599-ifc.de/schema/v3.0/complete`,
  `version` pattern auf `^3\.0\.\d+$`.
- `database/schema.sql` Header auf v3.0, Kommentare aktualisiert.

### Migration

Siehe [schema/MIGRATION_v2.3_to_v3.0.md](schema/MIGRATION_v2.3_to_v3.0.md).

**Datenbank-Hinweis:** Bestehende Datenbanken benötigen ein Migrationsskript
(`ALTER TABLE` für die 3 neuen Statistik-Spalten + `CREATE FUNCTION` für die
Helper). `schema.sql` allein ist nur für frische Deployments autoritativ.

### Notes

- v2.1, v2.2 und v2.3 wurden zwischen v2.0 und v3.0 veröffentlicht, aber nicht im
  CHANGELOG dokumentiert. Siehe Git-History (`git log schema/`) für die Details.

---

## [2.0.0] - 2026-03-27

### 🎉 Major Release - Production Ready

**Vollständige Überarbeitung des Schemas und der Dokumentation**

### Added

#### Schema v2.0
- **LOD-Konzept** (Level of Detail 100-500) für verschiedene Planungsphasen
- **Varianten-Management** (Delta-Modell: Base + Scenarios)
- **Layer Structures** (Schichtaufbauten von außen nach innen)
- **Materials erweitert** (STANDARD + AIR_LAYER nach EN ISO 6946)
- **Wärmebrücken-Typen** (DEFAULT, REDUCED, DETAILED)
- **u_value_override** für manuelle U-Wert-Überschreibung
- **construction_catalog_ref** für Katalog-Referenzen
- **data_quality** Metadaten (geometry, envelope, systems)

#### Kataloge
- **Bundesanzeiger 2020** Katalog (97 U-Wert-Referenzen, BEG-konform)
- Katalog-Schema (`$schema: https://din18599-ifc.de/schema/catalog/v1`)
- 10 Baualtersklassen (bis 1918 bis ab 2010)
- Opake Bauteile (Wände, Dächer, Decken, Bodenplatten)
- Transparente Bauteile (Fenster, Türen)

#### Beispiele
- **LOD 100** - Schnellschätzung (Minimal-Input, Katalog-basiert)
- **LOD 200** - iSFP Bestandsaufnahme (Begehung, Bundesanzeiger)
- **LOD 300** - Sanierungsvarianten (Delta-Modell, Schichtaufbauten)
- **LOD 400** - GEG-Nachweis (Vollständig, Produktdatenblätter)

#### Viewer
- **Beispiel-Auswahl** Dropdown (LOD 100-400)
- **Bauteilliste** mit U-Werten und IFC GUIDs
- **Wärmebrücken-Analyse** (Ø ΔU_WB, Typen-Verteilung)
- **Fenster-Liste** (U_g, U_f, g-Wert, Rahmenanteil)

#### Dokumentation
- **ARCHITECTURE.md** - 5-Layer-Architektur, DB-Schema, Deployment
- **IFC_SIDECAR_LINK.md** - GUID-Mapping, Datenfluss, Best Practices
- **LOD_GUIDE.md** - LOD 100-500 Definitionen, Use Cases, Genauigkeit
- **KATALOG_VERWENDUNG.md** - Bundesanzeiger, Custom Catalogs
- **CONTRIBUTING.md** - Contribution Guidelines
- **CHANGELOG.md** - Versionshistorie (diese Datei)

#### Pläne & Konzepte
- **master-implementierung.md** - Master-Plan (LOD + Layer Structures)
- **ifc-viewer-integration-konzept.md** - IFC-Viewer Integration (Option C)
- **schichtaufbau-architektur.md** - Schichtaufbau-Konzept
- **lod-defaults-kataloge.md** - LOD-Konzept + Bundesanzeiger

### Changed

- **Schema-Struktur** - oneOf für Legacy vs. Varianten-Format
- **Materials** - `type` Feld hinzugefügt (STANDARD | AIR_LAYER)
- **Air Layers** - EN ISO 6946 konforme Luftschichten
- **README.md** - Vollständig überarbeitet (v2.0 Features, Quick Start)
- **Lizenz** - Von MIT zu Apache 2.0 (Patent-Klausel)

### Fixed

- **Validator** - Alle Ausgaben auf Deutsch übersetzt
- **API** - Alle Responses auf Deutsch übersetzt
- **Parameter-Matrix** - Feldnamen konsistent (`_kwh_a` Suffix)

### Deprecated

- **Legacy Format** - Einzelne Datei ohne Varianten (weiterhin unterstützt via oneOf)

---

## [1.0.0] - 2024-XX-XX

### Added

- **Initiales JSON Schema** (Draft-07)
- **Parameter-Matrix** (DIN 18599 Teil 1-10)
- **Python Validator** (CLI-Tool)
- **Web Viewer** (HTML/JS, Drag & Drop)
- **FastAPI Service** (REST-API für Validierung)
- **Beispiel-Datei** (musterhaus.din18599.json)
- **README.md** (Projekt-Übersicht)
- **LICENSE** (MIT)

### Schema v1.0

- **meta** - Projekt-Metadaten
- **input** - Eingabedaten (Zonen, Bauteile, Systeme)
- **output** - Ergebnisdaten (Energiebilanz, Kennwerte)
- **climate_location** - Klimadaten (Postleitzahl, TRY-Region)
- **zones** - Thermische Zonen
- **elements** - Opake Bauteile (U-Werte)
- **windows** - Transparente Bauteile
- **materials** - Materialien (λ, ρ, Ökobaudat)
- **systems** - Wärmeerzeuger
- **distribution** - Wärmeverteilung
- **dhw** - Trinkwarmwasser
- **ventilation** - Lüftung
- **lighting** - Beleuchtung
- **automation** - Gebäudeautomation
- **pv** - Photovoltaik

---

## [Unreleased]

### Geplant für v2.1

- **Validator-Erweiterung** (GUID-Checks, Referenz-Checks, LOD-Validierung)
- **Viewer-Erweiterung** (Layer Structures Visualisierung, Materials-Liste, LOD-Badge)
- **Editing MVP** (Inline-Edit U-Werte, Save/Export JSON)

### Geplant für v2.2

- **Schichtaufbau-Editor** (Modal, Drag-to-Reorder, Live U-Wert-Berechnung)
- **API-Erweiterung** (OpenAPI/Swagger, Merge-Endpoint)
- **Docker Compose** (Lokale Entwicklungsumgebung)

### Geplant für v3.0 (Optional)

- **IFC-Viewer Integration** (xeokit, GUID-Highlighting, Click-to-inspect)
- **IFC-Geometrie-Extraktion** (Normalenvektor → Orientierung, Flächen-Berechnung)
- **Multi-User-Editing** (WebSockets, Real-Time Collaboration)

---

## Versionsschema

**Format:** `MAJOR.MINOR.PATCH`

- **MAJOR:** Breaking Changes (Schema-Änderungen, API-Änderungen)
- **MINOR:** Neue Features (abwärtskompatibel)
- **PATCH:** Bugfixes (keine neuen Features)

**Beispiele:**
- `1.0.0` → `2.0.0` - Schema v2.0 (Breaking Changes)
- `2.0.0` → `2.1.0` - Validator-Erweiterung (neue Features)
- `2.1.0` → `2.1.1` - Bugfix (U-Wert-Berechnung korrigiert)

---

## Links

- **Repository:** https://github.com/DWEBeratungGmbH/din18599-ifc
- **Issues:** https://github.com/DWEBeratungGmbH/din18599-ifc/issues
- **Discussions:** https://github.com/DWEBeratungGmbH/din18599-ifc/discussions
- **Releases:** https://github.com/DWEBeratungGmbH/din18599-ifc/releases

---

[2.0.0]: https://github.com/DWEBeratungGmbH/din18599-ifc/releases/tag/v2.0.0
[1.0.0]: https://github.com/DWEBeratungGmbH/din18599-ifc/releases/tag/v1.0.0
[Unreleased]: https://github.com/DWEBeratungGmbH/din18599-ifc/compare/v2.0.0...HEAD
