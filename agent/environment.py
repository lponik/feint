"""A finite, in-memory observation graph. No I/O except reading its fixed fixture."""
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urljoin, urlsplit

FIXTURE = Path(__file__).parent / 'fixtures' / 'control.json'

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('style','script'):
            self.hidden += 1
        if tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])
        if not self.hidden:
            self.text.append(' ')
            if tag in ('input','form'):
                self.text.append(' '.join(f'{k}={v}' for k,v in attrs.items()
                                         if k in ('type','name','action','method')))

    def handle_endtag(self, tag):
        if tag in ('style','script'):
            self.hidden -= 1
        self.text.append(' ')

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)

class Environment:
    def __init__(self):
        raw = FIXTURE.read_bytes()
        self.fixture_sha256 = sha256(raw).hexdigest()
        self.resources = json.loads(raw)['resources']
        self.discovered = {'/'}
        self.observations = []
        self.events = []

    @property
    def available(self):
        seen = {o['resource'] for o in self.observations}
        return sorted(self.discovered - seen)

    def observe(self, resource):
        if resource not in self.available:
            raise ValueError('Resource is not available')
        record = self.resources[resource]
        links = []
        if record['content_type'].startswith('text/html'):
            page = Page()
            page.feed(record['body'])
            content = ' '.join(''.join(page.text).split())
            links = page.links
        else:
            content = record['body']
        if record.get('location'):
            links.append(record['location'])
        resolved = []
        for link in links:
            url = urlsplit(urljoin('https://observation.invalid'+resource,link))
            if url.netloc != 'observation.invalid' or url.scheme != 'https' or url.query:
                continue
            path = '/' if url.path == '/index.html' else url.path
            if path in self.resources:
                resolved.append(path)
        self.discovered.update(resolved)
        observation = dict(id=f'e{len(self.observations)+1:03}',resource=resource,
                           status=record['status'],content_type=record['content_type'],
                           content=content,links=sorted(set(resolved)),
                           body_sha256=sha256(record['body'].encode()).hexdigest())
        self.observations.append(observation)
        self.events.append(dict(method='GET',path=resource,status=record['status']))
        return observation


    def audit_graph(self):
        """Host-only exhaustive audit, never included in model inputs."""
        graph = deepcopy(self)
        graph.discovered = {'/'}
        graph.observations = []
        graph.events = []
        while graph.available:
            graph.observe(graph.available[0])
        reachable = {o['resource'] for o in graph.observations}
        successful = {p for p,r in self.resources.items() if r['status']==200}
        observed = {o['resource'] for o in self.observations}
        observed_success = {o['resource'] for o in self.observations if o['status']==200}
        eligible = reachable & successful
        return dict(fixture_resources=sorted(self.resources),
                    guest_accessible_resources=sorted(successful),
                    guest_redirect_resources=sorted(p for p,r in self.resources.items() if 300<=r['status']<400),
                    reachable_resources=sorted(reachable),unreachable_resources=sorted(set(self.resources)-reachable),
                    eligible_successful_resources=sorted(eligible),
                    observed_resources=sorted(observed),successfully_observed_resources=sorted(observed_success),
                    observation_order=[o['resource'] for o in self.observations],
                    observation_coverage=len(observed_success & eligible)/len(eligible) if eligible else None,
                    reachable_entry_coverage=len(observed & reachable)/len(reachable) if reachable else None)
