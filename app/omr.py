"""Local mark recognition against an explicitly configured blank form.

Unknown layouts and unsafe registrations are rejected before any crop is used.
All results still require human review.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import cv2
import numpy as np

from .form_catalog import ANSWER_FIELDS, YES_NO_FIELDS


class AlignmentError(ValueError):
    pass


@dataclass(frozen=True)
class Layout:
    name: str
    reference: bytes
    positions: dict[str, list[tuple[int, int]]]
    radius: int
    text_box: tuple[int, int, int, int]


def neutral_positions() -> dict[str, list[tuple[int, int]]]:
    result = {}
    def row(field, col, y):
        x = 50 + col * 875
        result[field] = [(x + 510 + (n - 1) * (125 if field in YES_NO_FIELDS else 70)
                          + (60 if field in YES_NO_FIELDS else 0) + 17, y + 17)
                         for n in range(1, 3 if field in YES_NO_FIELDS else 5)]
    for i in range(2):
        row(f"q{1+i}", 0, 260+i*58); row(f"q{3+i}", 1, 260+i*58)
    for hotel, col, y in ((1,0,390),(2,0,730),(3,1,390),(4,1,730)):
        for i in range(4): row(f"q{5+(hotel-1)*4+i}", col, y+55+i*58)
    for i in range(2):
        row(f"q{21+i}",0,1135+i*58); row(f"q{23+i}",1,1135+i*58)
    for i in range(4):
        row(f"q{25+i}",0,1340+i*58); row(f"q{29+i}",1,1340+i*58)
    for field,col,y in (("q35",0,1630),("q33",0,1700),("q36",1,1630),
                        ("q34",1,1700),("q37",0,1800),("q38",0,1870)):
        row(field,col,y)
    return result


def original_positions() -> dict[str, list[tuple[int, int]]]:
    # Coordinates are for a 1191 x 1684 rendering of the one-page reference.
    result = {}
    left, right = (371,434,497,561), (932,995,1059,1122)
    def row(field, xs, y): result[field] = [(x,y) for x in xs]
    for field,xs,y in (("q1",left,318),("q2",left,358),("q3",right,318),("q4",right,358)):
        row(field,xs,y)
    for hotel,xs,ys in ((1,left,(439,479,519,559)),(2,left,(639,679,719,759)),
                        (3,right,(439,479,519,559)),(4,right,(639,679,719,759))):
        for i,y in enumerate(ys): row(f"q{5+(hotel-1)*4+i}",xs,y)
    for field,xs,y in (("q21",left,855),("q22",left,895),("q23",right,855),("q24",right,895)):
        row(field,xs,y)
    for i,y in enumerate((991,1037,1084,1126)):
        row(f"q{25+i}",left,y); row(f"q{29+i}",right,y)
    for field,xs,y in (("q35",(434,497),1188),("q33",left,1245),
                       ("q36",(995,1059),1188),("q34",right,1245),
                       ("q37",(995,1059),1304),("q38",(995,1059),1344)):
        row(field,xs,y)
    return result


def load_layouts() -> list[Layout]:
    from .demo import demo_photo
    layouts = [Layout("neutral", demo_photo({}, ""), neutral_positions(), 20, (48,1995,1750,2395))]
    path = Path(__file__).resolve().parent.parent / "local-data" / "omr-original-reference.png"
    if path.is_file():
        reference = path.read_bytes()
        if _decode(reference).shape[:2] != (1684,1191):
            raise AlignmentError("Die Originalreferenz hat nicht die erwartete Größe 1191 × 1684.")
        layouts.append(Layout("original", reference, original_positions(), 16, (30,1390,1150,1595)))
    return layouts


def _decode(data: bytes) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise AlignmentError("Bild konnte nicht gelesen werden.")
    return image


def align(image: np.ndarray, layout: Layout) -> tuple[np.ndarray, np.ndarray]:
    ref = _decode(layout.reference)
    gray_ref = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)
    gray_img = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    orb = cv2.ORB_create(nfeatures=6000)
    key_r, desc_r = orb.detectAndCompute(gray_ref, None)
    key_i, desc_i = orb.detectAndCompute(gray_img, None)
    if desc_r is None or desc_i is None:
        raise AlignmentError("Zu wenige Bildmerkmale für die Ausrichtung.")
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(desc_i, desc_r, k=2)
    good = [a for pair in pairs if len(pair) == 2 for a,b in [pair] if a.distance < .72*b.distance]
    if len(good) < 35:
        raise AlignmentError("Vorlage nicht sicher erkannt.")
    src = np.float32([key_i[m.queryIdx].pt for m in good])
    dst = np.float32([key_r[m.trainIdx].pt for m in good])
    matrix, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if matrix is None or mask is None or int(mask.sum()) < 30:
        raise AlignmentError("Ausrichtung nicht sicher genug.")
    accepted = dst[mask.ravel().astype(bool)]
    h,w = gray_ref.shape
    if np.ptp(accepted[:,0]) < w*.55 or np.ptp(accepted[:,1]) < h*.55:
        raise AlignmentError("Bildmerkmale decken den Bogen nicht ausreichend ab.")
    corners = cv2.perspectiveTransform(np.float32([[[0,0],[image.shape[1],0],
                                                     [image.shape[1],image.shape[0]],[0,image.shape[0]]]]), matrix)[0]
    if not cv2.isContourConvex(corners.astype(np.float32)) or abs(cv2.contourArea(corners)) < w*h*.45:
        raise AlignmentError("Ungültige Formularausrichtung.")
    x1,y1,x2,y2 = layout.text_box
    try:
        crop_corners = cv2.perspectiveTransform(
            np.float32([[[x1,y1],[x2,y1],[x2,y2],[x1,y2]]]), np.linalg.inv(matrix))[0]
    except np.linalg.LinAlgError as exc:
        raise AlignmentError("Ungültige Formularausrichtung.") from exc
    if (not np.isfinite(crop_corners).all() or np.any(crop_corners[:,0] < 0)
            or np.any(crop_corners[:,0] >= image.shape[1]) or np.any(crop_corners[:,1] < 0)
            or np.any(crop_corners[:,1] >= image.shape[0])):
        raise AlignmentError("Freitextbereich liegt nicht vollständig im Bild.")
    warped = cv2.warpPerspective(image, matrix, (w,h), borderValue=(255,255,255))
    return ref, warped


def recognize(data: bytes, layouts: list[Layout] | None = None):
    image = _decode(data)
    for layout in layouts or load_layouts():
        try:
            reference, aligned = align(image, layout)
        except AlignmentError:
            continue
        ref_gray = cv2.cvtColor(reference, cv2.COLOR_BGR2GRAY)
        img_gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
        # A small blur suppresses resampling artefacts around the printed circles.
        ref_blur = cv2.GaussianBlur(ref_gray, (3,3), 0)
        img_blur = cv2.GaussianBlur(img_gray, (3,3), 0)
        answers = {}
        for field in ANSWER_FIELDS:
            scores = []
            for x,y in layout.positions[field]:
                r = layout.radius
                before = ref_blur[y-r:y+r+1,x-r:x+r+1]
                after = img_blur[y-r:y+r+1,x-r:x+r+1]
                if before.shape != (2*r+1, 2*r+1) or after.shape != before.shape:
                    raise AlignmentError("Antwortfeld außerhalb des Bildes.")
                scores.append(float(np.mean((before.astype(np.int16)-after.astype(np.int16)) > 60)))
            definite = [i+1 for i,score in enumerate(scores) if score >= .055]
            unclear = any(.025 < score < .055 for score in scores)
            if unclear:
                answers[field] = {"value": None, "status": "unreadable"}
            elif len(definite) == 1:
                answers[field] = {"value": definite[0], "status": "answered"}
            else:
                answers[field] = {"value": None, "status": "multiple" if definite else "no_answer"}
        x1,y1,x2,y2 = layout.text_box
        crop = aligned[y1:y2,x1:x2]
        ok, encoded = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok or not crop.size:
            raise AlignmentError("Freitextausschnitt konnte nicht erstellt werden.")
        return layout.name, answers, encoded.tobytes()
    raise AlignmentError("Keine passende Vorlage sicher ausgerichtet; keine Daten wurden übertragen.")
