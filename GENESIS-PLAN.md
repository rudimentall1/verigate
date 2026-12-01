# GENESIS PLAN — Verigate: The Authorization Layer for the Agentic Economy

> **Статус документа:** активная стратегия (живой документ).
> **Владелец:** Founder/CTO. **Обновлено:** 2026-12-01.
> **Правило истины:** факты отличать от допущений; проверенные вещи помечать как проверенные, планы — как планы (правила из `AGENTS.md` сохраняют силу и здесь).

---

## 0. CHECKPOINT (живой журнал изменений)

> Этот раздел обновляется при каждом значимом изменении. Новые записи сверху.

### 2026-12-01 — 20 Circle USDC получены и подтверждены on-chain; инструментарий пилота готов
**Сделано (проверено):**
- Оператор получил 20 USDC через faucet.circle.com. **On-chain подтверждение (Blockscout, 2026-12-01):** контракт `0x036CbD53842c5426634e7929541eC2318f3dCF7e`, decimals=6, баланс **20000000 units = 20 USDC** на кошельке пилота `0x1429...c68C`.
- Создан `scripts/run_pilot_usdc.py` (коммит `d3b0902`): one-shot оркестратор — hosted-запрос → `build_hosted_usdc_action` → `engine.authorize` → ALLOW → подписанная одноразовая `ExecutionAuthorization` → `EVMExecutionAdapter.execute` (поглощает nonce, выдаёт точный tx-конверт) → `data/pilot_receipt.json`. Режим `--dry-run` для проверки без цепи.
- Сумма пилота: **0.01 USDC** self-transfer. Потолок 10000 units зашит в оба скрипта.
- Блокер «нет USDC» из предыдущей записи — закрыт.

**Требуется (порядок исполнения, оператор):**
1. Локально: `python scripts/run_pilot_usdc.py --dry-run` — проверить, что политика даёт ALLOW и nonce поглощается.
2. Локально: `python scripts/run_pilot_usdc.py` — реальная авторизация, сохранит `data/pilot_receipt.json`.
3. Локально: `VERIGATE_PILOT_AUTH=data/pilot_receipt.json node scripts/send_usdc_base_sepolia.mjs` — broadcast на Base Sepolia (ключ кошелька из локального `.env`, в репо не попадает).
4. Сообщить tx hash — я проверю on-chain и зафиксирую в этом чекпоинте.

**Блокеры/обходные пути:**
- EIP-7702 делегатор может отклонить транзакцию своими `validate`-правилами — если broadcast упадёт с ошибкой validate: fallback по ранбуку §4 (второй собственный адрес или чистая EOA).
- Скриншот-подтверждение не распознан инструментом (биллинг-лимит) — некритично: баланс подтверждён on-chain через Blockscout, это первичный источник.

### 2026-12-01 — Live-transfer runbook готов; обнаружен и решён блокер с токеном
**Сделано (проверено):**
- CI на head `c7d6bbc` пилотной ветки зелёный (все 4 джобы; прогоны 46633460423 и 46677493076).
- Открыт **PR #90** (`release/commercial-foundation` → `main`): вливает USDC-пилот и этот документ в main.
- Проверен тестовый кошелёк через Blockscout: ≈0.0214 ETH (газ есть), EIP-7702 delegated account.
- **Критическая находка:** на кошельке не было Circle USDC (только faucet-токен 18 decimals), ядро корректно его отклоняло. Подтверждён по первоисточнику Circle адрес native USDC на Base Sepolia: `0x036CbD53842c5426634e7929541eC2318f3dCF7e`.
- Записан `_docs/LIVE-USDC-RUNBOOK.md` (коммит `bf6c8fe`) и `scripts/send_usdc_base_sepolia.mjs` (коммит `652245c`): tamper-bound broadcast (chain_id 84532, exact calldata match, потолок 0.01 USDC, non-zero exit при провале).
- Этот документ перенесён на релизную ветку, чтобы PR #90 нёс стратегию и пилот вместе.

**Консенсус решений (зафиксирован, не пересуживать без причины):**
- Verigate — ядро и категория «Agent Authorization Layer». Не перестраивать, а упаковывать.
- Никогда не форкать Verigate под отдельные мероприятия; хакатонное — только packs в `hackathons/`.
- Ядро остаётся MIT; деньги — на hosted-сервисе (per-authorization fee). Свой токен — нет (до enterprise-PMF).
- Quantum resistance — roadmap-строка в `proof_profiles` (гибридные схемы), не питч-фича.
- Приватные ключи никогда не коммитятся; USDC = строго 6 decimals, allowlist обязателен; 18-decimals faucet-токены не принимаются даже для «удобства» теста.

### 2026-12-01 — Genesis init
- Полный аудит экосистемы: 72 репозитория, структура `core/`, `hackathons/`, AGENTS.md, PROJECT_CONTEXT.md.
- Проверка рынка по первичным данным (Fireblocks, Chainalysis, TRM Labs, McKinsey; 01.11–01.12.2026).
- Созданы ветки `genesis/commercial-plan` и `release/commercial-foundation`; main напрямую не изменён.

---

## 1. Что такое Verigate (одним абзацем)

Verigate — это детерминированный, fail-closed слой авторизации между намерением автономного агента и реальным побочным эффектом. Ядро: `ActionIntent` → политика/способности/dynamic authority → одноразовая Ed25519-подписанная `ExecutionAuthorization` → fail-closed ExecutionRouter, поглощающий nonce до исполнения. Подписанные receipt'ы и decision-evidence проверяются независимо, оффлайн, без доверия серверу эмитента.

**Слоган:** *AI proposes. Verigate decides.*

## 2. Почему сейчас (рынок, проверено 01.12.2026)

| Факт | Значение | Источник |
|---|---|---|
| x402 lifetime | 196 млн транзакций, $42M на 12 сетях (01.11.2026) | Fireblocks / agenteconomy.to |
| Post-speculation floor | −92% от пика дек-2025; стабильные 4–6 млн/мес | agenteconomy.to / Chainalysis |
| Time-to-first-payment | 73 дня (конец 2025) → 18 минут (Q3 2026) | Chainalysis |
| Budget stickiness | 89% кошельков Q2-2026 пополняются повторно в 30 дней | Chainalysis |
| Session channels | MPP-style: предавторизация лимита, offchain стрим, onchain сеттлмент | Fireblocks (ноябрь 2026) |
| Governance Divide | Enterprise не внедряет агентные платежи без governance-слоя | Fireblocks (ноябрь 2026) |
| Рынок | $3–5 трлн agentic commerce к 2030 (consumer goods) | McKinsey |

**Вывод:** рельс для агентных платежей стандартен (x402, USDC, Base). Отсутствующий слой — авторизация, аудит, доказательство. Рельс может меняться (MPP, AP2) — Verigate protocol-agnostic, поэтому не привязан к судьбе одного протокола. Конкуренты строятся под рельс; Verigate — над рельсами.

## 3. Категория и позиционирование

- **Категория:** Agent Authorization Layer.
- **Не категория:** wallet, payment protocol, firewall, LLM-guardrail.
- **Для кого:** платформы с платящими агентами; enterprise с агентными бюджетами; разработчики агентов, которым нужен compliance-badge.
- **Покупаемая ценность:** «Каждый платёж агента авторизован детерминированной политикой, аудируем подписанным receipt'ом, проверяется независимо».

## 4. Карта экосистемы (консолидация)

| Репозиторий | Роль | Решение |
|---|---|---|
| verigate | Ядро | **CORE — не переписывать, наращивать** |
| verigate-portaldot | Pack-модель | Keep |
| OWNERA, OWNERA-Core | Treasury | Keep → «Verigate Treasury» |
| agent-guardrail | Policy firewall, 46 тестов | Keep → free funnel |
| aevum-agent-payment-gateway | Платёжный шлюз | Merge → `adapters/` |
| AttestGuard | Trade finance | Keep → vertical pack |
| MCP-Security-Check-for-GitHub | Скан MCP-атак | Keep → dev-security funnel |
| AegisForge | Multi-agent R&D | Keep отдельно |
| 5× guardian-вариации | Зомби-форки | **Archive** |
| p2p-swarm-agent | Ed25519 + Sui swarm | Keep, reusable |
| cashmere-solana-sig-bypass | Security research | Keep archived |
| arcium/tashi/titan/unichain/blockchain-nodes | Ноды | Keep, инфраструктура |
| xj-scanner | Jeep ECU + агент | Keep, killer-demo |
| Прочие вне фокуса | — | Archive до 2027 |
| Контент/growth | GTM | Keep |
| ex-ussr-kinship-research | Личное | Keep, вне бренда |

## 5. Архитектура (текущая + дозавозка)

**Уже есть:** `core/` engine, `enforcement/` (fail-closed router), `attest/`, `adapters/`, `contracts/`, `x402/`, `api/`, Anna UI, offline verifier, proof/evidence, USDC-пилот Base Sepolia.

```mermaid
flowchart TD
    A["Agent / LLM runtime"] -->|"ActionIntent"| E["Verigate Engine: policy + capabilities + dynamic authority"]
    E -->|"ALLOW"| Z["One-time ExecutionAuthorization: Ed25519, nonce-bound, short-lived"]
    E -->|"BLOCK"| B["No auth, no broadcast, no side effect"]
    Z --> R["ExecutionRouter: fail-closed, consumes nonce"]
    R --> X["Adapters: x402 / USDC / EVM / Solana / session-channel"]
    R --> P["Evidence layer: signed receipts, offline verification"]
    P --> C["Verigate Console: audit trail, browser verification"]
    O["Operator policies / budgets / authority ceilings"] --> E
```

**Инварианты:** решение ≠ право на исполнение; только ALLOW минтит Authorization; authorization nonce-bound, короткоживущая, привязана к fingerprint; подмена после подписи падает на границе исполнения; replay/expiry отклоняются; BLOCK = ноль побочных эффектов; ядро protocol-agnostic.

**Дозавозка (вне core):** hosted API (ключи, rate limits, tenant-изоляция), Verigate Console, Agent SDK, Session-Channel adapter, Evidence Export, крипто-агильность в `proof_profiles`.

**Инфраструктура:** PostgreSQL для hosted, Redis для rate limits, Docker готов.

## 6. Бизнес-модель

- Ядро MIT; деньги — hosted Verigate: Free (self-host) → Team ~$99/мес → Scale (metered) → Enterprise (on-prem, evidence export).
- Первый клиент: x402-сервисы на Base и agent-framework teams.
- Первая выручка: Team-tier + консалтинг по governance.
- Рост: OSS-доверие → хакатоны (packs) → контент → hosted-подписка → стандарт.
- Moat: fail-closed семантика, offline-верификация, evidence-культура, protocol-agnostic.

## 7. Roadmap — MVP за 10 дней

| День | Задача | Статус |
|---|---|---|
| 1 | Зелёный CI на пилотной ветке | ✅ 2026-12-01 (`c7d6bbc`) |
| 2 | Live test-USDC + on-chain подтверждение + offline-верификация receipt | 🔄 USDC получены, tooling готов; остался запуск оператором + фиксация tx |
| 3 | Hosted API за публичным доменом | pending |
| 4 | Tenant-изоляция + API-ключи + rate limits | pending |
| 5 | Verigate Console MVP | pending |
| 6 | Браузерная offline-проверка Ed25519-receipt | pending |
| 7 | Agent SDK ≤5 строк | pending |
| 8 | Session-Channel adapter (MPP) | pending |
| 9 | Landing + тарифы | pending |
| 10 | Metered-биллинг (Stripe) | pending |

После MVP: Enterprise evidence export → пилоты с 2–3 платформами → Verigate Protocol Spec.

## 8. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| EIP-7702 delegator блокирует tx | Второй адрес / чистая EOA (ранбук §4) |
| «Ещё один guardrail»-восприятие | Дисциплина позиционирования |
| Enterprise-цикл долог | Team-tier + консалтинг финансируют разработку |
| Смена платёжного рельса | Protocol-agnostic; новый adapter, не переписывание |
| Размывание фокуса (72 репо) | Карта §4; новые идеи = pack/adapter |

## 9. Ответ на главный вопрос

*«Если Verigate станет мировым стандартом через 10 лет, что должно существовать сегодня?»* — Протокол, который нельзя «отозвать»: MIT-ядро с fail-closed семантикой, независимо проверяемые доказательства, живой track-record честно размеченных результатов, и hosted-сервис, продающий уверенность и комплаенс. Всё остальное — packs и adapters поверх.
