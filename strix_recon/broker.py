"""Explicit route policy for read-only loopback observations, shared by children."""
import http.client
import ipaddress
import time
from urllib.parse import urlsplit


class Broker:
    def __init__(self, origin, routes, *, timeout=5, max_bytes=262144):
        parsed = urlsplit(origin)
        if (parsed.scheme != 'http' or parsed.username or parsed.password or
                parsed.query or parsed.fragment or parsed.path not in ('', '/')):
            raise ValueError('Expected plain loopback HTTP origin')
        if not ipaddress.ip_address(parsed.hostname).is_loopback:
            raise ValueError('Only literal loopback addresses permitted')
        self.host, self.port = parsed.hostname, parsed.port or 80
        self.origin = f'http://{parsed.netloc}'
        self.routes = frozenset(routes)
        if not self.routes or any(not self._path(p) for p in self.routes):
            raise ValueError('Invalid reviewed route policy')
        if timeout <= 0 or max_bytes <= 0:
            raise ValueError('Invalid transport limits')
        self.timeout, self.max_bytes = timeout, max_bytes
        self.observations = []

    @staticmethod
    def _path(path):
        return (isinstance(path, str) and path.startswith('/') and
                not path.startswith('//') and
                all(c.isascii() and (c.isalnum() or c in '/-_.') for c in path) and
                all(part not in ('.', '..') for part in path.split('/')))

    def get(self, resource, *, remaining_seconds):
        # No redirects, cookies, credentials, environment proxies or DNS lookup.
        if isinstance(resource, str) and resource.startswith(self.origin + '/'):
            parsed = urlsplit(resource)
            if parsed.query or parsed.fragment or parsed.username or parsed.password:
                raise PermissionError('URL contains unsupported components')
            resource = parsed.path
        if resource not in self.routes or not self._path(resource):
            raise PermissionError('Resource outside reviewed read-only policy')
        if remaining_seconds <= 0:
            raise TimeoutError('Deadline exceeded')
        deadline = time.monotonic() + min(self.timeout, remaining_seconds)
        conn = http.client.HTTPConnection(self.host, self.port,
                                          timeout=min(self.timeout, remaining_seconds))
        try:
            conn.request('GET', resource, headers={'Connection': 'close'})
            response = conn.getresponse()
            chunks = []
            size = 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Observation deadline exceeded')
                if conn.sock:
                    conn.sock.settimeout(remaining)
                chunk = response.read1(min(65536, self.max_bytes + 1 - size))
                if not chunk:
                    break
                chunks.append(chunk)
                size += len(chunk)
                if size > self.max_bytes:
                    raise ValueError('Response exceeds observation bound')
            protocol = {9: 'HTTP/0.9', 10: 'HTTP/1.0', 11: 'HTTP/1.1'}.get(
                response.version, f'HTTP/{response.version/10:.1f}' if isinstance(response.version, int) else 'HTTP/unknown')
            observation = dict(id=f'E{len(self.observations)+1}', resource=resource,
                               status=response.status, reason=response.reason,
                               protocol=protocol, headers=response.getheaders(),
                               content=b''.join(chunks).decode('utf-8', errors='replace'))
            self.observations.append(observation)
            return observation
        finally:
            conn.close()
