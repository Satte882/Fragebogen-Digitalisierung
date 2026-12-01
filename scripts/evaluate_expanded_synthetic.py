"""Run three synthetic, original-layout forms through the configured provider.

Only generated data are transmitted. Ground truth comes from the marks used to
draw the images, not from the model. Outputs stay in ignored local-data/.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.config import Settings
from app.demo import demo_photo
from app.form_catalog import ANSWER_FIELDS, YES_NO_FIELDS
from app.main import normalize_image
from app.providers import OpenRouterProvider, ProviderError


async def main():
    settings = Settings.from_env()
    if settings.model_provider != "openrouter" or not settings.openrouter_api_key or not settings.openrouter_model:
        raise SystemExit("OpenRouter-Modell und Zugang sind nicht konfiguriert.")
    if not settings.allow_live_model:
        raise SystemExit("Modellaufrufe sind deaktiviert.")
    folder = Path("local-data/expanded-synthetic-evaluation")
    folder.mkdir(parents=True, exist_ok=True)
    provider = OpenRouterProvider(settings.openrouter_api_key, settings.openrouter_model)
    reports = []
    for case in range(3):
        values = {field: ((i % 2) + 1 if field in YES_NO_FIELDS else (i % 4) + 1)
                  for i, field in enumerate(ANSWER_FIELDS)}
        if case == 1:
            values.update(q2=None, q15=None, q33=None, q37=None)
        if case == 2:
            values.update(q4="multiple", q16="multiple", q35="multiple")
        expected = {field: {"value": None if value in (None, "multiple") else value,
                            "status": "no_answer" if value is None else "multiple" if value == "multiple" else "answered"}
                    for field, value in values.items()}
        img = normalize_image(demo_photo(values, ""), settings.max_upload_mb,
                              settings.image_max_edge, settings.image_jpeg_quality)
        (folder / f"synthetic-{case+1}.jpg").write_bytes(img)
        (folder / f"synthetic-{case+1}-expected.json").write_text(
            json.dumps(expected, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            recognized, raw = await provider.recognize(img)
        except ProviderError as exc:
            reports.append({"case": case + 1, "error": str(exc), "code": exc.code})
            print(f"Bogen {case+1}: {exc}", flush=True)
            continue
        data = recognized.model_dump()
        (folder / f"synthetic-{case+1}-recognized.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        differences = [{"field": field, "expected": expected[field], "observed": data[field]}
                       for field in ANSWER_FIELDS if expected[field] != data[field]]
        result = {"case": case + 1, "hits": len(ANSWER_FIELDS) - len(differences),
                  "total": len(ANSWER_FIELDS), "differences": differences,
                  "recommended_status": recognized.recommended_status,
                  "date": data["date"], "text": data["text"]}
        reports.append(result)
        print(f"Bogen {case+1}: {result['hits']}/{result['total']} Felder, Status {result['recommended_status']}", flush=True)
    report = {"model": settings.openrouter_model, "cases": reports}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Ergebnisse: {folder}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
