import asyncio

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
        return 200, '<html></html>'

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
