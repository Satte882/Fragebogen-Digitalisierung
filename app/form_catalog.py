"""Versioned, neutral field catalog for the expanded questionnaire."""

FORM_VERSION = "travel-4-hotels-v1"

SCALE_LABELS = (
    "Flug · Flugzeiten", "Flug · Sicherheit", "Flug · Freundlichkeit Personal", "Flug · Transfer",
    *(f"Hotel {hotel} · {criterion}" for hotel in range(1, 5)
      for criterion in ("Frühstück", "Abendessen", "Sauberkeit im Zimmer", "Service")),
    "Bus · Standard", "Bus · Sauberkeit", "Fahrpersonal · Sicherheit", "Fahrpersonal · Freundlichkeit",
    "Reiseleitung · Fachkompetenz", "Reiseleitung · Betreuung", "Reiseleitung · Pünktlichkeit", "Reiseleitung · Freundlichkeit",
    "Allgemein · Organisation", "Allgemein · Auswahl Sehenswürdigkeiten", "Allgemein · Preis-Leistung", "Allgemein · Mitreisende",
    "Abendessenpaket · Preis-Leistung", "Ausflugspaket · Preis-Leistung",
)
YES_NO_LABELS = (
    "Abendessenpaket gebucht", "Ausflugspaket gebucht", "Weiterempfehlung", "Erneut verreisen",
)
FIELD_LABELS = {f"q{i}": label for i, label in enumerate((*SCALE_LABELS, *YES_NO_LABELS), 1)}
SCALE_FIELDS = tuple(f"q{i}" for i in range(1, len(SCALE_LABELS) + 1))
YES_NO_FIELDS = tuple(f"q{i}" for i in range(len(SCALE_LABELS) + 1, len(FIELD_LABELS) + 1))
ANSWER_FIELDS = (*SCALE_FIELDS, *YES_NO_FIELDS)
