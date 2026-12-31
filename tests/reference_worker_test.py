"""Offline contract tests for the GitHub and Sandbox reference collector."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import ssl
import unittest
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError


class ReferenceWorkerTest(unittest.TestCase):
    def setUp(self):
        worker = Path(__file__).resolve().parents[1] / '.github/crawler/references.py'
        self.w = runpy.run_path(str(worker))['main'].__globals__

    def test_missing_receiver_fails_schedule_even_with_full_collection(self):
        client = Mock()
        client.open.side_effect = HTTPError(self.w['DESTINATION'], 404, '', {}, io.BytesIO())
        self.addCleanup(client.open.side_effect.close)
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'schedule'}, clear=True), \
                patch('urllib.request.build_opener', return_value=client), \
                patch.dict(self.w, collect=lambda host: self.w['PAGES'][host]), \
                contextlib.redirect_stdout(io.StringIO()) as log:
            with self.assertRaises(SystemExit) as stop:
                self.w['main']()
            self.assertEqual(stop.exception.code, 1)
            self.assertEqual(log.getvalue().strip(), 'IESR-3 PLN-1 receiver_404')
            client.open.assert_called_once_with(self.w['DESTINATION'], timeout=15)

    def test_no_delivery_on_manual_runs_or_to_preview(self):
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'workflow_dispatch'}, clear=True), \
                patch('urllib.request.build_opener', side_effect=AssertionError):
            self.assertEqual(self.w['deliver']([{}]), 'dry_run')
        with patch.dict(os.environ, {'GITHUB_EVENT_NAME': 'schedule'}, clear=True), \
                patch('urllib.request.build_opener') as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = b'vixy-references-preview-v1'
            self.assertEqual(self.w['deliver']([{}]), 'protocol_mismatch')
            self.assertEqual(opener.call_count, 1)

    def test_only_one_retry_for_reset_during_robots(self):
        with patch('time.sleep'), patch.dict(self.w, fetch=Mock(side_effect=[ssl.SSLEOFError(), 'ok'])):
            self.assertEqual(self.w['get']('iesr.or.id', '/robots.txt'), 'ok')
            self.w['fetch'].assert_called_with('iesr.or.id', '/robots.txt', {}, compat=True)
        for error in (ValueError('http_403'), ssl.SSLCertVerificationError()):
            with patch.dict(self.w, fetch=Mock(side_effect=error)):
                with self.assertRaises(type(error)):
                    self.w['get']('iesr.or.id', '/robots.txt')
                self.assertEqual(self.w['fetch'].call_count, 1)

    def test_pln_article_uses_the_verified_robots_route_only_for_this_visit(self):
        host = 'www.plnnusantarapower.co.id'
        path, = self.w['PAGES'][host]
        route = {}
        with patch('time.sleep'), patch('socket.getaddrinfo') as dns, \
                patch('socket.create_connection') as connect, \
                patch('ssl.create_default_context') as context, \
                patch('http.client.HTTPSConnection') as http:
            dns.side_effect = [[(None,)*4 + ((addr,443),)] for addr in ('1.1.1.1','8.8.8.8','127.0.0.1')]
            first = Mock()
            first.wrap_socket.side_effect = ssl.SSLEOFError()
            verified = context.return_value
            context.side_effect = [first,verified]
            response = http.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.headers.get_content_type.side_effect = ['text/plain','text/html']
            response.getheader.return_value = ''
            response.read.side_effect = [b'User-agent: *',b'article']
            self.assertEqual(self.w['get'](host, '/robots.txt', route), 'User-agent: *')
            self.assertEqual(self.w['get'](host, path, route), 'article')
            self.assertEqual(dns.call_count, 2)
            self.assertEqual(connect.call_args_list[1:], [call(('8.8.8.8',443), timeout=10)] * 2)
            self.assertEqual(verified.maximum_version, ssl.TLSVersion.TLSv1_2)
            self.assertEqual(verified.wrap_socket.call_args_list,
                             [call(connect.return_value.__enter__.return_value, server_hostname=host)] * 2)
            with self.assertRaisesRegex(ValueError, 'dns_policy'):
                self.w['get'](host, '/robots.txt', {})
            self.assertEqual(connect.call_count, 3)

    def test_retry_prefers_another_advertised_public_address_without_relaxing_policy(self):
        host = 'www.plnnusantarapower.co.id'
        answers = [(None,)*4 + ((addr,443),) for addr in ('1.1.1.1','8.8.8.8')]
        with patch('socket.getaddrinfo', return_value=answers):
            first = self.w['resolve'](host)
            self.assertEqual(str(first), '1.1.1.1')
            self.assertEqual(str(self.w['resolve'](host, first)), '8.8.8.8')
            answers.append((None,)*4 + (('127.0.0.1',443),))
            with self.assertRaisesRegex(ValueError, 'dns_policy'):
                self.w['resolve'](host, first)

    def test_pln_reuses_live_socket_and_reopens_only_if_idle_connection_dropped(self):
        host = 'www.plnnusantarapower.co.id'
        for mode in ('reuse', 'reset', 'denied', 'withdrawn'):
            with self.subTest(mode=mode), patch('socket.getaddrinfo', return_value=[
                    (None,)*4 + (('1.1.1.1',443),)]) as dns, patch('time.sleep'), \
                    patch('socket.create_connection') as connect, patch('ssl.create_default_context'), \
                    patch('http.client.HTTPSConnection') as http:
                conn = http.return_value
                response = conn.getresponse.return_value
                res = response.__enter__.return_value
                res.will_close = False
                res.status = 200
                res.getheader.return_value = ''
                res.headers.get_content_type.side_effect = ['text/plain','text/html']
                res.read.side_effect = [b'User-agent: *\nDisallow: /' if mode == 'withdrawn'
                                        else b'User-agent: *', b'article']
                if mode == 'withdrawn':
                    with self.assertRaises(self.w['Withdrawn']):
                        self.w['collect'](host)
                    conn.close.assert_called_once()
                    self.assertEqual(conn.request.call_count, 1)
                    continue
                route = {}
                self.w['get'](host, '/robots.txt', route)
                self.assertIs(route['connection'], conn)
                if mode == 'reset':
                    conn.getresponse.side_effect = [ConnectionResetError(), response]
                if mode == 'denied':
                    res.status = 403
                    with self.assertRaisesRegex(ValueError, 'http_403'):
                        self.w['get'](host, self.w['PAGES'][host][0], route)
                else:
                    self.assertEqual(self.w['get'](host, self.w['PAGES'][host][0], route), 'article')
                self.assertNotIn('connection', route)
                self.assertEqual(dns.call_count, 1)
                self.assertEqual(connect.call_count, 2 if mode == 'reset' else 1)
                self.assertEqual(conn.request.call_count, 3 if mode == 'reset' else 2)
                self.assertEqual(conn.close.call_count, connect.call_count)

    def test_sandbox_cannot_change_hosts_or_keep_withdrawn_articles(self):
        with self.assertRaises(SystemExit):
            self.w['sandbox']('other.example.org')
        with patch.dict(self.w, get=Mock(return_value='User-agent: *\nDisallow: /')):
            with self.assertRaises(self.w['Withdrawn']):
                self.w['collect']('iesr.or.id')
            self.w['get'].assert_called_once_with('iesr.or.id', '/robots.txt', {})



    def test_schedule_fails_closed_before_reading_publishers(self):
        for status in ('receiver_404', 'protocol_mismatch', 'ready'):
            with patch.dict(self.w, receiver_status=lambda: status, post=lambda data: {
                    'due': ['other.example.org'], 'checkedAt': '2026-01-01T00:00:00Z'},
                    collect=Mock(side_effect=AssertionError)), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as stop:
                    self.w['scheduled']()
                self.assertEqual(stop.exception.code, 1)
                self.w['collect'].assert_not_called()

    def test_schedule_keeps_a_good_group_when_the_sibling_resets(self):
        iesr, pln = self.w['PAGES']
        checked = '2026-12-20T00:00:00Z'
        post = Mock(side_effect=[{'due': [iesr, pln], 'checkedAt': checked},
                                 {'accepted': 3}, {'deferred': True}])
        collect = Mock(side_effect=[self.w['PAGES'][iesr], ConnectionResetError()])
        with patch.dict(self.w, receiver_status=lambda: 'ready', post=post, collect=collect), \
                contextlib.redirect_stdout(io.StringIO()) as log:
            with self.assertRaises(SystemExit):
                self.w['scheduled']()
        self.assertEqual(post.call_args_list, [call({'action': 'plan'}),
            call({'records': self.w['PAGES'][iesr]}),
            call({'action': 'failure', 'host': pln, 'reason': 'ECONNRESET', 'checkedAt': checked})])
        self.assertIn('IESR-accepted-3 PLN-ECONNRESET', log.getvalue())

    def test_tls_loopback_collector(self):
        """Exercise the HTTP client and TLS handshake without publisher traffic."""
        import http.server
        import socket
        import subprocess
        import tempfile
        import threading

        host = 'www.plnnusantarapower.co.id'
        path, = self.w['PAGES'][host]
        requests = []

        class Website(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def do_GET(self):
                requests.append((self.path, self.client_address))
                robots = self.path == '/robots.txt'
                data = (b'User-agent: *\nAllow: /' if robots else (
                    '<meta property="og:title" content="Solar plant report">'
                    '<link rel="canonical" href="https://' + host + path + '">'
                    '<p>' + 'Researchers monitored power output at a floating solar power plant. ' * 4 + '</p>'
                ).encode())
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain' if robots else 'text/html')
                self.send_header('Content-Length', str(len(data)))
                if not robots or self.server.close_after_robots:
                    self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(data)

        with tempfile.TemporaryDirectory() as tmp:
            key, cert = (str(Path(tmp) / f) for f in ('key.pem', 'cert.pem'))
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                '-subj', '/CN=' + host, '-addext', 'subjectAltName=DNS:' + host, '-keyout', key,
                '-out', cert], check=True, capture_output=True, timeout=15)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            trust = ssl.create_default_context(cafile=cert)
            connect = socket.create_connection
            with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Website) as server:
                server.socket = context.wrap_socket(server.socket, server_side=True)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch('socket.create_connection', side_effect=lambda *a, **kw:
                               connect(server.server_address, timeout=5)), \
                            patch.dict(self.w, resolve=lambda *_: '192.0.2.1'), \
                            patch('ssl.create_default_context', return_value=trust), patch('time.sleep'):
                        for close in (False, True):
                            requests.clear()
                            server.close_after_robots = close
                            rows = self.w['collect'](host)
                            self.assertEqual(rows[0]['url'], 'https://' + host + path)
                            self.assertEqual([r[0] for r in requests], ['/robots.txt', path])
                            self.assertEqual(len(set(r[1] for r in requests)), 2 if close else 1)
                finally:
                    server.shutdown()
                    thread.join(5)


if __name__ == '__main__':
    unittest.main()
