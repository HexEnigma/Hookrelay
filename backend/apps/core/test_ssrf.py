import pytest

from apps.core.ssrf import DestinationNotAllowed, validate_destination_url


def test_public_https_destination_is_allowed():
    validate_destination_url('https://hooks.example.com/webhook')


@pytest.mark.parametrize('ip', [
    '127.0.0.1', '10.0.0.5', '192.168.1.10', '172.16.0.1', '169.254.169.254',
    '100.64.0.1', '0.0.0.0', '::1', 'fe80::1', 'fc00::1', '::ffff:127.0.0.1', '64:ff9b::7f00:1',
])
def test_hostnames_resolving_to_non_public_addresses_are_rejected(fake_dns, ip):
    fake_dns['internal.example.com'] = [ip]
    with pytest.raises(DestinationNotAllowed):
        validate_destination_url('https://internal.example.com/hook')


def test_one_private_address_among_public_ones_is_enough_to_reject(fake_dns):
    fake_dns['mixed.example.com'] = ['93.184.216.34', '10.0.0.1']
    with pytest.raises(DestinationNotAllowed):
        validate_destination_url('https://mixed.example.com/hook')


@pytest.mark.parametrize('url', [
    'https://127.0.0.1/hook',
    'https://[::1]/hook',
    'https://169.254.169.254/latest/meta-data',
    'http://hooks.example.com/hook',
    'https://user:pass@hooks.example.com/hook',
    'https://hooks.example.com:8080/hook',
    'ftp://hooks.example.com/hook',
    'https:///nohost',
])
def test_unsafe_destination_urls_are_rejected(url):
    with pytest.raises(DestinationNotAllowed):
        validate_destination_url(url)


def test_development_flag_allows_localhost(settings):
    settings.ALLOW_PRIVATE_DESTINATIONS = True
    validate_destination_url('http://localhost:8000/hook')
