import asyncio
import json
import logging
from urllib.parse import parse_qs, urlsplit

import pytest

from harmonize.config.harmonizeconfig import HarmonizeConfig
from harmonize.scrape import piratebay


def test_existing_config_uses_example_placeholder(tmp_path):
    config_path = tmp_path / 'config.json'
    config_path.write_text('{}', encoding='utf-8')

    assert HarmonizeConfig(config_path).piratebay_base_url == 'https://your-piratebay-mirror.example'


def test_example_placeholder_requires_configuration(monkeypatch):
    monkeypatch.setattr(
        piratebay.HARMONIZE_CONFIG,
        'piratebay_base_url',
        'https://your-piratebay-mirror.example',
    )

    with pytest.raises(ValueError, match='Set piratebay-base-url'):
        piratebay._piratebay_base_url()


def test_search_uses_configured_site_url(monkeypatch):
    requested = []

    async def fake_get(url, headers):
        requested.append(url)
        return 200, '<html><table><tr><th>Results</th></tr></table></html>'

    monkeypatch.setattr(piratebay.HARMONIZE_CONFIG, 'piratebay_base_url', 'https://example.org/')
    monkeypatch.setattr(piratebay, 'get', fake_get)

    assert asyncio.run(piratebay._piratebay_search_page('ubuntu', 2)) == []
    assert requested == ['https://example.org/search/ubuntu/2/99/0']


def test_base_url_rejects_homepage_path(monkeypatch):
    monkeypatch.setattr(
        piratebay.HARMONIZE_CONFIG,
        'piratebay_base_url',
        'https://mirror.example/index.html',
    )

    with pytest.raises(ValueError, match='without a page path'):
        piratebay._piratebay_base_url()


def test_thepiratebay_uses_javascript_search_api(monkeypatch):
    requested = []

    async def fake_get(url, headers):
        requested.append(url)
        return 200, json.dumps([{
            'id': '123',
            'name': 'Example & test',
            'info_hash': 'a' * 40,
            'seeders': '12',
            'leechers': '3',
            'size': '1073741824',
            'added': '1704067200',
        }])

    monkeypatch.setattr(piratebay.HARMONIZE_CONFIG, 'piratebay_base_url', 'https://thepiratebay.org')
    monkeypatch.setattr(piratebay, 'get', fake_get)

    results = asyncio.run(piratebay.piratebay_search('star wars', True))

    assert requested == ['https://apibay.org/q.php?q=star+wars&cat=0']
    assert len(results) == 1
    assert results[0].name == 'Example & test'
    magnet_params = parse_qs(urlsplit(results[0].magnet_link).query)
    assert magnet_params['xt'] == [f'urn:btih:{"a" * 40}']
    assert magnet_params['dn'] == ['Example & test']
    assert magnet_params['tr'][0] == 'udp://tracker.opentrackr.org:1337'
    assert len(magnet_params['tr']) == 13
    assert results[0].number_seeders == 12
    assert results[0].number_leechers == 3
    assert results[0].size == '1.0 GiB'
    assert results[0].date_posted == '2024-01-01'


def test_thepiratebay_no_results_sentinel(monkeypatch):
    async def fake_get(url, headers):
        return 200, '[{"id":"0","name":"No results returned"}]'

    monkeypatch.setattr(piratebay.HARMONIZE_CONFIG, 'piratebay_base_url', 'https://thepiratebay.org')
    monkeypatch.setattr(piratebay, 'get', fake_get)

    assert asyncio.run(piratebay.piratebay_search('nothing')) == []


def test_thepiratebay_logs_http_failure_under_mirror_name(monkeypatch, caplog):
    async def fake_get(url, headers):
        return 403, 'blocked'

    monkeypatch.setattr(piratebay.HARMONIZE_CONFIG, 'piratebay_base_url', 'https://thepiratebay.org')
    monkeypatch.setattr(piratebay, 'get', fake_get)

    with caplog.at_level(logging.ERROR), pytest.raises(ValueError, match='HTTP 403'):
        asyncio.run(piratebay.piratebay_search('star wars'))

    assert any(
        record.name == 'harmonize.scrape.piratebay.thepiratebay_org'
        and 'Search failed' in record.message
        for record in caplog.records
    )


def test_thepiratebay_rejects_unexpected_response(monkeypatch):
    async def fake_get(url, headers):
        return 200, '<html>Enable JS</html>'

    monkeypatch.setattr(piratebay.HARMONIZE_CONFIG, 'piratebay_base_url', 'https://thepiratebay.org')
    monkeypatch.setattr(piratebay, 'get', fake_get)

    with pytest.raises(ValueError, match='invalid JSON'):
        asyncio.run(piratebay.piratebay_search('star wars'))


def test_legacy_parser_keeps_fields_from_the_same_row():
    html = '''<table>
      <tr><td>Video</td><td><a href="/torrent/1">Broken</a>
        <span class="detDesc">Uploaded 01-02 2024, Size 1.0 GiB</span></td>
        <td>1</td><td>2</td></tr>
      <tr><td>Video</td><td><a href="/torrent/2">Working</a>
        <a href="magnet:?xt=urn:btih:abc">Magnet</a>
        <span class="detDesc">Uploaded 03-04 2024, Size 2.0 GiB</span></td>
        <td>3</td><td>4</td></tr>
    </table>'''

    results = piratebay._parse_legacy_search_page(html, logging.getLogger('test.mirror'))

    assert len(results) == 1
    assert results[0].name == 'Working'
    assert results[0].magnet_link == 'magnet:?xt=urn:btih:abc'
    assert results[0].number_seeders == 3
    assert results[0].date_posted == '03-04 2024'
