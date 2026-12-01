import csv
import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.contracts import Recognition
from app.form_catalog import ANSWER_FIELDS, FIELD_LABELS, SCALE_FIELDS, YES_NO_FIELDS
from .conftest import login


def test_catalog_and_contract():
    assert len(SCALE_FIELDS) == 34 and len(YES_NO_FIELDS) == 4
    assert len(set(FIELD_LABELS.values())) == 38
    catalog_js = Path('app/static/form-catalog.js').read_text(encoding='utf-8').splitlines()
    assert json.loads(catalog_js[0].removeprefix('const FORM_LABELS = ').removesuffix(';')) == FIELD_LABELS
    assert json.loads(catalog_js[1].removeprefix('const YES_NO_FIELDS = new Set(').removesuffix(');')) == list(YES_NO_FIELDS)
    raw = {field: {"value": 1, "status": "answered"} for field in ANSWER_FIELDS}
    raw.update(date={"value": "01.–10. Mai", "status": "answered"},
               text={"original_transcript": "", "source_language": "unknown",
                     "german_translation": "", "text_status": "empty"})
    assert Recognition.model_validate(raw).recommended_status == "ready"
    raw["q38"] = {"value": 3, "status": "answered"}
    with pytest.raises(ValidationError):
        Recognition.model_validate(raw)
    raw["q38"] = {"value": None, "status": "multiple"}
    assert Recognition.model_validate(raw).recommended_status == "review_required"
    del raw["q20"]
    with pytest.raises(ValidationError):
        Recognition.model_validate(raw)


def test_confirm_all_fields_date_and_export(client):
    headers = login(client)
    batch = client.post('/api/demo', headers=headers).json()
    item = batch['items'][0]['id']
    root = f"/api/batches/{batch['id']}/items/{item}"
    raw = client.get(root).json()['raw']
    payload = {field: raw[field] for field in ANSWER_FIELDS}
    payload['date'] = {'value': '=01.05.2026', 'status': 'answered'}
    payload['text'] = {'german_translation': raw['text']['german_translation'],
                       'text_status': raw['text']['text_status']}
    payload['q20'] = {'value': 3, 'status': 'answered'}
    payload['q38'] = {'value': 2, 'status': 'answered'}
    assert client.post(root + '/confirm', headers=headers, json=payload).status_code == 422
    payload['evidence_confirmed'] = True
    result = client.post(root + '/confirm', headers=headers, json=payload)
    assert result.status_code == 200, result.text
    data = client.get(f"/api/batches/{batch['id']}/export.csv").content.decode('utf-8-sig')
    row = next(csv.DictReader(io.StringIO(data), delimiter=';'))
    assert row['q20_value'] == '3' and row['q38_value'] == '2'
    assert row['date_value'] == "'=01.05.2026"
    assert 'original_transcript' not in row
