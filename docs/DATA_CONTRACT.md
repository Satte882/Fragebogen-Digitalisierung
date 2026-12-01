# Datenvertrag: erweiterter Fragebogen

Formularversion `travel-4-hotels-v1`. Der vorherige Fünf-Fragen-Vertrag ist nicht kompatibel. Jeder Vorgang enthält Bild-IDs und getrennte Modellvorschläge und bestätigte Ergebnisse. Nur bestätigte Ergebnisse werden exportiert.

## Antwortfelder

Die Feldzuordnung steht verbindlich in `app/form_catalog.py` und wird in der Oberfläche mit denselben Bezeichnungen angezeigt.

- `q1`–`q4`: Flug und Transfer.
- `q5`–`q20`: vier Hotels mit je Frühstück, Abendessen, Sauberkeit und Service, in dieser Reihenfolge.
- `q21`–`q24`: Bus und Fahrpersonal; `q25`–`q28`: Leistung der Reiseleitung; `q29`–`q32`: allgemeine Bewertungen; `q33`–`q34`: Preis-Leistung der Pakete.
- `q35`–`q38`: Abendessenpaket gebucht, Ausflugspaket gebucht, Weiterempfehlung, erneute Reise.

Jede Antwort hat `value` und `status`. Bei `answered` ist für `q1`–`q34` ein ganzzahliger Wert von 1 (sehr gut) bis 4 (schlecht) zulässig. Für `q35`–`q38` bedeutet 1 Ja und 2 Nein. Für `no_answer`, `multiple` und `unreadable` ist der Wert `null`. Ein nicht gebuchtes Paket wird nicht automatisch in einen Bewertungswert umgewandelt.

`date` enthält `value` als unverändert erfassten Text und `status` (`answered`, `no_answer`, `unreadable`). Bei leer oder unlesbar ist `value` leer. Das Datum wird nicht automatisch umformatiert. Name, Vorname und Name der Reiseleitung sind keine Datenfelder. Die Bewertungen der Leistung der Reiseleitung bleiben erhalten.

Der Freitext wird möglichst wortgetreu transkribiert und ins Deutsche übersetzt. Unsicherheit wird ausgewiesen; Inhalte werden nicht ergänzt. Modellbefunde und optionale Bildbereiche unterstützen die Prüfung und sind Schätzungen.

## Bestätigung und Export

Korrekturen von Antworten, Datum oder Übersetzung erfordern die ausdrückliche Bestätigung eines sichtbaren Belegs. Alle Modellergebnisse des neuen Formulars erfordern derzeit eine Einzelprüfung; Sammelbestätigung ist nur für die synthetische Demo verfügbar. `classification` hält die technische Einordnung fest, `confirmation_source` unterscheidet Sammelübernahme, Einzelprüfung und Stichprobe. Prüfhistorie und Rohantwort bleiben intern.

Die CSV ist UTF-8 mit BOM und Semikolon-Trennzeichen. Sie enthält Vorgangs- und Bildzuordnung, für jedes der 38 Felder `qN_value` und `qN_status`, `date_value`, `date_status`, `text_de`, `text_status`, `review_mode` und `review_status`. Alle freien Zellen werden gegen Formelinjektion abgesichert. Originaltranskription, Modellwarnungen und Rohantwort werden nicht exportiert.

Die Markierungen werden lokal per Referenzvergleich ausgelesen; unsichere Ausrichtung bricht die Verarbeitung ab. Das Reisedatum wird zur manuellen Erfassung als `unreadable` bereitgestellt. Die Qualitätsauswertung erwartet für jeden Fall alle 38 unabhängig erfassten Sollantworten. Alte Fünf-Fragen-Referenzen sind für dieses Formular nicht gültig. Details und Grenzen der bisherigen synthetischen Messungen stehen in UMSTELLUNG_FORMULAR.md.

Ein externes Modell erhält den nach lokaler Ausrichtung erzeugten Freitextausschnitt. Dieser kann selbst personenbezogene Angaben enthalten; ein richtig ausgerichteter Ausschnitt ist nicht garantiert. Die bestehende Pilotbeschränkung auf synthetisches Material gilt weiter.
