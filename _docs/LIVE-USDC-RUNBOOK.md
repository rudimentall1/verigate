# Operator Runbook — First Live USDC Transfer (Base Sepolia)

> **Статус:** готов к исполнению оператором. **Создан:** 2026-12-01.
> **Цель:** закрыть последний P0-критерий из `PROJECT_CONTEXT.md` и `GENESIS-PLAN.md §0`: один одобренный низкоценный USDC-перевод на Base Sepolia с on-chain подтверждением и независимой верификацией подписанного execution receipt.
> **Правило:** приватный ключ кошелька никогда не попадает в репозиторий. Только локальный `.env` вне git / secrets хостинга.

---

## 0. Параметры перевода (зафиксированы)

| Параметр | Значение |
|---|---|
| Сеть | Base Sepolia (chain_id **84532**) |
| Токен | USDC (контракт должен быть в allowlist `enforcement/networks.py` — см. §2) |
| Отправитель | `0x1429906b663608DB6aDeAb8F975B47aFbbe8c68C` (EIP-7702 delegated account) |
| Получатель | Отправитель сам себе (`0x1429...c68C`) — self-transfer: минимальный риск, не жжём токены, история переводов остаётся чистой |
| Сумма | **0.01 USDC** (10000 base units) |
| Газ | ETH на кошельке ≈0.0214 ETH — достаточно |
| Цель | Получить tx hash + signed execution receipt + on-chain подтверждение → зафиксировать в `GENESIS-PLC-PLAN.md`... (см. примечание ниже) |

## 1. Предусловия (оператор)

```bash
# .env (вне git!) — переменные для скрипта
BASE_SEPOLIA_RPC=https://sepolia.base.org          # public RPC Base Sepolia
WALLET_PRIVATE_KEY=0x...                            # ключ только в .env, вне репозитория
```

- [ ] `.env` с `BASE_SEPOLIA RPC` и `WALLET_PRIVATE_KEY` создан локально (вне git).
- [ ] Node.js ≥18 с установленными зависимостями (`package.json` — ethers).
- [ ] Python окружение с зависимostями `requirements.txt`.

## 2. Проверка allowlist контракта USDC на Base Sepolia

Перед переводом: убедиться, что используемый USDC-контракт зарегистрирован в `enforcement/networks.py` (`base-sepolia`, chain ID 84532, allowlist токенов). Если нет — добавить (commit в `release/commercial-foundation`).

**USDC на Base Sepolia (официальный):** `0x036CbD53842c54166Cb414D569998F1C951537eF` (Circle native USDC.e? — нет: это native USDC на Base Sepolia, эмитированный Circle).

## 3. Пошаговый протокол

### Шаг 1 — Выпуск Authorization (Verigate)
```bash
# Авторизация платежа через Verigate API: запрос → policy → ALLOW → one-time Authorization
# Используйте существующий demo-скрипт: demo_execution.py / demo_evm_execution.py как шаблон.
# Сохраните подписанную ExecutionAuthorization в JSON (напр. data/pilot_auth.json).
```

### Шаг  enforcement — ExecutionRouter
```bash
 Внимание! Router потребляет nonce до broadcast: проверьте, что авторизация была получена через ALLOW (не подписана вручную), не истекла, replay-защита активна.
`` Шаг 3 — Broadcast (скрипт)
```bash
# scripts/send_usdc_base_sepolia.mjs (см. §4) — читает .env, валидирует chain_id, подписывает, отправляет.
```

### Шаг 4 — On-chain подтверждение
```bash
# Подождать 1-2 блока. П Transfer через Blockscout API:
curl -s "https://base-sepolia.blockscout.com/api/v2/transactions/{tx_hash}" | jq '{status, block_number, from, to, value, hash}'
# Успех = status: "ok" AND USDC Transfer event в логах (ERC-20 Transfer). Проверить через:
curl -s "https://base-sepolia0x036CbD53842c54166Cb414D569998F1C951537eF/logs?address=...&topic0=0xddd..." ...
```

### Шаг 4b — Независимая верификация receipt
```bash
# Подпись Verigate (Ed25519) проверяется оффлайн-верификатором без доверия серверу:
python -m core.offline_verifier --receipt data/pilot_receipt.json --public-key keys/issuer.pub
```
Offline verifier уже в ядре (`core/offline_verifier.py`) — использует его CLI/библиотечный интерфейс (точный вызов см. в `cli.py`).

```

### Шаг 5 — Фиксация результата в чекпоинте
Записать в `GENESIS-PLAN.md §0` (checkpoint): дата, tx hash, получатель, сумма, результат проверки on-chain, результат независимой вер фиксикации receipt.

## 4. Новый скрипт `scripts/send_usdc_base_sepolia.mjs` (commit в release-ветку)

Скрипт должен:
1. Читать `.env` (RPC, приватный ключ).
2. Валидировать chain_id **84532** до и после подключения к RPC (`getNetwork`).
- [ ] 3. Проверять, что получатель — владелец отправителя (self-transfer) и сумма ≤ 0.01 USDC в base units.
4. Verify chain_id of the signed Authorization matches 8452 before signing (tamper-binding: EIP-7702 delegator may override `validate`, so chain_id match is mandatory).
5. Verify the tx binds to the exact ERC-20 calldata from the Authorization: selector `a9059cbb`, payee, amount (10000 units), token contract — exact match against the Authorization's bound `evm_transaction` field (tamper-binding before broadcast).
5. Verify the one-time Authorization nonce has not been consumed (replay protection) — the Router must consume the nonce first (see §3 Шаг 2).
6. Sign and broadcast; wait for receipt; print JSON with tx hash + block.
7. On failure: print nothing to stdout except the error and exit non-zero. Never mask a failure as success.

## 5. Риски и обходные пути (EIP-7702)

| Риск | Обходной путь |
|---|---|
| EIP-7702 делегатор отклоняет self-transfer (custom `validate`) | 1) Попробовать другой адрес-получатель — любой собственный второй адрес; 2) если правило `validate` блочит всё — создать чистый EOA для операции (операторское решение, вне репо). |
| Public RPC Base Sepolia rate-limited | Использовать Alchemy/Infura free tier с Base Sepolia (операторский шаг, вне репо). |
| USDC contract not in allowlist | Add to `en bypass networks.py` before running (commit). |
| USDC allowance needed? | **No allowance needed** — перевод USDC со своего кошелька не требует approve; EIP-7702 delegator может требовать. |
| Gas price spike | 0.0214 ETH достаточно даже при 10x спайке на testnet. |
```
```
