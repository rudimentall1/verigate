# Hosted API Deployment — VPS Gensyn2 (Ubuntu 22.04)

> Day 3 of the commercial MVP roadmap (GENESIS-PLAN.md §7).
> Target: a public Verigate API — `/health`, `/v1/check`, `/v1/public-key` — under systemd, with a stable domain to be attached later.

## 1. Prerequisites (already in place)

- Ubuntu 22.04, root, Node 24, venv at `/root/verigate/.venv`
- Repo at `/root/verigate` (branch `main`, post PR #91/#92)
- FastAPI + uvicorn already in `requirements.txt`

## 2. Auth model (actual, per `api/auth.py` — read the code, not guesses)

- **Public (no auth):** `GET /health`, `GET /v1/public-key`, `GET /v1/governance/public-key`, `POST /v1/verify`, `POST /v1/evidence/manifest/verify`
- **Everything else: deny by default.** `VERIGATE_REQUIRE_AUTH=1` (set) → 401 unless a valid `Authorization: Bearer <key>` / `X-API-Key` header is presented and matches an entry in `VERIGATE_API_KEYS` (comma-separated; plain or `sha256:<hex>` digests; constant-time comparison).
- **Tenant mode (optional, Day 4):** `VERIGATE_TENANT_API_KEYS` (JSON `{"tenant_id": "key"}` or sha256 digests) + `X-Tenant-Id` header — a key for tenant A is rejected with **403** on tenant B (cross-tenant isolation already enforced in `api/tenancy.py`).
- Insecure dev bypass requires **both** `VERIGATE_ENV=development` and `VERIGATE_ALLOW_INSECURE_DEV_MODE=1` — production runs neither.

## 3. Operator key bootstrap (generate locally, store in `.env` only)

```bash
cd /root/verigate
python3 - <<'EOF'
import secrets
key = secrets.token_urlsafe(32)
print(key)
EOF
```

Put it in `/root/verigate/.env` (never git):

```
VERIGATE_API_KEYS=<generated-key>
VERIGATE_ENV=production
VERIGATE_REQUIRE_AUTH=1
```

**Store the key in a password manager immediately.** Keys live in the environment (read per request), not in the database — rotating means editing `.env` + `systemctl restart verigate-api`. Rotation recommended at first production hardening.

## 4. Systemd unit — `deploy/systemd/verigate-api.service.example`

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
ExecStart=/root/verigate/.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/root/verigate/data /root/verigate/keys
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

## 5. Install + smoke test (Gensyn2)

```bash
cd /root/verigate && git pull origin main
cp deploy/systemd/verigate-api.service.example /etc/systemd/system/verigate-api.service
systemctl daemon-reload
systemctl enable --now verigate-api
systemctl status verigate-api

curl -s http://127.0.0.1:8000/allowlists | head -c 400   # 401 without key (deny by default)
curl -s http://127.0.0.1:8000/health                       # public
curl -s http://127.0.0.1:8000/v1/public-key                # public
curl -s -H "Authorization: Bearer $(grep VERIGATE_API_KEYS .env | cut -d= -f2)" http://127.0.0.1:8000/v1/check -X POST -H "Content-Type: application/json" -d '{}'
```

## 6. Firewall

```bash
ufw allow 8000/tcp
ufw enable
```

§7 domain attach and §8 acceptance unchanged (one nginx/caddy line + certbot; Day 3 done when external `/health` answers, `/v1/check` is 401 without key / 200 with key, systemd restarts on kill-test).
