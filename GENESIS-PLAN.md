# GENESIS PLAN — Verigate: The Authorization Layer for the Agentic Economy

> **Статус документа:** активная стратегия (живой документ).
> **Владелец:** Founder/CTO. **Обновлено:** 2026-12-01.
> **Правило истины:** факты отличать от допущений; проверенные вещи помечать как проверенные, планы — как планы (правила из `AGENTS.md` сохраняют силу и здесь).

---

## 0. CHECKPOINT (живой журнал изменений)

> Этот раздел обновляется при каждом значимом изменении: что сделано, что требуется, что заблокировано и каким путём обходим. Формат: дата — статус — суть. Новые записи сверху.

### 2026-12-01 — CI на пилотной ветке зелёный
**Сделано (проверено):**
- CI-прогон 46633460423 на HEAD `pilot/hosted-usdc-authorizations` (`c7d6bbc`) завершился success (2026-12-01 11:09 UTC). HEAD ветки совпадает с зелёным прогоном — проверено сверкой через resolveRef.
- Из 18 последних прогонов ветки: серия failures 09:05–09:26 UTC исправлена последующими коммитами; прогоны 10:56 и 11:08 UTC зелёные.
- Актуализация требования P0 №1: критерии зелёного CI на head выполнены. Остаётся операционная часть: RPC Base Sepolia + funded test wallet + один явно одобренный низкоценный USDC-перевод с on-chain подтверждением и независимой проверкой подписанного execution receipt.

**Дальше (следующий приоритет):**
1. **P0 — Live-платёж:** операторский RPC + funded test wallet вне репозитория; один одобренный test-USDC на Base Sepolia; зафиксировать tx hash + верифицированный receipt в этом чекпоинте. Требует решения владельца (секреты/средства) — кодом не решается.
2. **P0 — Хостинг:** публичный инстанс API (`/v1/check`, `/v1/public-key`, `/health`) за стабильным доменом.
3. **P1 — Verigate Console MVP:** политики + live audit trail + браузерная offline-проверка Ed25519-receipt.
4. **P1 — Agent SDK:** `verigate.protect(intent)` ≤5 строк, миграционный путь из `agent-guardrail` `@enforce()`.
5. **P2 — Session-Channel adapter (MPP-паттерн).**
6. **P2 — Landing + тарифы + self-service onboarding.**
7. **P3 — Metered-биллинг (Stripe) поверх hosted API.**

**Заблокировано / обходные пути:**
- Live-платёж заблокирован отсутствием операторского кошелька/RPC — обходной путь: полный цикл на mock-broadcast с честной маркировкой test-execution; live-статус только после реального подтверждения.
- Merge `pilot/hosted-usdc-authorizations` и `genesis/commercial-plan` в `main` — только после live-подтверждения.

### 2026-12-01 — Genesis init
**Сделано (проверено):**
- Полный аудит экосистемы: 72 репозитория аккаунта, структура `core/`, `hackathons/`, AGENTS.md, PROJECT_CONTEXT.md.
- Проверка рынка по первичным данным (Fireblocks, Chainalysis, TRM Labs, McKinsey; данные на 01.11–01.12.2026).
- Создана ветка `genesis/commercial-plan` от `main` (SHA 8dc6575). `main` не изменён.
- Записан `GENESIS-PLAN.md` (commit 4ad00d7).

**Требуется сделать (в порядке приоритета):**
1. **P0 — Live-платёж:** закрыть acceptance criteria из `PROJECT_CONTEXT.md` на ветке `pilot/hosted-usdc-authorizations`: зелёные CI-джобы (`test`, `contracts`, `container`, `anna-ui`), затем один явно одобренный низкоценный USDC-перевод на Base Sepolia с on-chain подтверждением и независимой проверкой подписанного execution receipt. **Без этого коммерческий продукт не существует.**
2. **P0 — Хостинг:** поднять публичный инстанс API (минимум: `/v1/check`, `/v1/public-key`, `/health`) за стабильным доменом. Коммерческий продукт = хостинг + SLA, не GitHub-репозиторий.
3. **P1 — Verigate Console (MVP):** web-dashboard: политики, live audit trail, браузерная (offline) проверка Ed25519-receipt. Это то, что покупает enterprise: *«покажи мне доказательство»*.
4. **P1 — Agent SDK:** интеграция в ≤5 строк (`verigate.protect(intent)`), плюс миграционный путь из `agent-guardrail` `@enforce()`.
5. **P2 — Session-Channel adapter (MPP-style):** лимит сессии → offchain поток → onchain сеттлмент. Соответствует рыночному тренду session-based payments 2026–2027.
6. **P2 — Landing + тарифы:** сайт с прозрачной ценовой моделью и self-service onboarding (см. §6).
7. **P3 — Биллинг:** metered per-authorization billing (Stripe) поверх hosted API.

**Заблокировано / риски:**
- Live-платёж требует операторского RPC Base Sepolia и funded test wallet вне репозитория — операционное решение владельца, не код. Обходной путь: до готовности кошелька — прогонять полный цикл на mock-broadcast, но публично честно называть это test-execution, не live-платежом (правило AGENTS.md: никогда не завышать статус исполнения).
- Merge веток `pilot/hosted-usdc-authorizations` и `genesis/commercial-plan` в `main` — только после зелёного CI и live-подтверждения.

**Консенсус решений (зафиксирован, не пересуживать без причины):**
- Verigate — ядро и категория «Agent Authorization Layer». Не перестраивать, а упаковывать.
- Никогда не форкать Verigate под отдельные мероприятия; хакатонное — только packs в `hackathons/`.
- Ядро остаётся MIT; деньги — на hosted-сервисе (per-authorization fee). Свой токен — нет (до enterprise-PMF).
- Quantum resistance — roadmap-строка в `proof_profiles` (гибридные схемы), не питч-фича.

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
- **Не категория:** wallet, payment protocol, firewall, LLM-guardrail. (Позиционирование как «ещё один guardrail» — ошибка: тот рынок коммодитизирован, тот сегмент — free funnel.)
- **Для кого:** (a) платформы, запускающие платящих агентов (x402-сервисы, agent-frameworks); (b) enterprise, внедряющий агентов с бюджетами (требование комплаенса); (c) разработчики агентов, которым нужен «compliance badge» для продажи своим клиентам.
- **Покупаемая ценность:** «Каждый платёж агента авторизован детерминированной политикой, аудируем подписанным receipt'ом и проверяется независимо». Это ответ на вопрос, который задаст любой аудитор/юрисконсульт/банк.

## 4. Карта экосистемы (консолидация)

| Репозиторий | Роль в экосистеме | Решение |
|---|---|---|
| verigate | Ядро: policy/authorization/enforcement/evidence | **CORE — не переписывать, наращивать** |
| verigate-portaldot | Pack-модель для мероприятий | Keep — эталон изоляции хакатонного кода |
| OWNERA, OWNERA-Core | Treasury для людей и AI | Keep → линейка «Verigate Treasury» (второй продукт, тот же gate) |
| agent-guardrail | Детерминированный policy firewall, MIT, 46 тестов | Keep → **free funnel**: `@enforce()` → апсейл в hosted Verigate |
| aevum-agent-payment-gateway | Платёжный шлюз | Merge → `adapters/` (кандидат на поглощение, не отдельный продукт) |
| AttestGuard | Trade finance: выплата при криптографически подтверждённой доставке | Keep → vertical pack (принцип = ядро Verigate) |
| MCP-Security-Check-for-GitHub | Скан MCP-атак перед merge | Keep → dev-security funnel + кредиблити |
| AegisForge | Multi-agent security research farm | Keep отдельно: R&D/monitoring, не продукт |
| RWA-Agent-Guardian, agent-guardian-cwf, agent-security-subnet, agent-guardian-arbitrum, agentic-wallet-guardian-v3 | 5 вариаций guardian | **Archive**: лучшие идеи → packs; зомби-форки вредят бренду |
| p2p-swarm-agent | Ed25519 + Sui swarm coordination | Keep: reusable-компонент; кандидат в agent-to-agent authorization протокол |
| cashmere-solana-sig-bypass | Security research | Keep archived: иммунитет-аргумент для security-треков |
| arcium-node, tashi-node, titan-node, unichain-node, blockchain-nodes | Ноды сетей | Keep: операционная инфраструктура |
| xj-scanner | Jeep ECU + AI-агент, $3 Arduino | Keep: killer-demo «gate между агентом и физическим миром» |
| btc-ai-marketplace, portalpilot, portamargin, FANOVA, open-duet, cinecode, jcode, canopy, hyperframes, vertex-agent, foxmq-warmup, foxmq-warmup-upgraded | Разные направления вне фокуса | Archive до 2027 (не удалять: история вклада) |
| telegram-growth, instagram-agent-skill, claude-video-effects, claude-code-ultimate-guide, deslop-please | Контент/рост | Keep: GTM-машина (демо, distribution) |
| ex-ussr-kinship-research | Личное | Keep, вне публичного периметра бренда |

## 5. Архитектура (текущая + дозавозка)

**Уже есть (не трогать):** `core/` engine (policy, capabilities, dynamic authority, one-time authorization), `enforcement/` (fail-closed router), `attest/`, `adapters/`, `contracts/`, `x402/`, `api/`, Anna UI, offline verifier, proof/evidence layer, USDC-пилот на Base Sepolia.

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

**Инварианты (наследуем из AGENTS.md):**
- Решение ≠ право на исполнение; только ALLOW минтит Authorization.
- Authorization короткоживущая, nonce-bound, привязана к точному fingerprint действия.
- Подмена после подписи обязана падать на границе исполнения; replay и expiry отклоняются.
- BLOCK = ноль побочных эффектов.
- Ядро protocol-agnostic; интеграции — в adapters/packs.

**Дозавозка (коммерческий контур, вне core):**
1. **Hosted API** — публичный инстанс с metered-биллингом; API-ключи, rate limits, tenant-изоляция политик.
2. **Verigate Console** — dashboard политик + live audit trail + браузерный offline-верификатор receipt'ов.
3. **Agent SDK** — `verigate.protect(intent)` ≤5 строк; официальный путь миграции из `agent-guardrail`.
4. **Session-Channel adapter** — лимит сессии, offchain стрим, onchain сеттлмент (MPP-паттерн).
5. **Evidence Export** — выгрузка подписанных receipt'ов/манифестов для внешнего аудита (enterprise-требование).
6. **Крипто-агильность (roadmap)** — профили подписи в `proof_profiles` с путём миграции на гибридные/постквантовые схемы; не блокирует MVP.

**Инфраструктура/БД:** state и nonce-учёт уже в `core/storage.py`; для hosted-версии — PostgreSQL (строгая уникальность nonce), Redis для rate limits, Kubernetes/Docker (Dockerfile/compose уже есть). Данные чувствительны — приватность по `PRIVACY.md`.

## 6. Бизнес-модель

- **Ядро MIT** — стратегия открытого протокола: доверие + распространение + невозможность «отобрать» стандарт.
- **Деньги — hosted Verigate:**
  - **Free:** локальный/self-hosted, ограничения по объёму. Воронка из OSS.
  - **Team (~$99/мес):** hosted API, консоль, аудит-trail, базовые лимиты authorizations.
  - **Scale (metered, per-authorization):** цент за подписанное решение на больших объёмах + SLA.
  - **Enterprise (custom):** on-prem/VPC, evidence export, комплаенс-сопровождение, интеграции.
- **Первый клиент:** (a) x402-сервис-провайдеры на Base (45% x402-транзакций) — им нужен governance-badge для enterprise-клиентов; (b) команды agent-frameworks, которым клиенты запрещают «агента с неограниченным кошельком».
- **Первая выручка (реалистично):** Team-tier подписки от платформ, запускающих платящих агентов, + консалтинг по внедрению governance в первые 2–3 enterprise (финансирует разработку).
- **Стратегия роста:** OSS-доверие → хакатоны как GTM/track-record (packs, не форки) → контент-репозитории как дистрибуция → hosted-подписка → стандарт.
- **Защита от копирования:** (1) fail-closed семантика с годами вылизанных краевых случаев (replay, tamper, expiry, nonce-consumption) — уже готова; (2) offline-верификация «не доверяй нашему серверу» — редкая архитектурная честность; (3) публичная evidence-культура (Anna-записи честно размечены) — доверие не копируется кодом; (4) protocol-agnostic — конкурент, привязанный к одному рельсу, проигрывает смене рельса.

## 7. Roadmap — MVP за 10 дней (коммерческий, не хакатонный)

| День | Задача | Критерий готовности |
|---|---|---|
| 1 | Зелёный CI на `pilot/hosted-usdc-authorizations` (4 джобы) | Все джобы зелёные на head ✅ 2026-12-01 |
| 2 | Один одобренный низкоценный test-USDC на Base Sepolia + on-chain подтверждение + независимая проверка подписанного receipt | Tx hash + верифицированный receipt зафиксированы в checkpoint |
| 3 | Hosted API за публичным доменом: `/v1/check`, `/v1/public-key`, `/health` | Внешний curl с таймзоны клиента работает |
| 3 | Hosted API за публичным доменом: `/v1/check`, `/v1/public-key`, `/health` | Внешний curl с таймзоны клиента работает |
| 4 | Tenant-изоляция + API-ключи + rate limits | Разные ключи не видят чужих политик |
| 5 | Verigate Console MVP: список политик, live audit trail | Открытие в браузере, обновление в реальном времени |
| 6 | Браузерная offline-проверка Ed25519-receipt (в Console) | Receipt проверяется без обращения к серверу |
| 7 | Agent SDK `verigate.protect(intent)` + пример интеграции | README-пример запускается ≤5 строк кода |
| 8 | Session-Channel adapter (MPP-паттерн) demo | Лимит сессии соблюдён, сеттлмент по закрытию |
| 9 | Landing: тарифы, self-service onboarding, форма заявки | Публичная страница отвечает |
| 10 | Подключение metered-биллинга (Stripe) + smoke-тест оплаты | Тестовая транзакция проходит |

После MVP (месяцы 2–3): Enterprise evidence export → пилоты с 2–3 платформами → публикация Verigate Protocol Spec (кандидат в стандарт).

## 8. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| RPC/кошелёк для live-платежа ещё не готов | Полный цикл на mock-broadcast; публично именовать как test-execution. Никогда не завышать статус (правило AGENTS.md). Live — при готовности операторского кошелька |
| «Ещё один guardrail»-восприятие | Дисциплина позиционирования: продаваемая ценность — авторизация + аудит + доказательство, не «ограничение агента» |
| Enterprise-цикл продажи долог | Ранняя выручка с платформ/Team-tier; консалтинг финансирует продукт |
| Смена платёжного рельса (x402 → MPP/AP2) | Protocol-agnostic core + adapter-слой; смена рельса = новый adapter, не переписывание |
| Размывание фокуса (72 репо) | Карта §4 — консенсус; новые идеи = pack/adapter, не новый репозиторий без причины |

## 9. Ответ на главный вопрос

*«Если Verigate станет мировым стандартом через 10 лет, что должно существовать сегодня?»* — Протокол, который нельзя «отозвать»: MIT-ядро с fail-closed семантикой, независимо проверяемые доказательства, живой публичный track-record честно размеченных результатов, и hosted-сервис, который продаёт не доступ к функциям, а уверенность и комплаенс. Всё остальное — packs и adapters поверх.
