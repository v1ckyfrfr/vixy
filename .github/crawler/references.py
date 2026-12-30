"""Fetch the four public reference pages. Never accept a URL from the caller."""
import datetime
import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser

AGENT = 'VixySearchBot'
DESTINATION = 'https://vixy-ai.vercel.app/api/reference-refresh'
PAGES = {
    'iesr.or.id': [
        '/en/indonesia-solar-summit-2025-gotong-royong-for-green-energy/',
        '/en/achieving-the-100-gwp-solar-pv-target-depends-on-regulatory-reform-and-grid-readiness/',
        '/potensi-surya-melimpah-realisasi-plts-100-gwp-bergantung-pada-pembenahan-regulasi-dan-jaringan/',
    ],
    'www.plnnusantarapower.co.id': [
        '/media-relation/press-release/pln-nusantara-power-akselerasi-pembangkit-hijau-plts-terapung-cirata-jadi-tonggak-pengembangan-plts-terapung-skala-besar',
    ],
}
FORBIDDEN = re.compile(r'\b(noindex|noai|none|noarchive|nosnippet|max-snippet(?!\s*:\s*-1(?:\s|,|$)))\b', re.I)


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paragraphs = []
        self.parts = None
        self.title = ''
        self.directives = []
        self.date = None
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta':
            name = (a.get('property') or a.get('name') or '').lower()
            content = a.get('content') or ''
            if name == 'og:title':
                self.title = content[:250]
            if name == 'article:published_time':
                self.date = content[:64]
            if name in ('robots', AGENT.lower()):
                self.directives.append(content)
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a.get('href')
        if tag == 'p':
            self.parts = []
        if tag in ('script', 'style', 'noscript', 'form', 'iframe'):
            self.parts = None

    def handle_data(self, data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'p' and self.parts is not None:
            text = ' '.join(''.join(self.parts).split())
            self.parts = None
            if len(text) >= 45 and text not in self.paragraphs and len(self.paragraphs) < 50:
                self.paragraphs.append(text)


def get(host, path):
    assert host in PAGES and (path == '/robots.txt' or path in PAGES[host])
    # Use only the addresses we just checked. TLS SNI, verification and
    # the HTTP Host header always refer to the original publisher.
    addresses = [ipaddress.ip_address(s[4][0]) for s in socket.getaddrinfo(
        host, 443, type=socket.SOCK_STREAM)]
    if not addresses or any(not ip.is_global or ip.is_multicast for ip in addresses):
        raise ValueError('dns_policy')
    address = min(addresses, key=lambda x: x.version)
    ctx = ssl.create_default_context()
    with socket.create_connection((str(address), 443), timeout=10) as raw:
        with ctx.wrap_socket(raw, server_hostname=host) as sock:
            conn = http.client.HTTPSConnection(host, timeout=10, context=ctx)
            conn.sock = sock
            conn.request('GET', path, headers={'User-Agent': AGENT + '/1.0', 'Connection': 'close'})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ValueError('http_' + str(response.status))
                # robots.txt is only parsed as policy and never indexed.
                robots = path == '/robots.txt'
                if not robots and FORBIDDEN.search(response.getheader('X-Robots-Tag', '')):
                    raise ValueError('restricted')
                if response.headers.get_content_type() != ('text/plain' if robots else 'text/html'):
                    raise ValueError('content_type')
                limit = 512000 if robots else 2000000
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError('size')
                return data.decode('utf-8-sig', 'replace')


def collect(host):
    root = 'https://' + host
    directives = get(host, '/robots.txt')
    if re.search(r'<(?:!doctype html|html|body)\b', directives, re.I):
        raise ValueError('challenge')
    policy = urllib.robotparser.RobotFileParser()
    policy.parse(directives.splitlines())
    delay = max(1, policy.crawl_delay(AGENT) or 0)
    # Fail closed for rules the standard library cannot reliably interpret.
    if delay > 10 or re.search(r'(?im)^\s*disallow\s*:\s*[^#\n]*[*$]', directives):
        raise ValueError('robots_policy')
    records = []
    for path in PAGES[host]:
        url = root + path
        if not policy.can_fetch(AGENT, url):
            raise ValueError('robots_denied')
        time.sleep(delay)
        article = Article()
        article.feed(get(host, path))
        article.close()
        if article.canonical != url or FORBIDDEN.search(' '.join(article.directives)):
            raise ValueError('page_policy')
        content = ' '.join(article.paragraphs)[:20000]
        if len(content) < 150 or not article.title or re.search(
                r'just a moment|access denied|verify you are human', article.title, re.I):
            raise ValueError('thin')
        records.append(dict(url=url, title=article.title, text=content, publishedAt=article.date,
                            indexedAt=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    return records


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def deliver(records):
    # The GitHub identity is short-lived and bound to these exact bytes.
    # A push runs a read-only smoke test. Scheduled delivery starts only
    # when the production endpoint advertises the expected protocol.
    if os.getenv('GITHUB_EVENT_NAME') != 'schedule':
        return 'dry_run'
    client = urllib.request.build_opener(NoRedirect())
    try:
        with client.open(DESTINATION, timeout=15) as check:
            if check.read(100) != b'vixy-references-v1':
                return 'inactive'
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return 'inactive'
        raise
    body = json.dumps({'records': records}, ensure_ascii=False, separators=(',', ':')).encode()
    audience = DESTINATION + '#' + hashlib.sha256(body).hexdigest()
    url = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']
    url += ('&' if '?' in url else '?') + urllib.parse.urlencode({'audience': audience})
    req = urllib.request.Request(url, headers={
        'Authorization': 'Bearer ' + os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    with client.open(req, timeout=10) as response:
        jwt = json.load(response)['value']
    req = urllib.request.Request(DESTINATION, data=body, headers={
        'Authorization': 'Bearer ' + jwt, 'Content-Type': 'application/json'})
    with client.open(req, timeout=40) as response:
        if response.status != 200 or json.load(response).get('accepted') != len(records):
            raise ValueError('not_all_applied')
    return 'accepted'


if __name__ == '__main__':
    rows = []
    summary = []
    for site in PAGES:
        try:
            group = collect(site)
            rows.extend(group)
            status = str(len(group))
        except Exception as error:
            status = type(error).__name__
            if isinstance(error, ValueError) and re.fullmatch(r'[a-z_0-9]{1,26}', str(error)):
                status = str(error)
        summary.append(('IESR' if site == 'iesr.or.id' else 'PLN') + '-' + status)
    try:
        summary.append(deliver(rows) if rows else 'empty')
    except Exception:
        summary.append('delivery_failed')
    print(' '.join(summary))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('summary=' + ' '.join(summary), file=output)
    if len(rows) != sum(map(len, PAGES.values())) or summary[-1] == 'delivery_failed':
        raise SystemExit(1)
