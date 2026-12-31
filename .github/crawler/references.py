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
import sys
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


def get(host, path, route=None):
    route = {} if route is None else route
    try:
        return fetch(host, path, route)
    except (ssl.SSLEOFError, ConnectionResetError):
        # One compatibility retry for a closed TLS transport. A certificate
        # error, HTTP refusal, or robots decision must never enter this path.
        if path != '/robots.txt':
            raise
        time.sleep(1)
        return fetch(host, path, route, compat=True)


def resolve(host, failed=None):
    addresses = [ipaddress.ip_address(s[4][0]) for s in socket.getaddrinfo(
        host, 443, type=socket.SOCK_STREAM)]
    if not addresses or any(not ip.is_global or ip.is_multicast or ip.is_reserved
                            or getattr(ip, 'ipv4_mapped', None) for ip in addresses):
        raise ValueError('dns_policy')
    # On the sole pre-HTTP retry prefer another advertised address in
    # the same address family. Never retry an HTTP or certificate refusal.
    return min(addresses, key=lambda x: (x.version, x == failed))


def fetch(host, path, route, compat=False):
    if host not in PAGES or (path != '/robots.txt' and path not in PAGES[host]):
        raise ValueError('url_policy')
    # Reuse the public address and verified TLS settings that actually
    # returned robots.txt. The route lives only for this publisher visit.
    robots = path == '/robots.txt'
    if host in route:
        address, ctx = route[host]
    else:
        address = resolve(host, route.get('failed'))
        ctx = ssl.create_default_context()
        ctx.set_alpn_protocols(['http/1.1'])
        if compat:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2

    def open_connection():
        conn = http.client.HTTPSConnection(host, timeout=10, context=ctx)
        # Never let http.client resolve again outside the public-IP check.
        conn.auto_open = False
        with socket.create_connection((str(address), 443), timeout=10) as raw:
            conn.sock = ctx.wrap_socket(raw, server_hostname=host)
        return conn

    # PLN has one article. When the publisher permits keep-alive, avoid a
    # second TLS handshake after robots. A stale idle connection may be
    # reopened once on the verified route, only before an HTTP response.
    reuse = robots and host == 'www.plnnusantarapower.co.id'
    headers = {'User-Agent': AGENT + '/1.0', 'Connection': 'keep-alive' if reuse else 'close'}
    conn = route.pop('connection', None)
    try:
        if conn is not None:
            try:
                conn.request('GET', path, headers=headers)
                response = conn.getresponse()
            except (ConnectionResetError, BrokenPipeError, ssl.SSLEOFError, http.client.NotConnected):
                conn.close()
                conn = None
        if conn is None:
            try:
                conn = open_connection()
                conn.request('GET', path, headers=headers)
                response = conn.getresponse()
            except (ssl.SSLEOFError, ConnectionResetError):
                if robots:
                    route['failed'] = address
                raise
        with response as response:
            if response.status != 200:
                raise ValueError('http_' + str(response.status))
            if not robots and FORBIDDEN.search(response.getheader('X-Robots-Tag', '')):
                raise ValueError('restricted')
            if response.headers.get_content_type() != ('text/plain' if robots else 'text/html'):
                raise ValueError('content_type')
            limit = 512000 if robots else 2000000
            data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError('size')
            declared = response.getheader('Content-Length', '')
            if isinstance(declared, str) and declared and (not declared.isdecimal() or int(declared) != len(data)):
                raise ValueError('incomplete_body')
            if robots:
                route[host] = address, ctx
                if reuse and not response.will_close and conn.sock is not None:
                    route['connection'] = conn
                    conn = None
            return data.decode('utf-8-sig', 'replace')
    finally:
        if conn is not None:
            conn.close()


class Withdrawn(ValueError):
    def __init__(self, url):
        super().__init__('withdrawn')
        self.url = url


def collect(host):
    route = {}
    try:
        return collect_pages(host, route)
    finally:
        if 'connection' in route:
            route.pop('connection').close()


def collect_pages(host, route):
    root = 'https://' + host
    directives = get(host, '/robots.txt', route)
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
            raise Withdrawn(url)
        time.sleep(delay)
        article = Article()
        try:
            article.feed(get(host, path, route))
        except ValueError as exc:
            if str(exc) in ('http_404', 'http_410', 'restricted'):
                raise Withdrawn(url) from exc
            raise
        article.close()
        if FORBIDDEN.search(' '.join(article.directives)):
            raise Withdrawn(url)
        if article.canonical != url:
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


def receiver_status():
    client = urllib.request.build_opener(NoRedirect())
    try:
        with client.open(DESTINATION, timeout=15) as check:
            return 'ready' if check.read(100) == b'vixy-references-v1' else 'protocol_mismatch'
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 404:
            return 'receiver_404'
        raise


def deliver(records):
    if os.getenv('GITHUB_EVENT_NAME') != 'schedule':
        return 'dry_run'
    status = receiver_status()
    if status != 'ready' or not records:
        return status if status != 'ready' else 'empty'
    if post({'records': records}).get('accepted') != len(records):
        raise ValueError('not_all_applied')
    return 'accepted'


def post(payload):
    if os.getenv('GITHUB_EVENT_NAME') != 'schedule':
        raise ValueError('schedule_only')
    client = urllib.request.build_opener(NoRedirect())
    body = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode()
    if len(body) > 192 * 1024:
        raise ValueError('oversize_delivery')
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
        if response.status != 200:
            raise ValueError('delivery_status')
        return json.loads(response.read(8192))


def report(summary):
    line = ' '.join(summary)
    print(line)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('summary=' + line, file=output)


def scheduled():
    # Preflight before visiting publishers. A missing receiver must not
    # consume their request budget or silently discard observations.
    try:
        status = receiver_status()
        if status != 'ready':
            raise ValueError(status)
        plan = post({'action': 'plan'})
        hosts = plan.get('due')
        if (not isinstance(hosts, list) or not isinstance(plan.get('checkedAt'), str) or
                any(host not in PAGES for host in hosts) or len(set(hosts)) != len(hosts)):
            raise ValueError('invalid_plan')
    except Exception as exc:
        report(['preflight-' + failure(exc)])
        raise SystemExit(1)
    summary = []
    ok = True
    for host, paths in PAGES.items():
        label = 'PLN' if host.startswith('www.pln') else 'IESR'
        if host not in hosts:
            summary.append(label + '-not_due')
            continue
        try:
            rows = collect(host)
        except Exception as exc:
            reason = failure(exc)
            ok = False
            summary.append(label + '-' + reason)
            if reason in ('ECONNRESET', 'http_403'):
                try:
                    if post({'action': 'failure', 'host': host, 'reason': reason,
                             'checkedAt': plan['checkedAt']}).get('deferred') is not True:
                        raise ValueError('not_deferred')
                except Exception as err:
                    summary.append(label + '-defer-' + failure(err))
            continue
        try:
            if len(rows) != len(paths) or post({'records': rows}).get('accepted') != len(paths):
                raise ValueError('not_all_applied')
            summary.append(label + '-accepted-' + str(len(rows)))
        except Exception as exc:
            ok = False
            summary.append(label + '-delivery-' + failure(exc))
    report(summary)
    if not ok:
        raise SystemExit(1)


def failure(error):
    if isinstance(error, urllib.error.HTTPError):
        error.close()
        return 'http_' + str(error.code)
    if isinstance(error, (ssl.SSLEOFError, ConnectionResetError, BrokenPipeError)):
        return 'ECONNRESET'
    if isinstance(error, ValueError) and re.fullmatch(r'[a-z_0-9]{1,26}', str(error)):
        return str(error)
    return type(error).__name__


def sandbox(host):
    # This mode has no GitHub credentials or delivery capability. The
    # enclosing cron job validates the entire publisher before publishing.
    if host not in PAGES:
        raise SystemExit(2)
    try:
        result = {'records': collect(host)}
    except Withdrawn as exc:
        result = {'failure': 'withdrawn', 'url': exc.url}
    except Exception as exc:
        result = {'failure': failure(exc)}
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))


def main():
    rows = []
    summary = []
    for site in PAGES:
        try:
            group = collect(site)
            rows.extend(group)
            status = str(len(group))
        except Exception as error:
            status = failure(error)
        summary.append(('IESR' if site == 'iesr.or.id' else 'PLN') + '-' + status)
    try:
        summary.append(deliver(rows))
    except Exception:
        summary.append('delivery_failed')
    report(summary)
    expected = 'accepted' if os.getenv('GITHUB_EVENT_NAME') == 'schedule' else 'dry_run'
    if len(rows) != sum(map(len, PAGES.values())) or summary[-1] != expected:
        raise SystemExit(1)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--sandbox':
        sandbox(sys.argv[2])
    elif len(sys.argv) == 1 and os.getenv('GITHUB_EVENT_NAME') == 'schedule':
        scheduled()
    elif len(sys.argv) == 1:
        main()
    else:
        raise SystemExit(2)
