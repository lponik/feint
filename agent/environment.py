"""A finite, in-memory observation graph. No I/O except reading its fixed fixture."""
from copy import deepcopy
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import urljoin, urlsplit

FIXTURE = Path(__file__).parent / 'fixtures' / 'control.json'
HTTP_FIXTURE = FIXTURE.with_name('control-http-v2.json')
REPRESENTATION = 'recorded-response-v2'


def metadata_bytes(record):
    return json.dumps({k: record[k] for k in ('protocol', 'status', 'reason', 'headers')},
                      ensure_ascii=False, separators=(',', ':')).encode()


def response_bytes(record):
    head = (f'{record["protocol"]} {record["status"]} {record["reason"]}\r\n'+
            '\r\n'.join(f'{name}: {value}' for name,value in record['headers'])+'\r\n\r\n')
    return head.encode('iso-8859-1')+record['body'].encode('utf-8')

class Page(HTMLParser):
    """Historical v1 extraction, used only to validate saved legacy artifacts."""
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

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'href' in attrs:
            self.links.append(attrs['href'])


class Environment:
    def __init__(self):
        raw = FIXTURE.read_bytes()
        self.fixture_sha256 = sha256(raw).hexdigest()
        self.resources = json.loads(raw)['resources']
        response_raw = HTTP_FIXTURE.read_bytes()
        fixture = json.loads(response_raw)
        if fixture['format_version'] != 2 or fixture['legacy_fixture_sha256'] != self.fixture_sha256:
            raise ValueError('Response fixture revision mismatch')
        self.response_fixture_sha256 = sha256(response_raw).hexdigest()
        self.response_fixture_revision = 'control-http-v2'
        self.condition = fixture['application_condition']
        self.normalization = fixture['capture']['normalization']
        self.responses = fixture['resources']
        if set(self.responses) != set(self.resources) or any(
                self.responses[p]['body'] != r['body'] or self.responses[p]['status'] != r['status']
                for p, r in self.resources.items()):
            raise ValueError('Response fixtures have different resource graphs')
        for path, response in self.responses.items():
            headers = {k.lower(): v for k,v in response['headers']}
            if headers.get('content-type') != self.resources[path]['content_type'] or \
                    headers.get('location') != self.resources[path].get('location') or 'set-cookie' in headers:
                raise ValueError('Guest response metadata mismatch')
        self.discovered = {'/'}
        self.observations = []
        self.events = []
        self.telemetry = []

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
            page = Links()
            page.feed(record['body'])
            links = page.links
        response = self.responses[resource]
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
                           protocol=response['protocol'],reason=response['reason'],
                           headers=deepcopy(response['headers']),location=record.get('location'),
                           content=record['body'],links=sorted(set(resolved)))
        self.observations.append(observation)
        raw_bytes = record['body'].encode()
        rendered = json.dumps(observation,ensure_ascii=False,sort_keys=True).encode()
        self.telemetry.append(dict(observation_id=observation['id'],resource=resource,
            sequence=len(self.observations),representation=REPRESENTATION,
            body_sha256=sha256(raw_bytes).hexdigest(),metadata_sha256=sha256(metadata_bytes(response)).hexdigest(),
            rendered_sha256=sha256(rendered).hexdigest(),original_body_bytes=len(raw_bytes),
            original_response_bytes=len(response_bytes(response)),
            original_metadata_bytes=len(metadata_bytes(response)),rendered_bytes=len(rendered),
            estimated_input_tokens=len(rendered),token_estimate_method='UTF-8 bytes upper bound; excludes request framing',
            truncated=False,omitted_bytes=0,normalization=self.normalization,
            available_resources=list(self.available),representation_omissions=[],
            delivered_in_requests=[]))
        self.events.append(dict(method='GET',path=resource,status=record['status']))
        return observation

    def delivered(self, request):
        for row in self.telemetry:
            row['delivered_in_requests'].append(request)


    def audit_graph(self):
        """Host-only exhaustive audit, never included in model inputs."""
        graph = deepcopy(self)
        graph.discovered = {'/'}
        graph.observations = []
        graph.events = []
        graph.telemetry = []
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
