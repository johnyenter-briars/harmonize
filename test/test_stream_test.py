"""Deterministic checks for the phone playback test endpoint."""

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server' / 'harmonize'))

from harmonize.router import stream_test  # noqa: E402


def test_stream_test_ranges_and_token(monkeypatch, tmp_path):
    fixture = tmp_path / 'track.mp3'
    fixture.write_bytes(b'0123456789')
    monkeypatch.setenv('HARMONIZE_STREAM_TEST_FILE', str(fixture))
    stream_test._tokens.clear()

    app = FastAPI()
    app.include_router(stream_test.router)
    client = TestClient(app)

    assert client.get('/api/stream-test/audio?token=bad').status_code == 401
    token = client.post('/api/stream-test/session').json()['token']
    url = f'/api/stream-test/audio?token={token}'

    response = client.get(url)
    assert response.status_code == 200
    assert response.content == b'0123456789'
    assert response.headers['content-type'] == 'audio/mpeg'
    assert response.headers['accept-ranges'] == 'bytes'

    partial = client.get(url, headers={'Range': 'bytes=3-5'})
    assert partial.status_code == 206
    assert partial.content == b'345'
    assert partial.headers['content-range'] == 'bytes 3-5/10'
    assert partial.headers['content-length'] == '3'

    suffix = client.get(url, headers={'Range': 'bytes=-2'})
    assert suffix.content == b'89'

    head = client.head(url)
    assert head.status_code == 200
    assert head.headers['content-length'] == '10'
    assert head.content == b''

    invalid = client.get(url, headers={'Range': 'bytes=20-'})
    assert invalid.status_code == 416
    assert invalid.headers['content-range'] == 'bytes */10'
