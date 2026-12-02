# Hosted API Deployment — VPS Gensyn2 (Ubuntu 22.04)

> Day 3+4 of the commercial MVP roadmap (GENESIS-PLAN.md §7).
> Target: a public Verigate API instance — `/health`, `/v1/check`, `/v1/public-key` — running under systemd on the operator VPS, with a stable domain to be attached later (nginx/caddy one-liner).

## 1. Prerequisites (already in place)

- Ubuntu 22.04, root access, Node 24, Python 3 venv at `/root/verigate/.venv`
- Repo cloned: `/root/verigate` (branch `main` after PR #91/#92 merges)
- Uvicorn + FastAPI already in `requirements.txt`

## 2. Systemd unit — `deploy/systemd/verigate-api.service`

The API runs on **port 8001** (port 8000 is held by the operator's own
agent-farm webhook bot and must not be touched — PR #95). The unit starts
`scripts/run_hosted_api.py`, which wraps `api.main:app` with the
per-tenant RateLimitMiddleware (fail-closed; off unless
`VERIGATE_RATE_LIMITS` is set).

```ini
[Unit]
Description=Verigate Hosted API (authorization layer for agentic payments)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/verigate
EnvironmentFile=/root/verigate/.env
ExecStart=/root/verigate/.venv/bin/python scripts/run_hosted_api.py
Restart=always
RestartSec=5
# Hardening
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/root/verigate/data /root/verigate/keys
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

## 3. Install steps (operator, on Gensyn2)

```bash
cd /root/verigate
git pull origin main

# unit
cp deploy/systemd/verigate-api.service.example /etc/systemd/system/verigate-api.service
systemctl daemon-reload
systemctl enable --now verigate-api
systemctl status verigate-api

# smoke test
curl -s http://127.0.0.1:8001/health
curl -s http://127.0.0.1:8001/v1/public-key
```

## 4. API-key bootstrap (first boot)

On first start the API generates:
- issuer Ed25519 keypair at `keys/issuer.key` / `issuer.pub` (if missing)
- an initial admin API key at `data/api_keys.json` — shown in the journal once:

```bash
journalctl -u verigate-api -n 50 | grep "API_KEY"
```

> The key is printed **once** at first boot. Store it immediately (password manager). It never enters git.

## 4b. Production env flags (from Dockerfile defaults; set in .env)

```
VERIGATE_ENV=production
VERIGATE_REQUIRE_AUTH=1
VERIGATE_REQUIRE_SIGNED_INTENT=1
VERIGATE_REQUIRE_ENCRYPTED_KEY=1
```

> Note on route access: only `/health`, `/v1/public-key`,
> `/v1/governance/public-key`, `POST /v1/verify` and
> `POST /v1/evidence/manifest/verify` are public (unauthenticated, see
> `api/auth.py` PUBLIC_ROUTES). `/v1/check` is **not** anonymous and stays
> behind the API key — deny-by-default. This matches the code; the earlier
> note about a temporarily anonymous `/v1/check` was inaccurate and is
> removed. Domain and TLS attach later via one nginx/caddy line; the API
> responds on port 8001 by IP meanwhile.

## 5. Rate limits (Day 4)

Per-tenant token buckets in `.env` (fail-closed: a malformed value denies
all non-public requests; the launcher refuses to start on an invalid
value):

```
VERIGATE_RATE_LIMITS={"default": {"burst": 60, "refill_per_minute": 60}}
```

Public routes are never rate-limited (auditor availability). A tenant with
no explicit entry is denied when limits are enabled — configure each
tenant deliberately.

Smoke test:

```bash
# default tenant, burst 2 for the test
VERIGATE_RATE_LIMITS='{"default": {"burst": 2, "refill_per_minute": 2}}'
# three rapid requests: 200, 200, 429 with Retry-After
```

## 6. Firewall

```bash
ufw allow 8001/tcp
ufw enable
```

## 7. Domain attach (later, one line)

nginx (example):

```nginx
server {
  server_name api.verigate.io;   # replace with the actual domain
  location / {
    proxy_pass http://127.0.0.1:8001;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  }
}
```

Then: `certbot --nginx -d api.verigate.io`

## 8. Acceptance (Day 3+4 done when)

- [ ] `curl http://<server-ip>:8001/health` returns ok from an external network
- [ ] `/v1/public-key` returns the issuer public key
- [ ] `/v1/check` responds 401 without a key, and 200 with the admin key
- [ ] With `VERIGATE_RATE_LIMITS` set, a burst beyond the limit gets 429 + Retry-After; `/health` stays unlimited
- [ ] systemd unit restarts the service on crash (kill-test)
- [ ] Domain + TLS attached (when the domain is chosen)