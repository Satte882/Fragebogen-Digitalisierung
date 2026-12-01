from io import BytesIO
from PIL import Image
from .conftest import login


def test_neutral_blank_form_and_retired_legacy_examples(client):
    assert client.get('/api/examples/blank-form').status_code == 401
    headers = login(client)
    blank = client.get('/api/examples/blank-form')
    assert blank.status_code == 200 and blank.headers['content-type'] == 'image/jpeg'
    with Image.open(BytesIO(blank.content)) as image:
        assert image.size == (1800, 2500)
        assert not image.getexif()
    assert client.post('/api/examples/handwriting', headers=headers).status_code == 410
