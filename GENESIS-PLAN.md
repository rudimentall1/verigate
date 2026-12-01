# GENESIS PLAN — Verigate: The Authorization Layer for the Agentic Economy

> **Статус документа:** активная стратегия (живой документ).
> **Владелец:** Founder/CTO. **Обновлено:** 2026-12-01.
> **Правило истины:** факты отличать от допущений; проверенные вещи помечать как проверенные, планы — как планы (правила из `AGENTS.md` сохраняют силу и здесь).

---

## 0. CHECKPOINT (живой журнал изменений)

> Этот раздел обновляется при каждом значимом изменении: что сделано, что требуется, что заблокировано и каким путём обходим. Новые записи сверху.

### 2026-12-01 — Live-transfer runbook готов; обнаружен и решён блокер с токеном
**Сделано (проверено):**
- CI на head `c7d6bbc` пилотной ветки зелёный (все 4 джобы: test, contracts, container, anna-ui; прогоны 46633460423 и 46677493076).
- Открыт **PR #90** (`release/commercial-foundation` → `main`): вливает USDC-пилот и этот документ в main.
- Проверен тестовый кошелёк `0x1429...c68C` через Blockscout: ≈0.0214 ETH (газ есть), EIP-7702 delegated account.
- **Критическая находка:** на кошельке нет Circle USDC. Баланс 1100 «USDC» — faucet-токен `0x9C86...34dE` с **18 decimals**; ядро (`core/usdc.py`, USDC_DECIMALS=6 + обязательный allowlist) корректно его отклоняет. Это правильное поведение продукта — не обходить, а получить канонический токен.
- Подтверждён по первоисточнику Circle адрес native USDC на Base Sepolia: `0x036CbD53842c5426634e7929541eC2318f3dCF7e` (6 decimals).
- Записан `_docs/LIVE-USDC-RUNBOOK.md` (commit `bf6c8fe`): полный операторский протокол — faucet → allowlist → авторизация → nonce → broadcast → on-chain подтверждение → offline-верификация → фиксация здесь.
- Записан `scripts/send_usdc_base_sepolia.mjs` (commit `652245c`): broadcast с tamper-binding (chain_id 84532, exact calldata match, потолок 0.01 USDC, non-zero exit при провале).
- Этот документ перенесён на релизную ветку, чтобы PR #90 нёс стратегию и пилот вместе.

**Требуется (следующий порядок, операторские шаги вне репо):**
1. **Faucet Circle** (https://faucet.circle.com): получить native USDC на `0x1429...c68C` (Base Sepolia). Баланс-чек командой из ранбука §1.
2. Прогнать ранбук §3 полностью: авторизация → nonce → broadcast скриптом → on-chain подтверждение.
3. Зафиксировать здесь: tx hash, block, результат offline-верификации receipt.
4. Merge PR #90 в main.

**Блокеры/обходные пути:**
- EIP-7702 делегатор может иметь собственные `validate`-правила: fallback — перевод на второй собственный адрес; при системном блоке — чистая EOA (см. ранбук §3, Шаг 4).
- Ключ кошелька, прошедший чат, — testnet-only навсегда; в репо не попадает ни при каких условиях.

### 2026-12-01 — CI на пилотной ветке зелёный
- CI-прогон 46633460423 на HEAD `pilot/hosted-usdc-authorizations` (`c7d6bbc`) — success (11:09 UTC). Серия failures 09:05–09:26 UTC исправлена последующими коммитами; прогоны 10:56 и 11:08 UTC зелёные.
- Требование «зелёный CI на head» из PROJECT_CONTEXT.md выполнено.

### 2026-12-01 — Genesis init
- Полный аудит экосистемы: 72 репозитория аккаунта, структура `core/`, `hackathons/`, AGENTS.md, PROJECT_CONTEXT.md.
- Проверка рынка по первичным данным (Fireblocks, Chainalysis, TRM Labs, McKinsey; данные на 01.11–01.12.2026).
- Созданы ветки `genesis/commercial-plan` (от main) и `release/commercial-foundation` (от пилота); main не изменён напрямую.
- Стратегический документ записан; чекпоинт ведётся с этой даты.

**Консенсус решений (зафиксирован, не пересуживать без причины):**
- Verigate — ядро и категория «Agent Authorization Layer». Не перестраивать, а упаковывать.
- Никогда не форкать Verigate под отдельные мероприятия; хакатонное — только packs в `hackathons/`.
- Ядро остаётся MIT; деньги — на hosted-сервисе (per-authorization fee). Свой токен — нет (до enterprise-PMF).
- Quantum resistance — roadmap-строка в `proof_profiles` (гибридные схемы), не питч-фича.
- Приватные ключи никогда не коммитятся; USDC = строго 6 decimals, allowlist обязателен; 18-decimals faucet-токены не принимаются даже для «удобства» теста.

---

## 1. Что такое Verigate (одним абзацем)

Verigate — это детерминированный, fail-closed слой авторизации между намерением автономного агента и реальным побочным эффектом (платёж, транзакция, действие). Ядро: `ActionIntent` → политика/способности/dynamic authority → одноразовая Ed25519-подписанная `ExecutionAuthorization` → fail-closed ExecutionRouter, поглощающий nonce до исполнения. Подписанные receipt'ы и decision-evidence проверяются независимо, оффлайн, без доверия серверу эмитента.

**Слоган:** *AI proposes. Verigate decides.*

## 2. Почему сейчас (рынок, проверено 01.12.2026)

| Факт | Значение | Источник |
|---|---|---|
| x402 lifetime | 196 млн транзакций, $42M на 12 сетях (на 01.11.2026) | Fireblocks / agenteconomy.to |
| Post-speculation floor | −92% транзакций от пика дек-2025; стабильные 4–6 млн/мес реальной utility | agenteconomy.to / Chainalysis |
| Time-to-first-payment | 73 дня (конец 2025) → 18 минут (Q3 2026) | Chainalysis |
| Budget stickiness | 89% кошельков Q2-2026 пополняются повторно в течение 30 дней | Chainalysis |
| Session channels | MPP-style: предавторизация лимита, offchain стрим, onchain сеттлмент — формирующийся стандарт | Fireblocks (ноябрь 2026) |
| Governance Divide | Enterprise не внедряет агентные платежи без governance-слоя | Fireblocks (ноябрь 2026) |
| Рынок | $3–5 трлн agentic commerce к 2030 (только consumer goods) | McKinsey |

**Вывод:** платёжный рельс для агентов уже стандартен (x402, USDC, Base). Отсутствующий слой — авторизация, аудит и доказательство. Это позиция Verigate. Рельс может меняться (MPP, AP2) — Verigate protocol-agnostic по архитектуре, поэтому не привязан к судьбе одного протокола. Это и есть защита от копирования: конкуренты строятся под рельс; Verigate — над рельсами.

## 3. Категория и позиционирование

- **Категория (создаём):** Agent Authorization Layer.
- **Не категория:** wallet, payment protocol, firewall, LLM-guardrail.
- **Для кого:** (a) платформы, запускающие платящих агентов; (b) enterprise, внедряющий агентов с бюджетами; (c) разработчики агентов, которым нужен «compliance badge».
- **Покупаемая ценность:** «Каждый платёж агента авторизован детерминированной политикой, аудируем подписанным receipt'ом и проверяется независимо».

## 4. Карта экосистемы (консолидация)

| Репозиторий | Роль | Решение |
|---|---|---|
| verigate | Ядро | **CORE — не переписывать, наращивать** |
| verigate-portaldot | Pack-модель | Keep |
| OWNERA, OWNERA-Core | Treasury | Keep → «Verigate Treasury» (второй продукт) |
| agent-guardrail | Policy firewall, 46 тестов | Keep → **free funnel** в hosted Verigate |
| aevum-agent-payment-gateway | Платёжный шлюз | Merge → `adapters/` |
| AttestGuard | Trade finance, верифицированная доставка | Keep → vertical pack |
| MCP-Security-Check-for-GitHub | Скан MCP-атак | Keep → dev-security funnel |
| AegisForge | Multi-agent security R&D | Keep отдельно |
| 5× guardian-вариации | Зомби-форки | **Archive** |
| p2p-swarm-agent | Ed25519 + Sui swarm | Keep, reusable |
| cashmere-solana-sig-bypass | Security research | Keep archived |
| arcium/tashi/titan/unichain/blockchain-nodes | Ноды | Keep, инфраструктура |
| xj-scanner | Jeep ECU + агент | Keep, killer-demo |
| Прочие вне фокуса (btc-ai-marketplace, portalpilot, portamargin, FANOVA, open-duet, cinecode, jcode, canopy, hyperframes, vertex-agent, foxmq ×2) | — | Archive до 2027 |
| Контент/growth (telegram-growth, instagram-agent-skill, claude-video-effects, claude-code-ultimate-guide, deslop-please) | GTM | Keep |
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

**Инварианты:** решение ≠ право на исполнение; только ALLOW минтит Authorization; authorization nonce-bound, короткоживущая, привязана к fingerprint действия; подмена после подписи падает на границе исполнения; replay/expiry отклоняются; BLOCK = ноль побочных эффектов; ядро protocol-agnostic.

**Дозавозка (коммерческий контур, вне core):** hosted API (API-ключи, rate limits, tenant-изоляция), Verigate Console (политики + audit trail + браузерная offline-проверка receipt), Agent SDK (`verigate.protect(intent)` ≤5 строк), Session-Channel adapter (MPP-паттерн), Evidence Export, крипто-агильность в `proof_profiles` (roadmap).

**Инфраструктура:** `core/storage.py` → PostgreSQL для hosted (строгая уникальность nonce), Redis для rate limits, Docker уже готов.

## 6. Бизнес-модель

- Ядро MIT; деньги — hosted Verigate: Free (self-host) → Team ~$99/мес → Scale (metered per-authorization) → Enterprise (on-prem, evidence export).
- Первый клиент: x402-сервисы на Base (45% транзакций) и agent-framework teams.
- Первая выручка: Team-tier + консалтинг по governance для первых enterprise.
- Рост: OSS-доверие → хакатоны как GTM (packs) → контент-репозитории → hosted-подписка → стандарт.
- Moat: fail-closed семантика с вылизанными краевыми случаями; offline-верификация; публичная evidence-культура; protocol-agnostic над рельсами.

## 7. Roadmap — MVP за 10 дней

| День | Задача | Статус |
|---|---|---|
| 1 | Зелёный CI на пилотной ветке (4 джобы) | ✅ 2026-12-01 (head `c7d6bbc`) |
| 2 | Live test-USDC на Base Sepolia + on-chain подтверждение + offline-верификация receipt | 🔄 ранбук готов, ждёт faucet + оператора |
| 3 | Hosted API за публичным доменом | pending |
| 4 | Tenant-изоляция + API-ключи + rate limits | pending |
| 5 | Verigate Console MVP (политики, audit trail) | pending |
| 6 | Браузерная offline-проверка Ed25519-receipt | pending |
| 7 | Agent SDK + пример ≤5 строк | pending |
| 8 | Session-Channel adapter (MPP) | pending |
| 9 | Landing + тарифы + onboarding | pending |
| 10 | Metered-биллинг (Stripe) + smoke-тест | pending |

После MVP (месяцы 2–3): Enterprise evidence export → пилоты с 2–3 платформами → публикация Verigate Protocol Spec.

## 8. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| Нет Circle USDC на кошельке (faucet-токен 18 decimals не подходит) | faucet.circle.com; никогда не ослаблять 6-decimals инвариант |
| EIP-7702 delegator блокирует транзакции | Перевод на второй адрес; при системном блоке — чистая EOA |
| «Ещё один guardrail»-восприятие | Дисциплина позиционирования: авторизация + аудит + доказательство |
| Enterprise-цикл продажи долог | Team-tier + консалтинг финансируют разработку |
| Смена платёжного рельса | Protocol-agnostic core; смена рельса = новый adapter |
| Размывание фокуса (72 репо) | Карта §4 — консенсус; новые идеи = pack/adapter |

## 9. Ответ на главный вопрос

*«Если Verigate станет мировым стандартом через 10 лет, что должно существовать сегодня?»* — Протокол, который нельзя «отозвать»: MIT-ядро с fail-closed семантикой, независимо проверяемые доказательства, живой публичный track-record честно размеченных результатов, и hosted-сервис, продающий уверенность и комплаенс. Всё остальное — packs и adapters поверх.
