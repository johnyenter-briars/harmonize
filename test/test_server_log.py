import logging
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from harmonize.config.logconfig import DailyFileHandler, ServerLogger, SingleLineFormatter
from harmonize.router import logs


def test_daily_files_and_recent_entries(tmp_path):
    handler = DailyFileHandler(tmp_path)
    handler.setFormatter(SingleLineFormatter('%(message)s'))

    for day, message in [(1, 'first'), (1, 'second\nline'), (2, 'third')]:
        record = logging.LogRecord('harmonize', logging.INFO, __file__, 1, message, (), None)
        record.created = datetime(2026, 1, day, tzinfo=timezone.utc).timestamp()
        handler.handle(record)
    handler.close()

    assert sorted(path.name for path in tmp_path.iterdir()) == [
        'harmonize-2026-01-01.log', 'harmonize-2026-01-02.log'
    ]
    recent = ServerLogger(tmp_path).recent(2)
    assert 'third' in recent[0]
    assert 'second\\nline' in recent[1]
    assert len(recent) == 2


def test_logs_endpoint_limit(tmp_path, monkeypatch):
    (tmp_path / 'harmonize-2026-01-01.log').write_text('first\nsecond\nthird\n', encoding='utf-8')
    monkeypatch.setattr(logs, 'SERVER_LOG', ServerLogger(tmp_path))
    app = FastAPI()
    app.include_router(logs.router)

    with TestClient(app) as client:
        response = client.get('/api/logs?limit=2')
        assert response.status_code == 200
        assert response.json()['value'] == ['third', 'second']
        assert client.get('/api/logs?limit=1001').status_code == 422
