import ipaddress
import socket
from urllib.parse import urlsplit

from django.conf import settings


class DestinationNotAllowed(Exception):
    pass


# NAT64 and 6to4 ranges can embed private IPv4 addresses, so they are never accepted.
_BLOCKED_V6 = [
    ipaddress.ip_network('64:ff9b::/96'),
    ipaddress.ip_network('64:ff9b:1::/48'),
    ipaddress.ip_network('2002::/16'),
]


def _resolve(host, port):
    return socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)


def is_public_ip(ip):
    if ip.version == 6:
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif any(ip in network for network in _BLOCKED_V6):
            return False
    return ip.is_global and not ip.is_multicast


def resolve_public_addresses(host, port):
    """Resolve a hostname and return its addresses only if ALL of them are public."""
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            infos = _resolve(host, port)
        except socket.gaierror:
            raise DestinationNotAllowed('The destination hostname could not be resolved.')
        addresses = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addresses:
        raise DestinationNotAllowed('The destination hostname could not be resolved.')
    for address in addresses:
        if not is_public_ip(address):
            raise DestinationNotAllowed('The destination resolves to a private or reserved address.')
    return addresses


def validate_destination_url(url):
    parts = urlsplit(url)
    development = settings.ALLOW_PRIVATE_DESTINATIONS
    allowed_schemes = {'http', 'https'} if development else {'https'}
    if parts.scheme not in allowed_schemes:
        raise DestinationNotAllowed(
            'Only http and https destinations are allowed.' if development
            else 'Only https:// destinations are allowed.'
        )
    if parts.username or parts.password:
        raise DestinationNotAllowed('The destination URL must not contain credentials.')
    host = parts.hostname
    if not host:
        raise DestinationNotAllowed('The destination URL must include a hostname.')
    try:
        port = parts.port
    except ValueError:
        raise DestinationNotAllowed('The destination URL has an invalid port.')
    port = port or (443 if parts.scheme == 'https' else 80)
    if development:
        return []  # local testing flag: private destinations are allowed
    if port not in (80, 443):
        raise DestinationNotAllowed('Only ports 80 and 443 are allowed.')
    return resolve_public_addresses(host, port)
