# Hospitality Event Queue

A small **personal learning demo** of asynchronous hospitality-system integrations. It illustrates how an incoming, synthetic property-management-system event can be accepted by an HTTP API, delivered through RabbitMQ and processed by a separate worker. No Intouriste, Flaster or other employer source code, credentials, guest records, reservations or production data are included.

**Stack:** Python · RabbitMQ · Docker · Docker Compose · SQLite · Git · GitHub Actions · GitLab CI

## Architecture

```mermaid
flowchart LR
    A[Demo dashboard / HTTP client] -->|POST /events| B[Python API]
    B -->|Persistent message + publisher confirm| Q[RabbitMQ durable queue]
    Q -->|Manual acknowledgement| W[Python worker]
    W -->|Unique event ID| S[(SQLite receipt store)]
    S -->|GET /events| B
    Q -->|Rejected malformed event| D[Dead-letter queue]
```

- Publisher confirms: HTTP 202 is returned only if the broker confirms publication.
- Durable queues and persistent messages; worker manual acknowledgment occurs after storage succeeds.
- Redeliveries with the same message ID are idempotent at the receipt store.
- Invalid messages are rejected to a dead-letter queue. Temporary storage errors leave the message unacknowledged for redelivery.
- API accepts only synthetic identifier fields. A small dashboard publishes and tracks demonstration events.

## Run locally

Requirements: Docker Engine/Desktop and Docker Compose v2. The broker management UI and API bind to localhost. Demo credentials in `.env.example` must **never** be used in production.

```sh
cp .env.example .env
# Windows PowerShell: Copy-Item .env.example .env
docker compose up -d --build --wait
python scripts/smoke.py
```

Open http://127.0.0.1:8080 for the demo dashboard and http://127.0.0.1:15672 for RabbitMQ Management (the values in `.env`).

```sh
curl -X POST http://127.0.0.1:8080/events \
  -H 'Content-Type: application/json' \
  -d '{"event_type":"reservation.created","reference":"DEMO-1001","source":"demo-pms"}'
curl http://127.0.0.1:8080/events
```

`GET /events/<event_id>` returns a persisted receipt or 404 until that event is processed (or if the identifier is unknown). `GET /health` checks API availability, not broker connectivity. `docker compose logs -f worker` shows acknowledgments. `docker compose down` stops the demo while keeping local volumes. To discard all synthetic demo data only: `docker compose down -v`.

## Test and CI

```sh
python -m unittest discover -s tests -v
```

Unit tests validate payloads, confirmed publication behavior, idempotent storage, invalid-message dead-letter behavior and manual acknowledgment ordering. The GitHub Actions workflow includes a Compose integration smoke test; GitLab CI executes the broker-free unit tests without requiring a privileged runner. Run the smoke test locally where Docker is installed before presenting the demo as tested end to end.

## Scope and limitations

This intentionally small project is for learning and portfolio demonstration; it is not production infrastructure or a real PMS integration. It does not claim actual deployment or production RabbitMQ experience. It uses a shared SQLite volume, not a scalable database or transactional outbox; retried HTTP requests have different event IDs. It has no authentication/TLS and must not be exposed publicly. Production designs would add authentication, TLS, robust backoff, monitoring, a database/outbox, event schema versioning, and policy-driven retry/dead-letter handling.

Initial implementation prepared with AI assistance for Mohamed El Aouad's personal learning portfolio. Review, run, and understand the code before discussing it with recruiters.
