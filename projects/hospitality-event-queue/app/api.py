"""Local-only HTTP demo API and status dashboard."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID
from app import broker, storage
from app.domain import ValidationError, make_event

log = logging.getLogger('event-api')
MAX_BODY = 4096

def submit(payload, publisher=broker.publish):
    event = make_event(payload)
    publisher(event)
    return {'event_id': event['event_id'], 'status': 'queued', 'status_url': f"/events/{event['event_id']}"}

class Handler(BaseHTTPRequestHandler):
    def respond(self, status, body, kind='application/json; charset=utf-8'):
        content = json.dumps(body).encode() if not isinstance(body, bytes) else body
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/':
            return self.respond(200, Path(__file__).with_name('dashboard.html').read_bytes(), 'text/html; charset=utf-8')
        if path == '/health':
            return self.respond(200, {'status': 'api_ready'})
        if path == '/events':
            return self.respond(200, {'events': storage.recent()})
        if path.startswith('/events/'):
            try:
                event_id = str(UUID(path.rsplit('/', 1)[-1]))
            except ValueError:
                return self.respond(400, {'error': 'Invalid event ID.'})
            receipt = storage.get(event_id)
            return self.respond(200 if receipt else 404, receipt or {'status': 'not_processed_or_unknown'})
        self.respond(404, {'error': 'Not found.'})

    def do_POST(self):
        if urlsplit(self.path).path != '/events':
            return self.respond(404, {'error': 'Not found.'})
        if self.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
            return self.respond(415, {'error': 'Use application/json.'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 1 <= size <= MAX_BODY:
                return self.respond(413, {'error': 'Body must be between 1 and 4096 bytes.'})
            payload = json.loads(self.rfile.read(size))
            result = submit(payload)
            return self.respond(202, result)
        except (ValidationError, ValueError, UnicodeError) as exc:
            return self.respond(400, {'error': str(exc) if isinstance(exc, ValidationError) else 'Invalid JSON.'})
        except Exception:
            log.exception('Event publication failed')
            return self.respond(503, {'error': 'Broker could not confirm publication. Try again later.'})

def main():
    logging.basicConfig(level=logging.INFO)
    storage.init()
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()

if __name__ == '__main__':
    main()
