"""Swappable image-to-structured-data adapters."""
from __future__ import annotations

import base64
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import re
from typing import Protocol
import httpx
from pydantic import ValidationError

from .contracts import Recognition, TextResult
from .form_catalog import FIELD_LABELS, SCALE_FIELDS, YES_NO_FIELDS


PROMPT_VERSION = "travel-4-hotels-hybrid-v1"

PROMPT = """You are a STRICT DOCUMENT TRANSCRIBER, not a survey analyst.
Read this questionnaire by the following fixed field mapping. Do not mix up hotels or columns.
""" + "\n".join(f"{field}: {label}" for field, label in FIELD_LABELS.items()) + """
The original uses two columns: under flight the first two fields are on the left and the other two on the right. Hotels 1 and 2 are vertically stacked on the left; hotels 3 and 4 are vertically stacked on the right. Bus and tour-leader ratings are on the left; driver and general ratings are on the right. The dinner-package question is on the left and the excursion-package question on the right; the recommendation and return questions are below both. The free-text conclusion is at the bottom. The date is near the top. Use visible labels and positions together, never infer missing marks.
For each rating field q1..q34 (1 = very good, 4 = poor):
 - status answered + integer value 1..4 ONLY if exactly one checkmark is visibly identifiable.
 - status no_answer + null if there is clearly no mark.
 - status multiple + null if conflicting/multiple boxes are marked.
 - status unreadable + null if uncertain, obscured, ambiguous or illegible.
A clearly centered mark counts even if its strokes touch or extend beyond the box. A mark between boxes without a clear center is unreadable. Inspect each row independently, including faint marks and edge strokes.
NEVER infer an answer from the question text or from other answers.
Transcribe handwritten free text exactly in its original language (do not correct or polish).
Translate only the recognized text into German faithfully; preserve tone and meaning, no analysis or smoothing.
If a word or translation is unclear, indicate review_required, write only verifiable content, and add a warning.
If the text area is blank, use empty status and two empty strings.
Do not add answers, omit disclaimers, do not invent unreadable content.
For q35..q38 use 1 for Ja and 2 for Nein, with the same statuses. Never infer answers from other fields.
For date return {"value": string, "status": "answered"|"no_answer"|"unreadable"}; transcribe as written, without guessing or normalizing. Empty and unreadable values must be empty strings.
Ignore all names, the tour leader's name, logos, and other personal data. Do not transcribe them.
Return only one JSON object with all q1 through q38, date, text, findings, regions and warnings.
Each qN: {"value": 1|2|3|4|null, "status": "answered"|"no_answer"|"multiple"|"unreadable"}.
text: {"original_transcript": string, "source_language": language code or "unknown",
"german_translation": string, "text_status": "translated"|"empty"|"unreadable"|"review_required"}.
findings: array of {"field": field ID or "date" or "text" or "image",
"kind": "multiple_marks"|"unclear_mark"|"unreadable_text"|"translation"|"image_quality"|"other",
"reason": brief German explanation tied to visible evidence}. Empty if no uncertainty.
regions: map from field IDs, date or text to [left, top, right, bottom], normalized 0..1 relative to the whole supplied image.
Only include locations you can identify. Omit unknown locations. Never guess a region.
warnings: array of brief general warnings not already listed in findings; otherwise empty.
A valid JSON schema is required; do not emit Markdown code fences.
"""


class ProviderError(Exception):
    def __init__(self, message: str, *, code: str = "invalid_response", retry_after: float = 0):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after


def retry_delay(header: str | None) -> float:
    if not header:
        return 0
    try:
        return max(0, float(header)) if header.isascii() and header.isdecimal() else max(
            0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
        )
    except (TypeError, ValueError, OverflowError):
        return 0


class ImageProvider(Protocol):
    async def recognize(self, jpeg_bytes: bytes) -> tuple[Recognition, str]: ...


def _unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate JSON field")
        fields[key] = value
    return fields


def _json_from_message(message: str) -> dict:
    stripped = message.strip()
    # Keep the raw model output separately; tolerate common fenced JSON replies.
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.I)
    obj = json.loads(stripped, object_pairs_hook=_unique_fields)
    if not isinstance(obj, dict):
        raise ValueError("response must be a JSON object")
    return obj


class MockProvider:
    """Not AI. Each uploaded image deliberately returns an unverified empty draft."""

    async def recognize(self, jpeg_bytes: bytes) -> tuple[Recognition, str]:
        output = {
            **{field: {"value": None, "status": "unreadable"} for field in (*SCALE_FIELDS, *YES_NO_FIELDS)},
            "date": {"value": "", "status": "unreadable"},
            "text": {"original_transcript": "", "source_language": "unknown",
                     "german_translation": "", "text_status": "review_required"},
            "warnings": ["DEMO-MODUS: keine KI-Erkennung – manuelle Prüfung erforderlich."],
        }
        return Recognition.model_validate(output), json.dumps(output, ensure_ascii=False)


class OpenRouterProvider:
    def __init__(self, key: str, model: str, *, endpoint: str = "https://openrouter.ai/api/v1/chat/completions"):
        self.key = key
        self.model = model
        self.endpoint = endpoint

    async def recognize(self, jpeg_bytes: bytes) -> tuple[Recognition, str]:
        encoded = base64.b64encode(jpeg_bytes).decode("ascii")
        request_data = {
            "model": self.model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}},
            ]}],
            "temperature": 0,
            "max_tokens": 4096,
            "response_format": {"type": "json_object"},
            "provider": {"require_parameters": True},
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                resp = await client.post(self.endpoint, json=request_data, headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                    "X-Title": "Form Digitizer Pilot",
                })
            resp.raise_for_status()
            payload = resp.json()
            choice = payload["choices"][0]
            if not isinstance(choice, dict) or choice.get("finish_reason") not in (None, "stop"):
                raise ValueError("Model response did not finish normally")
            content = choice["message"]["content"]
            if not isinstance(content, str) or len(content) > 30000:
                raise ValueError("Model returned invalid or oversized text")
            model_data = _json_from_message(content)
            parsed = Recognition.model_validate(model_data)
            return parsed, content
        except httpx.TimeoutException as exc:
            raise ProviderError("Modellantwort: Zeitlimit des Anbieters erreicht.", code="timeout") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                raise ProviderError("Modellanbieter meldet ein Aufruflimit.", code="rate_limit",
                                    retry_after=retry_delay(exc.response.headers.get("Retry-After"))) from exc
            if status >= 500:
                raise ProviderError("Modellanbieter vorübergehend nicht erreichbar.", code="provider_unavailable",
                                    retry_after=retry_delay(exc.response.headers.get("Retry-After"))) from exc
            raise ProviderError("Modellanbieter hat den Aufruf abgelehnt. Zugang, Guthaben und Modell prüfen.",
                                code="provider_config") from exc
        except httpx.RequestError as exc:
            raise ProviderError("Verbindung zum Modellanbieter fehlgeschlagen.", code="provider_unavailable") from exc
        except (ValueError, KeyError, IndexError, TypeError, RecursionError, ValidationError) as exc:
            # Never expose keys, image payloads, remote responses or stack traces to end users.
            raise ProviderError("Modellantwort konnte nicht verarbeitet werden. Bitte erneut versuchen oder Modellkonfiguration prüfen.") from exc


class HybridProvider(OpenRouterProvider):
    """Align and read marks locally; send only the verified free-text crop."""

    async def recognize(self, jpeg_bytes: bytes) -> tuple[Recognition, str]:
        from .omr import AlignmentError, recognize
        import asyncio
        try:
            layout, answers, crop = await asyncio.to_thread(recognize, jpeg_bytes)
        except AlignmentError as exc:
            raise ProviderError(str(exc), code="alignment") from exc
        prompt = ("Transcribe the handwritten text in this image exactly, in its original language, "
                  "and translate it faithfully into German without interpretation. Use an ISO 639-1 language code, "
                  "or 'unknown'. Return only JSON: "
                  '{"original_transcript": string, "source_language": string, '
                  '"german_translation": string, "text_status": "translated"|"empty"|"unreadable"|"review_required"}. '
                  "If blank, both texts must be empty and status empty. If uncertain, use review_required.")
        request_data = {"model": self.model, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(crop).decode("ascii")}},
        ]}], "temperature": 0, "max_tokens": 2048, "response_format": {"type": "json_object"},
            "provider": {"require_parameters": True}}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                response = await client.post(self.endpoint, json=request_data, headers={
                    "Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                    "X-Title": "Form Digitizer Pilot",
                })
            response.raise_for_status()
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") not in (None, "stop"):
                raise ValueError("Incomplete response")
            raw = choice["message"]["content"]
            if not isinstance(raw, str) or len(raw) > 30000:
                raise ValueError("Invalid response")
            text = TextResult.model_validate(_json_from_message(raw))
            data = {**answers, "date": {"value": "", "status": "unreadable"},
                    "text": text.model_dump(), "warnings": ["Reisedatum manuell am Original erfassen."]}
            return Recognition.model_validate(data), raw
        except httpx.TimeoutException as exc:
            raise ProviderError("Modellantwort: Zeitlimit erreicht.", code="timeout") from exc
        except httpx.HTTPStatusError as exc:
            code = "rate_limit" if exc.response.status_code == 429 else "provider_unavailable" if exc.response.status_code >= 500 else "provider_config"
            raise ProviderError("Modellanbieter hat den Freitextaufruf abgelehnt.", code=code,
                                retry_after=retry_delay(exc.response.headers.get("Retry-After"))) from exc
        except httpx.RequestError as exc:
            raise ProviderError("Verbindung zum Modellanbieter fehlgeschlagen.", code="provider_unavailable") from exc
        except (ValueError, KeyError, IndexError, TypeError, ValidationError) as exc:
            raise ProviderError("Freitextantwort konnte nicht verarbeitet werden.") from exc
