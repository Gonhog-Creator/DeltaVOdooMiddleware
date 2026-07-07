# DeltaV → Odoo 17 Middleware — Build Plan

## 1. Goal

Build a production-ready middleware server that sits between the DeltaV external system and Odoo 17.

- **External contract**: REST/JSON API consumed by DeltaV (`/v1/...`), plus outbound webhooks/events to DeltaV when Odoo state changes.
- **Internal contract**: XML-RPC/JSON-RPC to Odoo 17 using the native ORM (`execute_kw`).
- **Core responsibility**: authenticate, transform payloads, resolve `external_ref → odoo_id` mappings, handle retries/idempotency, push/pull state changes, and return standardized responses.
- **Primary forward flow**: DeltaV tells Odoo that a payment has been completed.
- **Primary reverse flow**: Odoo tells DeltaV about product completion, inventory changes, and other production/stock events.

## 2. High-level architecture

```
┌─────────────┐     HTTPS/REST/JSON     ┌─────────────────────────┐     XML-RPC/JSON-RPC     ┌─────────────┐
│   DeltaV    │  ─────────────────────> │      Middleware         │  ──────────────────────> │  Odoo 17      │
│  (client)   │                         │  (Flask / Gunicorn)     │                        │  (server)     │
└─────────────┘ <────────────────────── └─────────────────────────┘ <─────────────────────── └─────────────┘
      ↑                 Webhooks/                      │
      │                 Events                         │ SQL
      │                                                v
      │                                       ┌─────────────────┐
      │                                       │  Mapping DB     │
      │                                       │ external_ref    │
      │                                       │   → odoo_id     │
      │                                       └─────────────────┘
      │
      │ Event sources in Odoo:
      │ • mrp.production state changes (done / confirmed)
      │ • stock.move / stock.quant changes
      │ • account.payment posted
      │ • sale.order confirmed
```

## 3. Technology choices

| Layer | Choice | Reason |
|-------|--------|--------|
| Web framework | Flask | Already in the repo; minimal, stable, well-known |
| WSGI server | Gunicorn | Production-ready, multi-worker, multi-process |
| Reverse proxy | Nginx | TLS termination, load balancing, rate limiting |
| Container | Docker | Portable, reproducible, matches middleware diagram |
| Odoo client | `xmlrpc.client` + `requests` | Native, no extra dependencies needed |
| Mapping DB | PostgreSQL (production) / SQLite (local dev) | Mapping table must be persistent and backed up |
| Message queue | Redis (phase 2) | Async retries, webhooks, reconciliation |
| Secrets | Environment variables | No credentials in source code |
| Logs | Structured JSON logging | Observability, traceability |

## 4. External REST API (DeltaV side)

Base URL: `/v1`

### 4.1 Auth & health

- `POST /v1/auth/token` — exchange API key for JWT
- `GET /v1/health` — middleware + Odoo connectivity status

### 4.2 Business entities

- `POST /v1/contacts` — upsert `res.partner`
- `GET /v1/contacts/{external_ref}` — read contact
- `POST /v1/products` — upsert `product.template` + `product.product` variants
- `GET /v1/products/{external_ref}` — read product
- `POST /v1/boms` — upsert `mrp.bom` + `mrp.bom.line`
- `GET /v1/boms/{external_ref}` — read BoM
- `POST /v1/payments` — create `account.payment` + reconcile with `account.move`
- `GET /v1/payments/{external_ref}` — read payment

### 4.3 Reverse endpoints (Odoo → DeltaV)

These allow DeltaV to **pull** current state from Odoo. They can be used for polling until a push webhook is available.

- `GET /v1/status/production-orders/{external_ref}` — consolidated MO status (state, produced qty, reserved components, work orders)
- `GET /v1/status/inventory/{product_external_ref}` — on-hand qty per warehouse/location
- `GET /v1/status/payments/{external_ref}` — payment state and matched invoices

### 4.4 Reverse webhooks (push events from Odoo to DeltaV)

The middleware exposes a small Odoo-facing receiver and can POST events to a configured DeltaV webhook URL.

- `POST /v1/webhooks/odoo` — internal endpoint for Odoo to notify the middleware
- Outbound event types pushed to DeltaV:
  - `production.order.completed` — MO marked as done
  - `production.order.confirmed` — MO confirmed and planned
  - `inventory.updated` — stock move completed (receipt, delivery, production)
  - `payment.posted` — payment confirmed in Odoo
  - `sales.order.confirmed` — sales order validated

### 4.5 Request/response patterns

- All write endpoints are idempotent by `external_ref`.
- `201 Created` on first create, `200 OK` on update.
- All errors return the same envelope:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Descripción legible en español",
    "details": { "field": "información específica" },
    "request_id": "req_a1b2c3d4e5"
  }
}
```

## 5. Internal Odoo adapter

- XML-RPC endpoints: `/xmlrpc/2/common` (auth) and `/xmlrpc/2/object` (ORM calls).
- JSON-RPC alternative: `/jsonrpc` if XML-RPC is blocked.
- Each adapter call executes `execute_kw(model, method, args, kwargs)`.
- Authentication uses Odoo API key (not user password) for security.
- Mapping resolution:
  1. Check local mapping DB for `external_ref`.
  2. If missing, search Odoo by `x_external_id` or `ref` (fallback).
  3. Cache result in mapping DB.

## 6. Mapping database

Table `external_mapping`:

```sql
CREATE TABLE external_mapping (
  id SERIAL PRIMARY KEY,
  entity_type VARCHAR(50) NOT NULL,
  external_ref VARCHAR(255) NOT NULL,
  odoo_id INTEGER NOT NULL,
  odoo_model VARCHAR(100) NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(entity_type, external_ref)
);
```

Supported entity types:

- `contact` → `res.partner`
- `product` → `product.template`
- `product_variant` → `product.product`
- `bom` → `mrp.bom`
- `bom_line` → `mrp.bom.line`
- `payment` → `account.payment`
- `production_order` → `mrp.production`
- `inventory_move` → `stock.move`
- `sales_order` → `sale.order`

## 7. Build phases

### Phase 1 — Foundation (local dev)

1. Move all secrets to environment variables.
2. Create `config.py` with environment-based settings.
3. Create `odoo_client.py` — XML-RPC/JSON-RPC wrapper with health check.
4. Create `mapping.py` — mapping DB abstraction (SQLAlchemy or raw SQL).
5. Create `auth.py` — JWT token generation and validation.
6. Create `errors.py` — standardized error envelope and exception handlers.
7. Create `validators.py` — request payload validation.
8. Add a small SQLite mapping DB for local testing.

### Phase 2 — Core endpoints

1. Implement `POST /v1/auth/token` and `GET /v1/health`.
2. Implement contacts endpoint (`res.partner` upsert/read).
3. Implement products endpoint (`product.template` + variants upsert/read).
4. Implement BoMs endpoint (`mrp.bom` + lines upsert/read).
5. Implement payments endpoint (`account.payment` + reconciliation).
6. Add idempotency logic and mapping persistence.

### Phase 3 — Resilience & observability

1. Add retries with exponential backoff for Odoo calls.
2. Add structured logging with `request_id` propagation.
3. Add rate limiting (Flask-Limiter or Nginx).
4. Add input validation with detailed error messages.
5. Add `x_external_id` fallback lookup in Odoo.
6. Add webhook signature verification and retry logic for outbound events.
7. Add dead-letter queue for failed outbound events.

### Phase 4 — Enterprise deployment

1. Add Docker + Docker Compose for Flask + Nginx + Postgres.
2. Add Gunicorn configuration (workers, timeouts, bind).
3. Add Nginx reverse proxy with TLS.
4. Add PostgreSQL for mapping persistence.
5. Add Redis for caching and async queue.
6. Add health checks and container restart policies.
7. Add a production `.env.example` and deployment README.
8. Add webhook worker container for reliable outbound event delivery.

## 8. Local testing strategy

1. Run Odoo 17 in Docker locally on port `8069`.
2. Run the middleware with Flask dev server on port `5000`.
3. Configure environment variables:

```bash
ODOO_URL=http://localhost:8069
ODOO_DB=odoo_test
ODOO_API_KEY=your_api_key
JWT_SECRET=dev_secret
MAPPING_DB_URL=sqlite:///mapping.db
FLASK_ENV=development
```

4. Use `curl` or Postman to simulate DeltaV:

```bash
# Get token
curl -X POST http://127.0.0.1:5000/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"api_key":"your_api_key"}'

# Create contact
curl -X POST http://127.0.0.1:5000/v1/contacts \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"external_ref":"TEST-001","name":"Test Company","is_company":true,"country_code":"US"}'
```

## 9. Enterprise deployment strategy

- Run the middleware as a Docker container behind Nginx.
- Use 2+ Gunicorn workers for availability.
- Use PostgreSQL for the mapping DB (not SQLite).
- Use Redis for caching and retry queue.
- Run on a server or cloud VM with static IP / domain.
- TLS certificate via Let’s Encrypt or corporate CA.
- Separate environments: `dev`, `staging`, `prod`.
- Backup mapping DB and logs.

## 10. Security checklist

- No hardcoded credentials in source.
- API keys for Odoo, JWT tokens for DeltaV.
- HTTPS only in production.
- Rate limiting on token and write endpoints.
- Input validation and sanitization.
- Least-privilege Odoo user for the middleware.
- Audit logs for every write operation.

## 11. Files to create / modify

### New files

- `config.py`
- `odoo_client.py`
- `mapping.py`
- `auth.py`
- `errors.py`
- `validators.py`
- `routes/contacts.py`
- `routes/products.py`
- `routes/boms.py`
- `routes/payments.py`
- `routes/health.py`
- `routes/webhooks.py`
- `routes/status.py`
- `models.py` (if using SQLAlchemy)
- `Dockerfile`
- `docker-compose.yml`
- `webhook_worker.py`
- `gunicorn.conf.py`
- `.env.example`
- `README.md` (updated)
- `webhooks/README.md` (event contract and retry policy)

### Modified files

- `viewer.py` → split into app factory or keep as entry point.
- `requirements.txt` → add dependencies.
- `sql_connect.py` → keep only for SQL browsing; remove hardcoded credentials.

## 13. Reverse pipeline design details

### Trigger model

Odoo events are captured by one of these mechanisms:

1. **Odoo automated actions** (server actions) — fire on `create`/`write`/`state` change.
2. **Odoo scheduled actions** (cron) — batch-scan changed records every few minutes.
3. **Odoo custom module** — most reliable, but requires Python module development.

For the first version, use **automated actions** on the key models. They POST to `POST /v1/webhooks/odoo` in the middleware.

### Event payload contract (outbound to DeltaV)

```json
{
  "event_type": "production.order.completed",
  "event_id": "evt_123456",
  "timestamp": "2026-07-02T17:00:00Z",
  "external_ref": "MO-EXT-7001",
  "odoo_id": 4521,
  "odoo_model": "mrp.production",
  "data": {
    "product_external_ref": "PROD-1001",
    "quantity": 250,
    "state": "done",
    "produced_qty": 250,
    "date_finished": "2026-07-02T16:55:00Z"
  }
}
```

### Retry policy

- Immediate retry on 5xx/timeout.
- Exponential backoff: 30s, 2min, 5min, 15min, 1h.
- After max retries, move to dead-letter queue.
- Alert on repeated failures.

### Delivery modes

1. **Push** (default) — middleware sends event as soon as it is captured.
2. **Pull fallback** — DeltaV calls `GET /v1/status/production-orders/{external_ref}` if push fails.

## 14. Configuration needed for reverse pipeline

```bash
# Outbound webhook
DELTAV_WEBHOOK_URL=https://deltav.example.com/api/v1/odoo-events
DELTAV_WEBHOOK_SECRET=shared_secret_for_signature

# Events to enable
WEBHOOK_EVENTS=production.order.completed,production.order.confirmed,inventory.updated,payment.posted

# Retry
WEBHOOK_MAX_RETRIES=5
WEBHOOK_RETRY_BACKOFF=exponential
```

## 12. Success criteria

- [ ] Token auth works.
- [ ] Health check reports Odoo connectivity.
- [ ] Contact upsert creates/updates a partner in Odoo.
- [ ] Product upsert creates/updates a product with variants.
- [ ] BoM upsert creates/updates a Bill of Materials.
- [ ] Payment creation reconciles against existing invoices.
- [ ] Mapping table correctly links `external_ref` to `odoo_id`.
- [ ] All errors return the standard envelope.
- [ ] Write endpoints are idempotent.
- [ ] Reverse status endpoints return production and inventory state.
- [ ] Webhook events from Odoo are delivered to DeltaV with retries.
- [ ] Middleware runs locally end-to-end with test Odoo.
- [ ] Dockerized version runs with Postgres + Nginx + Redis.
