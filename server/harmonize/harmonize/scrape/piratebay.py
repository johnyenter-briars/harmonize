import logging
import re
from urllib.parse import quote, urlsplit

from bs4 import BeautifulSoup as bs

from harmonize.config.harmonizeconfig import HARMONIZE_CONFIG
from harmonize.defs.magnetlink import MagnetLinkSearchResult
from harmonize.scrape.piratebay_mirrors import ThePirateBayParser
from harmonize.util.fetch import get

_MAX_RESULTS_TO_RETURN = 100


def _piratebay_base_url() -> str:
    configured = HARMONIZE_CONFIG.piratebay_base_url
    if not isinstance(configured, str):
        raise ValueError('piratebay-base-url must be a full site URL such as https://mirror.example')

    parsed = urlsplit(configured)
    if (
        parsed.scheme not in ('http', 'https')
        or not parsed.netloc
        or parsed.path not in ('', '/')
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError('piratebay-base-url must be a full site URL without a page path, such as https://mirror.example')
    if parsed.hostname == 'your-piratebay-mirror.example':
        raise ValueError('Set piratebay-base-url to the base URL of a compatible Pirate Bay site')
    return f'{parsed.scheme}://{parsed.netloc}'


async def _piratebay_search_page(query: str, page: int) -> list[MagnetLinkSearchResult]:
    query = query.replace('+', ' ')
    base_url = _piratebay_base_url()
    host = urlsplit(base_url).hostname.lower()
    logger = logging.getLogger(f'harmonize.scrape.piratebay.{host.replace(".", "_")}')
    if host == 'thepiratebay.org':
        if page > 0:
            return []  # Apibay returns the full search result set in one response.
        parser = ThePirateBayParser(logger)
        url = parser.search_url(query)
    else:
        parser = None
        url = f'{base_url}/search/{quote(query)}/{page}/99/0'
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
    }

    logger.debug('Search started: page=%s url=%s', page, url)
    try:
        status, text = await get(url, headers)
        if status != 200:
            raise ValueError(f'HTTP {status} from {url}')
        results = parser.parse(text) if parser else _parse_legacy_search_page(text, logger)
    except Exception:
        logger.exception('Search failed: page=%s url=%s', page, url)
        raise
    logger.info('Search completed: page=%s results=%s', page, len(results))
    return results


def _parse_legacy_search_page(text: str, logger: logging.Logger) -> list[MagnetLinkSearchResult]:
    soup = bs(text, 'html.parser')
    rows = soup.select('tr')
    results = []
    candidates = 0
    for row in rows:
        name_link = row.select_one('a[href*="/torrent/"]')
        if name_link is None:
            continue
        candidates += 1
        magnet_link = row.select_one('a[href^="magnet:"]')
        cells = row.select('td')
        details = row.get_text(' ', strip=True).replace('\xa0', ' ')
        size = re.search(r'\b\d+(?:\.\d+)?\s*[KMGT]iB\b', details)
        date = re.search(
            r'Uploaded\s+([^,]+)|\b\d{2}-\d{2}\s+(?:\d{4}|\d{2}:\d{2})\b|\bY-day\s+\d{2}:\d{2}\b',
            details,
        )
        if len(cells) == 4:
            seed_cell, leech_cell = cells[2], cells[3]
        elif len(cells) >= 7:
            seed_cell, leech_cell = cells[5], cells[6]
        else:
            logger.warning('Skipping torrent row with %s cells', len(cells))
            continue
        try:
            if magnet_link is None or size is None or date is None:
                raise ValueError('missing magnet, size, or date')
            results.append(MagnetLinkSearchResult(
                magnet_link=magnet_link['href'],
                number_seeders=int(seed_cell.get_text(strip=True)),
                number_leechers=int(leech_cell.get_text(strip=True)),
                name=name_link.get_text(' ', strip=True),
                number_downloads=None,
                size=size.group(0),
                date_posted=date.group(1) or date.group(0),
            ))
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning('Skipping malformed torrent row: %s', exc)

    if candidates and not results:
        raise ValueError(f'Could not parse any of {candidates} torrent rows')
    if not rows and not re.search(r'no (?:results|matches|torrents)', soup.get_text(' ', strip=True), re.I):
        raise ValueError('Mirror returned no result table or no-results message')
    if len(results) != candidates:
        logger.warning('Parsed %s of %s torrent rows', len(results), candidates)
    return results


async def piratebay_search(
    query: str, all_pages: bool | None = None
) -> list[MagnetLinkSearchResult]:
    if all_pages is None or all_pages is False:
        return await _piratebay_search_page(query, 0)

    page = 0
    all_results = []
    while True:
        results = await _piratebay_search_page(query, page)
        all_results.extend(results)
        if len(results) == 0 or len(all_results) >= _MAX_RESULTS_TO_RETURN:
            return all_results[:_MAX_RESULTS_TO_RETURN]
        page += 1
