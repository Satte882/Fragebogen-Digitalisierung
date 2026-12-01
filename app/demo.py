"""Synthetic neutral questionnaire fixtures; never real model results."""
from __future__ import annotations
import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .contracts import Recognition
from .form_catalog import FIELD_LABELS, ANSWER_FIELDS, YES_NO_FIELDS

EXAMPLE_FORMS = Path(__file__).with_name("example_forms")
BLANK_FORM = "00-leerer-fragebogen.png"
HANDWRITING_FORMS = ()  # The legacy five-question samples do not match this form.

def demo_photo(values, comment):
    canvas = Image.new("RGB", (1800, 2500), "white")
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 23)
        title = ImageFont.truetype("arial.ttf", 32)
    except OSError:
        font = title = ImageFont.load_default()
    draw.text((50, 40), "NEUTRALER TESTFRAGEBOGEN", font=title, fill="black")
    draw.text((50, 95), "Reisedatum: ____________________", font=font, fill="black")
    draw.text((50, 145), "1 = sehr gut; 2 = gut; 3 = durchschnittlich; 4 = schlecht", font=font, fill="black")
    def heading(text, col, y):
        x = 50 + col * 875
        draw.text((x, y), text, font=title, fill="black")
        draw.line((x, y + 42, x + 820, y + 42), fill="black", width=2)

    def row(field, col, y):
        x = 50 + col * 875
        label = FIELD_LABELS[field].split(" · ")[-1]
        draw.text((x, y), label, font=font, fill="black")
        choices = (1, 2) if field in YES_NO_FIELDS else (1, 2, 3, 4)
        for number in choices:
            bx = x + 510 + (number - 1) * (125 if field in YES_NO_FIELDS else 70)
            if field in YES_NO_FIELDS:
                draw.text((bx, y), "Ja" if number == 1 else "Nein", font=font, fill="black")
                bx += 60
            draw.ellipse((bx, y, bx + 34, y + 34), outline="black", width=2)
            if field not in YES_NO_FIELDS:
                draw.text((bx + 10, y + 2), str(number), font=font, fill="black")
            value = values.get(field)
            if value == number or (value == "multiple" and number in (1, 2)):
                draw.line((bx, y, bx + 34, y + 34), fill="black", width=3)
                draw.line((bx + 34, y, bx, y + 34), fill="black", width=3)

    heading("Flug", 0, 205)
    for i, field in enumerate(("q1", "q2")):
        row(field, 0, 260 + i * 58)
    for i, field in enumerate(("q3", "q4")):
        row(field, 1, 260 + i * 58)
    for hotel, col, start_y in ((1, 0, 390), (2, 0, 730), (3, 1, 390), (4, 1, 730)):
        heading(f"Hotel {hotel}", col, start_y)
        for i in range(4):
            row(f"q{5 + (hotel - 1) * 4 + i}", col, start_y + 55 + i * 58)
    heading("Bus", 0, 1080)
    heading("Fahrpersonal", 1, 1080)
    for i in range(2):
        row(f"q{21 + i}", 0, 1135 + i * 58)
        row(f"q{23 + i}", 1, 1135 + i * 58)
    heading("Reiseleitung", 0, 1285)
    heading("Allgemeines", 1, 1285)
    for i in range(4):
        row(f"q{25 + i}", 0, 1340 + i * 58)
        row(f"q{29 + i}", 1, 1340 + i * 58)
    row("q35", 0, 1630)
    row("q33", 0, 1700)
    row("q36", 1, 1630)
    row("q34", 1, 1700)
    row("q37", 0, 1800)
    row("q38", 0, 1870)
    draw.text((50, 1970), "Gesamtfazit:", font=font, fill="black")
    draw.text((75, 2010), comment, font=font, fill="black")
    for y in range(2050, 2380, 65):
        draw.line((50, y, 1750, y), fill="gray", width=1)
    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=90)
    return out.getvalue()

def make_demo_items():
    result = []
    for index in range(3):
        values = {field: (1 if field in YES_NO_FIELDS else 2) for field in ANSWER_FIELDS}
        if index == 0:
            values.update({"q1": 4, "q2": 3, "q3": 4, "q4": 2, "q5": 3})
        if index == 1:
            values.update({"q1": 2, "q2": None, "q3": 3, "q4": "multiple", "q5": 1})
        answers = {field: {"value": None if value == "multiple" else value,
                            "status": "multiple" if value == "multiple" else "no_answer" if value is None else "answered"}
                   for field, value in values.items()}
        text_status = "review_required" if index == 2 else "translated"
        raw = {**answers, "date": {"value": "", "status": "no_answer"},
               "text": {"original_transcript": "Everything was well organized." if index == 0 else "Gut organisiert.", "source_language": "en" if index == 0 else "de",
                        "german_translation": "Alles war gut organisiert." if index == 0 else "Gut organisiert.", "text_status": text_status},
               "warnings": []}
        result.append((f"synthetisch_{index + 1:02}.jpg", demo_photo(values, "Everything was well organized." if index == 0 else "Gut organisiert."), Recognition.model_validate(raw)))
    return result
