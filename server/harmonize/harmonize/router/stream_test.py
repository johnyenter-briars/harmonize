"""Small, authenticated HTTP range test for MAUI playback."""

import logging
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

router = APIRouter(prefix='/api/stream-test')
logger = logging.getLogger('harmonize')

_DEFAULT_FILE = Path(__file__).resolve().parents[4] / 'stream_test_haunted_dolls_house.mp3'
_tokens: dict[str, datetime] = {}
_chunk_size = 64 * 1024


def _file_path() -> Path:
    return Path(os.environ.get('HARMONIZE_STREAM_TEST_FILE', str(_DEFAULT_FILE)))


def _require_file() -> Path:
    path = _file_path()
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f'Stream test file missing: {path}')
    return path


def _check_token(token: str) -> None:
    expires = _tokens.get(token)
    if expires is None or expires <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail='Playback token expired or invalid')


def _byte_range(value: str | None, size: int) -> tuple[int, int, bool]:
    if not value:
        return 0, size - 1, False

    if not value.startswith('bytes=') or ',' in value:
        raise HTTPException(status_code=416, headers={'Content-Range': f'bytes */{size}'})

    try:
        first, last = value[6:].split('-', 1)
        if not first and not last:
            raise ValueError
        if first:
            start = int(first)
            end = int(last) if last else size - 1
        else:
            suffix = int(last)
            if suffix <= 0:
                raise ValueError
            start = max(0, size - suffix)
            end = size - 1
        if start < 0 or start >= size or end < start:
            raise ValueError
        return start, min(end, size - 1), True
    except ValueError as exc:
        raise HTTPException(status_code=416, headers={'Content-Range': f'bytes */{size}'}) from exc


def _read_file(path: Path, start: int, end: int):
    remaining = end - start + 1
    sent = 0
    try:
        with path.open('rb') as source:
            source.seek(start)
            while remaining:
                chunk = source.read(min(_chunk_size, remaining))
                if not chunk:
                    break
                sent += len(chunk)
                remaining -= len(chunk)
                yield chunk
    finally:
        logger.info('Stream test sent %d bytes of %d requested', sent, end - start + 1)


@router.post('/session')
def create_session():
    _require_file()
    now = datetime.now(UTC)
    for token, expiry in list(_tokens.items()):
        if expiry <= now:
            _tokens.pop(token, None)
    token = secrets.token_urlsafe(32)
    expiry = now + timedelta(minutes=30)
    _tokens[token] = expiry
    return {'token': token, 'expiresAtUtc': expiry.isoformat()}


@router.api_route('/audio', methods=['GET', 'HEAD'])
def stream_audio(
    request: Request,
    token: str = Query(...),
    range_header: str | None = Header(default=None, alias='Range'),
):
    _check_token(token)
    path = _require_file()
    size = path.stat().st_size
    start, end, partial = _byte_range(range_header, size)
    headers = {
        'Accept-Ranges': 'bytes',
        'Content-Length': str(end - start + 1),
        'Cache-Control': 'no-store',
    }
    if partial:
        headers['Content-Range'] = f'bytes {start}-{end}/{size}'
    status = 206 if partial else 200
    logger.info('Stream test %s range=%s status=%d', request.method, range_header, status)
    if request.method == 'HEAD':
        return Response(status_code=status, headers=headers, media_type='audio/mpeg')
    return StreamingResponse(
        _read_file(path, start, end),
        status_code=status,
        headers=headers,
        media_type='audio/mpeg',
    )
