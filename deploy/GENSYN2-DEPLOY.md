# Hosted API Deployment — VPS Gensyn2 (Ubuntu 22.04)

> Day 3 of the commercial MVP roadmap (GENESIS-PLAN.md §7).
> Target: a public Verigate API instance — `/health`, `/v1/check`, `/v1/public-key` — running under systemd on the operator VPS, with a stable domain to be attached later (nginx/caddy one-liner).

## 1. Prerequisites (already in place)

- Ubuntu 22.04, root access, Node 24, Python 3 venv at `/root/verigate/.venv`
- Repo cloned: `/root/verigate` (branch `main` after PR #91/#92 merges)
- Uvicorn + FastAPI already in `requirements.txt`

## 2. Systemd unit — `deploy/systemd/verigate-api.service`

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
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/v1/public-key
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

> For the first public smoke test with external curl we will temporarily allow anonymous `/health` and `/v1/public-key` (read-only endpoints) while keeping `/v1/check` behind the API key. Domain and TLS attach later via one nginx/caddy line; API responds on port 8000 by IP meanwhile.

## 5. Firewall

```bash
ufw allow 8000/tcp
ufw enable
```

## 6. Domain attach (later, one line)

nginx (example):

```nginx
server {
  server_name api.verigate.io;   # replace with the actual domain
  location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  }
}
```

Then: `certbot --nginx -d api.verigate.io`

## 7. Acceptance (Day 3 done when)

- [ ] `curl http://<server-ip>:8000/health` returns ok from an external network
- [ ] `/v1/public-key` returns the issuer public key
- [ ] `/v1/check` responds 401 without a key, and 200 with the admin key
- [ ] systemd unit restarts the service on crash (kill-test)
- [ ] Domain + TLS attached (when the domain is chosen)
