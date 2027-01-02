import logging
import os
from collections import deque
from datetime import datetime, timezone
from pathlib import Path


TRACE = 5
logging.addLevelName(TRACE, 'TRACE')


class SingleLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec='milliseconds')
        message = super().format(record).replace('\r', '\\r').replace('\n', '\\n')
        return f'{timestamp} | {record.levelname:<7} | {record.name} | {message}'


class DailyFileHandler(logging.Handler):
    def __init__(self, directory: Path):
        super().__init__(TRACE)
        self.directory = directory
        self._day = None
        self._stream = None

    def emit(self, record: logging.LogRecord) -> None:
        try:
            day = datetime.fromtimestamp(record.created, timezone.utc).date()
            if day != self._day:
                if self._stream is not None:
                    self._stream.close()
                path = self.directory / f'harmonize-{day.isoformat()}.log'
                self._stream = path.open('a', encoding='utf-8', newline='')
                self._day = day
            self._stream.write(self.format(record) + os.linesep)
            self._stream.flush()
        except Exception:
            self.handleError(record)

    def close(self) -> None:
        if self._stream is not None:
            self._stream.close()
            self._stream = None
        super().close()


class ServerLogger:
    def __init__(self, directory: Path | None = None):
        self.directory = directory or (
            Path(__file__).resolve().parents[2] / 'log'
            if os.name == 'nt' else Path('/var/log/harmonize')
        )
        self._configured = False

    def configure(self) -> None:
        if self._configured:
            return
        self.directory.mkdir(parents=True, exist_ok=True)

        formatter = SingleLineFormatter('%(message)s')
        console = logging.StreamHandler()
        console.setLevel(logging.INFO)
        console.setFormatter(formatter)

        daily = DailyFileHandler(self.directory)
        daily.setFormatter(formatter)

        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(console)
        root.addHandler(daily)

        app_logger = logging.getLogger('harmonize')
        app_logger.handlers.clear()
        app_logger.setLevel(TRACE)
        app_logger.propagate = True

        for name in ('uvicorn', 'uvicorn.error', 'uvicorn.access'):
            uvicorn_logger = logging.getLogger(name)
            uvicorn_logger.handlers.clear()
            uvicorn_logger.propagate = True

        self._configured = True
        app_logger.info('Server logs: %s', self.directory)

    def trace(self, message: str, *args) -> None:
        logging.getLogger('harmonize').log(TRACE, message, *args)

    def recent(self, limit: int) -> list[str]:
        if not self.directory.exists():
            return []
        lines = []
        for path in sorted(self.directory.glob('harmonize-????-??-??.log'), reverse=True):
            remaining = limit - len(lines)
            if remaining <= 0:
                break
            with path.open('r', encoding='utf-8', errors='replace') as stream:
                tail = deque(stream, maxlen=remaining)
            lines.extend(line.rstrip('\r\n') for line in reversed(tail))
        return lines


SERVER_LOG = ServerLogger()
