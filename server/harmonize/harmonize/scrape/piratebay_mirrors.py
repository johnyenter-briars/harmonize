import json
import logging
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode

from harmonize.defs.magnetlink import MagnetLinkSearchResult

# Apibay returns an info hash but no magnet URL. These announce URLs are present
# in thepiratebay.org's rendered magnet links; include them when rebuilding one.
_THEPIRATEBAY_TRACKERS = (
    'udp://tracker.opentrackr.org:1337',
    'udp://open.stealth.si:80/announce',
    'udp://tracker.torrent.eu.org:451/announce',
    'udp://tracker.bittor.pw:1337/announce',
    'udp://public.popcorn-tracker.org:6969/announce',
    'udp://tracker.dler.org:6969/announce',
    'udp://exodus.desync.com:6969',
    'udp://open.demonii.com:1337/announce',
    'udp://glotorrents.pw:6969/announce',
    'udp://tracker.coppersurfer.tk:6969',
    'udp://torrent.gresille.org:80/announce',
    'udp://p4p.arenabg.com:1337',
    'udp://tracker.internetwarriors.net:1337',
)


def _magnet_link(info_hash: str, name: str) -> str:
    magnet = f'magnet:?xt=urn:btih:{info_hash}&dn={quote(name)}'
    return magnet + ''.join(f'&tr={quote(tracker, safe="")}' for tracker in _THEPIRATEBAY_TRACKERS)


class ThePirateBayParser:
    # thepiratebay.org renders search results with JavaScript. Fetching search.php
    # from Python only returns an empty HTML shell, so request the same Apibay
    # endpoint that the page's JavaScript calls and parse its JSON instead.
    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def search_url(self, query: str) -> str:
        return f'https://apibay.org/q.php?{urlencode({"q": query, "cat": 0})}'

    def parse(self, body: str) -> list[MagnetLinkSearchResult]:
        try:
            entries = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError('Apibay returned invalid JSON') from exc
        if not isinstance(entries, list):
            raise ValueError('Apibay returned a non-list response')
        if len(entries) == 1 and isinstance(entries[0], dict) and str(entries[0].get('id')) == '0':
            return []

        self.logger.debug('Apibay returned %s entries', len(entries))
        results = []
        for index, entry in enumerate(entries):
            try:
                if not isinstance(entry, dict):
                    raise ValueError('expected an object')
                name = entry['name']
                info_hash = entry['info_hash']
                seeders = int(entry['seeders'])
                leechers = int(entry['leechers'])
                size = int(entry['size'])
                added = int(entry['added'])
                if not isinstance(name, str) or not name.strip():
                    raise ValueError('empty name')
                if not isinstance(info_hash, str) or not re.fullmatch(r'[0-9a-fA-F]{40}', info_hash):
                    raise ValueError('invalid info hash')
                if min(seeders, leechers, size, added) < 0:
                    raise ValueError('negative numeric field')
                date_posted = datetime.fromtimestamp(added, timezone.utc).date().isoformat()
            except (KeyError, TypeError, ValueError, OverflowError, OSError) as exc:
                raise ValueError(f'Invalid Apibay result at index {index}: {exc}') from exc

            results.append(MagnetLinkSearchResult(
                magnet_link=_magnet_link(info_hash, name),
                number_seeders=seeders,
                number_leechers=leechers,
                name=name,
                number_downloads=None,
                size=_format_size(size),
                date_posted=date_posted,
            ))
        return results


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if value < 1024 or unit == 'TiB':
            return f'{value:.1f} {unit}'
        value /= 1024
    raise AssertionError('Unreachable size unit')
