# Operator Runbook — First Live USDC Transfer (Base Sepolia)

> **Статус:** готов к исполнению оператором. **Обновлено:** 2026-12-01.
> **Цель:** закрыть последний P0-критерий из `PROJECT_CONTEXT.md` и `GENESIS-PLAN.md §0`: один одобренный низкоценный USDC-перевод на Base Sepolia с on-chain подтверждением и независимой верификацией подписанного execution receipt.
>
> **Правило №1:** приватный ключ кошелька никогда не попадает в репозиторий — только локальный `.env` вне git / secrets хостинга.
> **Правило №2:** никогда не завышать статус исполнения (AGENTS.md). Live — только после реального tx hash и подтверждения в блоке.

---

## 0. Зафиксированные параметры

| Параметр | Значение | Статус проверки |
|---|---|---|
| Сеть | Base Sepolia, chain_id **84532** | ✅ зарегистрирована в `enforcement/networks.py` и `core/usdc.py` |
| Токен | **Circle native USDC `0x036CbD53842c5426634e7929541eC2318f3dCF7e`** (6 decimals) | ✅ подтверждено официальной таблицей Circle (developers.circle.com/stablecoins/usdc-contract-addresses) |
| Отправитель | `0x1429906b663608DB6aDeAb8F975B47aFbbe8c68C` | ✅ адрес публичен; EIP-7702 delegated account |
| Получатель | тот же адрес (self-transfer) | минимальный риск, токены не теряются |
| Сумма | **0.01 USDC** = 10000 base units (6 decimals) | ниже probation ceilings пилота |
| Газ | ≈0.0214 ETH на кошельке | ✅ достаточно (проверено Blockscout) |

**Критическая находка (проверено on-chain через Blockscout, 2026-12-01):** на кошельке **нет** Circle USDC. Баланс 1100 «USDC» — это faucet-токен `0x9C868614ffca7da36B36330b1f317B117c7834dE` с **18 decimals**. Ядро Verigate (`core/usdc.py`, `USDC_DECIMALS = 6` + обязательный allowlist) корректно его отклонит — **это правильное поведение продукта, его нельзя обходить**. Для live-теста нужен канонический Circle USDC.

## 1. Шаг 0 (оператор, до всего остального): получить Circle USDC

1. Зайти на **https://faucet.circle.com** (GitHub-логин).
2. Выбрать сеть **Base Sepolia**, адрес `0x1429...c68C`.
3. Запросить testnet USDC (faucet выдаёт канонический `0x036C...f7e`).
4. Проверить баланс:
```bash
curl -s "https://base-sepolia.blockscout.com/api/v2/addresses/0x1429906b663608DB6aDeAb8F975B47aFbbe8c68C/tokens" \
  | python3 -c "import json,sys; [print(t['token']['address_hash'], t['token']['decimals'], t['value']) for t in json.load(sys.stdin)['items'] if t['token'].get('symbol')=='USDC' and t['token']['address_hash'].lower()=='0x036cbd53842c5426634e7929541ec2318f3dcf7e']"
```
Успех = ненулевой `value` с `decimals=6`.

## 2. Предусловия окружения

```bash
# .env (НЕ коммитится; уже в .gitignore по правилам AGENTS.md)
BASE_SEPOLIA_RPC=https://sepolia.base.org        # или Alchemy/Infura
VERIGATE_USDC_OPERATOR_KEY=0x...                  # ключ кошелька, только локально
```

- [ ] Node.js ≥18, зависимости `package.json` (ethers) установлены
- [ ] Python venv с `requirements.txt`

## 3. Протокол (порядок обязателен)

### Шаг 1 — Allowlist (один раз)
Убедиться, что `0x036cbd53842c5426634e7929541ec2318f3dcf7e` есть в per-network allowlist для `base-sepolia` в конфигурации пилота (`expected_token_contracts`). Ядро без allowlist отклонит запрос — это фича, не баг.

### Шаг 2 — Авторизация через Verigate (ALLOW → one-time Authorization)
Использовать существующий путь пилота (`demo_execution.py` / `demo_evm_execution.py` как шаблон): hosted-запрос → `build_hosted_usdc_action` → policy/capability/authority → **ALLOW** → подписанная одноразовая `ExecutionAuthorization` (Ed25519, nonce-bound, короткоживущая). Сохранить JSON авторизации локально.

### Шаг 3 — Router поглощает nonce (до broadcast)
ExecutionRouter потребляет nonce авторизации **до** подписи транзакции. После этого replay невозможен.

### Шаг 4 — Broadcast через новый скрипт `scripts/send_usdc_base_sepolia.mjs`
Скрипт (коммитится без секретов):
1. Читает `.env` (`BASE_SEPOLIA_RPC`, `VERIGATE_USDC_OPERATOR_KEY`).
2. `getNetwork()` → сверяет `chainId === 84532n`, иначе abort.
3. Сверяет calldata транзакции с полем `evm_transaction` из подписанной Authorization (selector `a9059cbb`, `to` = token contract, payee, amount 10000 units) — **exact match, иначе abort** (tamper-binding до broadcast).
4. Подписывает, отправляет, ждёт receipt, печатает JSON: `transaction_hash`, `status`, `block_number`, `gas_used`.
5. При ошибке — exit non-zero, без маскировки провала.

**EIP-7702 предупреждение:** кошелёк — делегированный аккаунт (`EIP7702StatelessDeleGator`). Если делегатор имеет собственные `validate`-правила и отклоняет self-transfer, fallback: (a) перевести на любой второй собственный адрес; (b) при системном блоке — задеплоить простую EOA для пилота (операторское решение).

### Шаг 5 — On-chain подтверждение (независимо от broadcaster)
```bash
TX=0x<hash>
curl -s "https://base-sepolia.blockscout.com/api/v2/transactions/$TX" | python3 -m json.tool
# status: "ok" + from/to + ERC-20 Transfer event в логах = успех
```

### Шаг 6 — Независимая верификация receipt (offline)
```bash
# Подпись Verigate проверяется оффлайн-верификатором без доверия серверу:
# интерфейс см. core/offline_verifier.py и cli.py (verify-распознавание receipt'ов)
```

### Шаг 7 — Фиксация в чекпоинте
Записать в `GENESIS-PLAN.md §0`: дату, tx hash, block, сумму, результат on-chain проверки, результат offline-верификации receipt. Без этого шага live-платёж не считается закрытым.

## 4. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| Кошелёк без Circle USDC (текущее состояние) | Шаг 1 §1: faucet.circle.com → повторная проверка баланса |
| EIP-7702 delegator отклоняет self-transfer | Перевод на второй собственный адрес; при системном блоке — чистая EOA |
| Public RPC rate-limited | Alchemy/Infura free tier Base Sepolia |
| Circle faucet недоступен | Альтернативный официальный мост/faucet Base Sepolia; **не** подменять токен на 18-decimals faucet-токен |
| Gas spike | 0.0214 ETH с запасом покрывает ERC-20 transfer на testnet |
| Транзакция failed on-chain | Проверить gas/revert-причину в Blockscout; nonce авторизации уже поглощён — нужен новый цикл Шаг 2→4 (это by-design) |

## 5. Критерии закрытия P0

- [ ] tx hash в чекпоинте GENESIS-PLAN.md
- [ ] on-chain status ok, Transfer event подтверждён
- [ ] signed execution receipt верифицирован offline
- [ ] merge PR #90 в main выполнен
