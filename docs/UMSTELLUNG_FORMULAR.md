# Umstellung auf den erweiterten Fragebogen

Status: Das neue Datenmodell, die Prüfoberfläche und der CSV-Export sind umgesetzt. Bei einem ersten synthetischen Test mit Gemma über OpenRouter erreichte das Modell 5/38, 2/38 und 0/38 korrekte Antwortfelder; leere und mehrfache Markierungen wurden nicht zuverlässig erkannt. Die Bilder hatten klare digitale Markierungen, keinen handschriftlichen Text und ein originalnahes neutrales Layout. Diese kleine Stichprobe ist kein Maß für die Leistung eines lokal betriebenen Modells.

Bis zu einer belastbaren Verbesserung werden sämtliche echten Modellergebnisse auf individuelle Prüfung gesetzt und von der Sammelbestätigung ausgeschlossen. Die Demo mit fest vorgegebenen Ergebnissen bleibt davon ausgenommen. Reproduzierbar mit `python -m scripts.evaluate_expanded_synthetic`; die synthetischen Bilder und der Bericht bleiben in `local-data/` und sind nicht versioniert.

Danach wurde eine lokale Referenzausrichtung und Markierungserkennung ergänzt. In einem integrierten synthetischen Versuch wurden 38/38 Antwortfelder erkannt, einschließlich leerer und mehrfacher Markierungen; der separat ausgeschnittene, gedruckte Text wurde von Gemma korrekt transkribiert. Leichte Drehungen und Perspektivverzerrung derselben künstlichen Vorlage funktionierten in dieser begrenzten Prüfung; starke gleichmäßige Abdunklung führte überwiegend zu ungeklärten Feldern. Ein Test mit unabhängig fotografierten und handschriftlich ausgefüllten Bögen steht aus. Die Bildverarbeitung ersetzt die Einzelprüfung daher nicht. Das Datum muss manuell erfasst werden.

## Umfang

- 34 Bewertungen auf einer Skala von 1 (sehr gut) bis 4 (schlecht): vier zu Flug und Transfer, 16 zu vier Hotels, vier zu Bus und Fahrpersonal, vier zur Leistung der Reiseleitung, vier allgemeine Bewertungen und zwei zu Paketen.
- Vier Ja/Nein-Fragen: zwei zu gebuchten Paketen, eine zur Weiterempfehlung und eine zur Bereitschaft, erneut zu verreisen.
- Ein handschriftliches Gesamtfazit und ein Reisedatum.
- Logo, Name und Vorname der befragten Person sowie Name der Reiseleitung werden nicht als Datenfelder übernommen. Bewertungen der Leistung der Reiseleitung bleiben erhalten.

## Anforderungen an die Umsetzung

- Felder erhalten stabile, aussagekräftige IDs und klare Gruppen; wiederkehrende Hotelbewertungen müssen eindeutig dem jeweiligen Hotel zugeordnet sein.
- Für jede Bewertung und Ja/Nein-Antwort bleiben beantwortet, leer, mehrfach markiert und unlesbar unterscheidbar. Ungültige Antworten dürfen nicht geraten werden. Ein nicht gebuchtes Paket darf nicht automatisch als fehlende oder schlechte Bewertung interpretiert werden.
- Das Datum benötigt eine sichere Erfassung mit explizitem Status für leer oder unlesbar; unsichere Normalisierungen müssen prüfbar sein.
- Modellvorschlag, Bild und bestätigtes Ergebnis bleiben getrennt. Korrekturen benötigen weiterhin eine Belegbestätigung. Nur bestätigte Werte gelangen in die CSV; auch die neuen Freitextfelder müssen gegen CSV-Formelinjektion geschützt werden.
- Die Modellanweisung, Validierung, Prüfoberfläche, Sammelbestätigung, Export, synthetischen Beispiele und Qualitätsauswertung müssen denselben versionierten Feldkatalog verwenden. Die neutrale Mustervorlage darf keine Logos, Unternehmensbezüge oder realen Vorlagen enthalten.
- Automatisierte Tests müssen insbesondere Feldzuordnung der vier Hotels, Ja/Nein- und Skalenwerte, ungeklärte Markierungen, Korrekturen, Datum und Export prüfen. Bestehende Fünf-Fragen-Demos dürfen nicht als Ergebnisse des neuen Formulars ausgegeben werden.

Die Auslassung personenbezogener Felder aus dem Ergebnis anonymisiert ein hochgeladenes Originalbild nicht. Bei Nutzung von OpenRouter wird nach Ausrichtung der Freitextausschnitt übertragen; Freitext kann selbst personenbezogene Angaben enthalten. Eine fehlerfreie Bildausrichtung ist nicht garantiert.
