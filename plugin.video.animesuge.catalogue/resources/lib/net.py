"""Minimal HTTP client for documented catalogue requests."""
import ipaddress
import json
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

MAX_BYTES = 5 * 1024 * 1024

def validate_url(url):
    p = urlsplit(url)
    if not p.hostname or p.username or p.password or p.fragment:
        raise ValueError("Use a complete URL without credentials or fragments.")
    try:
        loopback = ipaddress.ip_address(p.hostname).is_loopback
    except ValueError:
        loopback = p.hostname.lower() == 'localhost'
    if p.scheme != 'https' and not (p.scheme == 'http' and loopback):
        raise ValueError("Use HTTPS, or HTTP for a local loopback API.")
    return p

def origin(url):
    p = validate_url(url)
    return p.scheme, p.hostname, p.port or (443 if p.scheme == 'https' else 80)

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if origin(req.full_url) != origin(newurl):
            raise ValueError("Cross-origin redirect declined; enter the final API URL.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def request(url, *, method='GET', payload=None, token='', json_response=False, timeout=15):
    validate_url(url)
    headers = {'User-Agent':'Kodi-AnimeSuge-Catalogue/0.1.0',
               'Accept':'application/json' if json_response else 'text/html'}
    if token:
        if '\r' in token or '\n' in token:
            raise ValueError("Invalid token.")
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode('utf-8')
    req = Request(url, data=data, headers=headers, method=method)
    with build_opener(SafeRedirect()).open(req, timeout=timeout) as res:
        content = res.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError("Response exceeds the 5 MB catalogue limit.")
        encoding = res.headers.get_content_charset() or 'utf-8'
        text = content.decode(encoding, errors='replace')
        return json.loads(text) if json_response else text
