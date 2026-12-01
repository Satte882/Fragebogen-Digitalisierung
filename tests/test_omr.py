import asyncio
import base64
import json
from dataclasses import replace

import cv2
import httpx
import numpy as np
import pytest

from app.demo import demo_photo
from app.form_catalog import ANSWER_FIELDS, YES_NO_FIELDS
from app.omr import AlignmentError, recognize
from app.providers import HybridProvider, ProviderError
from app.main import build_app
from fastapi.testclient import TestClient
from .conftest import login
from .test_api import picture


def marked_form():
    values = {field: ((i % 2) + 1 if field in YES_NO_FIELDS else (i % 4) + 1)
              for i, field in enumerate(ANSWER_FIELDS)}
    values.update(q2=None, q15=None, q4="multiple")
    expected = {field: {"value": None if value in (None, "multiple") else value,
                        "status": "no_answer" if value is None else "multiple" if value == "multiple" else "answered"}
                for field, value in values.items()}
    return demo_photo(values, ""), expected


@pytest.mark.parametrize("angle", [0, 1.5, -2])
def test_marks_after_rotation(angle):
    data, expected = marked_form()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    h, w = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((w/2, h/2), angle, .94)
    rotated = cv2.warpAffine(image, matrix, (w, h), borderValue=(255,255,255))
    ok, encoded = cv2.imencode('.jpg', rotated)
    assert ok
    name, result, crop = recognize(encoded.tobytes())
    assert name == 'neutral'
    assert result == expected
    assert cv2.imdecode(np.frombuffer(crop, np.uint8), cv2.IMREAD_COLOR).shape[0] == 400


def test_unknown_image_fails_closed():
    ok, data = cv2.imencode('.jpg', np.full((800,600,3), 255, np.uint8))
    assert ok
    with pytest.raises(AlignmentError):
        recognize(data.tobytes())


@pytest.mark.parametrize('brightness', [1.0, 0.7])
def test_perspective_and_darkening_do_not_return_wrong_single_values(brightness):
    data, expected = marked_form()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    h, w = image.shape[:2]
    src = np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    dst = np.float32([[w*.025,h*.025],[w*.975,0],[w-1,h*.975],[0,h-1]])
    warped = cv2.warpPerspective(image, cv2.getPerspectiveTransform(src,dst), (w,h), borderValue=(255,255,255))
    warped = np.clip(warped.astype(float)*brightness,0,255).astype('uint8')
    ok, encoded = cv2.imencode('.jpg', warped)
    assert ok
    _, result, _ = recognize(encoded.tobytes())
    assert all(answer == expected[field] or answer['status'] in ('unreadable','multiple')
               for field,answer in result.items())


def test_provider_sends_only_crop_and_no_request_on_alignment_failure(monkeypatch):
    requests = []
    def handler(request):
        requests.append(request)
        response = {"original_transcript":"", "source_language":"unknown",
                    "german_translation":"", "text_status":"empty"}
        return httpx.Response(200, json={'choices':[{'message':{'content':json.dumps(response)}}]})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    provider = HybridProvider('test-key', 'test-model')
    image, expected = marked_form()
    recognition, _ = asyncio.run(provider.recognize(image))
    assert {field: getattr(recognition, field).model_dump() for field in ANSWER_FIELDS} == expected
    assert recognition.date.status == 'unreadable'
    payload = json.loads(requests[0].content)
    uri = payload['messages'][0]['content'][1]['image_url']['url']
    sent = cv2.imdecode(np.frombuffer(base64.b64decode(uri.split(',')[1]), np.uint8), cv2.IMREAD_COLOR)
    assert sent.shape[:2] == (400, 1702)
    ok, blank = cv2.imencode('.jpg', np.full((800,600,3),255,np.uint8))
    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.recognize(blank.tobytes()))
    assert error.value.code == 'alignment' and len(requests) == 1


def test_alignment_failure_does_not_consume_remote_budget(application):
    settings = replace(application.state.settings, model_provider='openrouter',
                       openrouter_api_key='test-only', openrouter_model='test-model')
    with TestClient(build_app(settings)) as client:
        headers = login(client)
        batch = client.post('/api/batches', headers=headers, data={'name':'unknown'},
                            files={'images':('blank.jpg', picture(), 'image/jpeg')}).json()
        route = f"/api/batches/{batch['id']}/items/{batch['items'][0]['id']}"
        result = client.post(route+'/recognize', headers=headers)
        assert result.status_code == 422 and client.get(route).json()['error_code'] == 'alignment'
        assert client.get('/api/me').json()['budget']['sent'] == 0
