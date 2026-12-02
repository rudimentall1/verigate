# GENESIS PLAN — Verigate: The Authorization Layer for the Agentic Economy

> **Статус документа:** активная стратегия (живой документ).
> **Владелец:** Founder/CTO. **Обновлено:** 2026-12-02.
> **Правило истины:** факты отличать от допущений; проверенные вещи помечать как проверенные, планы — как планы (правила из `AGENTS.md` сохраняют силу и здесь).

---

## 0. CHECKPOINT (живой журнал изменений)

> Этот раздел обновляется при каждом значимом изменении. Новые записи сверху.

### 2026-12-02 — Исправление SDK test fixture и обязательный merge gate

**Наблюдение (проверено по GitHub Actions):**
- Main tip `d2068a14dda366d2fe6ab498134ed438fbba1223` после PR #99 имеет красный `test` job: 6 из 753 тестов `test_verigate_sdk` падали с `AttributeError: _identity` до assertions. `contracts`, `anna-ui` и `container` прошли.
- Причина: тестовый fixture создавал `VerigateGuard` через `__new__`, но не инициализировал `_key` и `_identity`, которые production `__call__` использует для подписи `ActionIntent`.
- Issue #111 содержит полный исправленный исходник. Он создаёт реальный in-memory Ed25519 key и identity через production `public_identity()`; HTTP client остаётся stub. Дополнительно проверяется совпадение `identity_id` запроса с identity подписанта.
- Исправление закоммичено в `fix/sdk-guard-test-init`: `996cb7371ad7c023ea2ec90138ffac9efff00cf3`. PR #112 открыт в `main`. На момент записи CI PR ещё выполняется; локальный запуск `python -m unittest tests.test_verigate_sdk` в среде GitHub-коннектора недоступен и не заявляется как выполненный.

**Правило merge-дисциплины (обязательно для всех веток и PR):**
- Не вливать PR, если его `test` job не завершился `success` на точном HEAD PR.
- Перед merge проверить все обязательные jobs и отсутствие ожидающих проверок; зелёный статус старого коммита не засчитывается.
- После каждого merge и после каждого каскада merge-операций повторно проверить CI на актуальном `main` HEAD. Если `test` красный или pending — остановить дальнейшие merge.
- CI-flake не считать зелёным и не маскировать как инфраструктурную проблему: rerun, установить причину, получить успешный результат на точном HEAD.
- Merge gate — часть fail-closed продукта и его продаваемого evidence/track record.

### 2026-12-02 — P1 закрыт (живой USDC-трансфер верифицирован); рыночная боль подтверждена Bain; оператор подтвердил консенсус

**Сделано (проверено):**
- Второй live-прогон пилота закрыл P1: tx `0x0f031c5263bcfed6eaab7c109bf250ab28a1ceb47c41c50d6ccaf6ec36d793f3` (Base Sepolia, блок 66095921, success, 120+ подтверждений на момент проверки 2026-12-01, авторизованный calldata — точное совпадение). SUBMITTED-receipt с реальным tx hash; evidence-пара Run 1 (честный FAILED-note) / Run 2 (SUBMITTED) зафиксирована в PR #94 вместе с фикс-ом идемпотентного рерана пилота.
- Рынок: **Bain Agentic AI Cost Governance Survey** (октябрь 2026, n=150; публикация 23.11.2026): >75% фин. лидеров — неожиданные агентные затраты; только **17%** могут автоматически остановить агента на лимите; 30% имеют агентные spend-лимиты; 87% требуют human-review значимых действий агента. Позиционирование доформулировано: продаём **«предотвращение до исполнения + независимо проверяемое доказательство»**, а не «мониторинг расходов» (dashboard объясняет перерасход постфактум — Bain; Verigate предотвращает его до исполнения).
- Конкурентный ландшафт: spend-control/policy layer переполнен одноцелевыми ранними тулами (PinkWallet market map, 28.09.2026); инкамбенты встраивают лимиты в собственные рельсы (AWS AgentCore Payments GA 18.08.2026; Fireblocks Agentic Payments Suite 20.05.2026; Visa TAP; AP2 → FIDO Alliance 28.04.2026) — но привязанные к своим кошелькам/системам. Окно для независимого protocol-agnostic control-слоя оценено в 12–18 месяцев (**оценка, не факт**).
- CI на main зелёный (прогоны 2026-12-01 на `a344ff2` и предшествующих; суммарно 435 прогонов).
- Стратегический аудит репозитория (2026-12-02): ядро `core/`, `enforcement/`, `api/` изучены; вывод — **ядро зрелое, переписывать нечего**; главные риски — merge-дисциплина (PR #94/#95 не в main) и local-disk ключи без KMS (enterprise-блокер, в roadmap).

**Консенсус решений (подтверждён оператором 2026-12-02):**
- Ядро не переписывать, продолжать упаковку. Оператор подтвердил стратегию в целом.
- PR #94 (идемпотентный реран + P1-closed evidence) и PR #95 (hosted API на порту 8001) — **merge в main руками оператора, первоочередно**; ИИ-коннектор merge не выполняет.
- Стек PR #69–83 (wallet-governance, 11 цепных черновиков) — **заморожен до hosted-MVP**: не вливать и не развивать до закрытия Дней 3–10; ветки оставить открытыми, активность прекратить.
- Buyer-value формулировка: «каждое действие агента авторизовано детерминированной политикой, остановлено на лимите **до** исполнения, и подтверждено подписанным receipt'ом, который ваш аудитор проверит оффлайн, не доверяя нашему серверу».

**Требуется (оператор, порядок):**
1. Merge **PR #94** → main; убедиться в зелёном CI на merge-коммите.
2. Merge **PR #95** → main (после зелёного CI на ветке).
3. День 3: идентифицировать/остановить посторонний процесс на порту 8000 (PID 3469999), поднять verigate-api на **8001** за публичным доменом.
4. После этого — Дни 4–10 по §7.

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

## 2. Почему сейчас (рынок, проверено 02.12.2026)

| Факт | Значение | Источник |
|---|---|---|
| x402 lifetime | 196 млн транзакций, $42M на 12 сетях (01.11.2026) | Fireblocks / agenteconomy.to |
| Post-speculation floor | −92% от пика дек-2025; стабильные 4–6 млн/мес | agenteconomy.to / Chainalysis |
| Time-to-first-payment | 73 дня (конец 2025) → 18 минут (Q3 2026) | Chainalysis |
| Budget stickiness | 89% кошельков Q2-2026 пополняются повторно в 30 дней | Chainalysis |
| Session channels | MPP-style: предавторизация лимита, offchain стрим, onchain сеттлмент | Fireblocks (ноябрь 2026) |
| Governance Divide | Enterprise не внедряет агентные платежи без governance-слоя | Fireblocks (ноябрь 2026) |
| Неожиданные агентные затраты | **>75%** фин. лидеров; авто-остановка агента на лимите есть только у **17%**; агентные spend-лимиты — у 30% | Bain Agentic AI Cost Governance Survey, окт 2026 (публикация 23.11.2026, n=150) |
| Human-review не масштабируется | 87% требуют human-review значимых действий агента; лишь 9% допускают автономность | Bain, 23.11.2026 |
| Spend-control layer переполнен | Одноцелевые ранние тулы; инкамбенты встраивают лимиты в собственные рельсы (AWS AgentCore GA 18.08.2026; Fireblocks APS 20.05.2026; Visa TAP; AP2 → FIDO 28.04.2026) | PinkWallet market map 28.09.2026; Systems Over Signals 26.10.2026 |
| Рынок | $3–5 трлн agentic commerce к 2030 (consumer goods) | McKinsey |

**Вывод:** рельс для агентных платежей стандартен (x402, USDC, Base). Отсутствующий слой — авторизация, аудит, доказательство. Рельс может меняться (MPP, AP2) — Verigate protocol-agnostic, поэтому не привязан к судьбе одного протокола. Конкуренты строятся под рельс; Verigate — над рельсами. Bain квантифицировал боль CFO: мониторинг объясняет перерасход постфактум; Verigate **предотвращает** его до исполнения и даёт аудируемое доказательство после. Покупаемое — не «безопасность агентов», а **контроль до исполнения и доказательство после**.

## 3. Категория и позиционирование

- **Категория:** Agent Authorization Layer.
- **Не категория:** wallet, payment protocol, firewall, LLM-guardrail, spend-dashboard.
- **Для кого:** платформы с платящими агентами (wedge); фин/ops-лидеры компаний с агентными бюджетами (масштаб); разработчики агентов, которым нужен compliance-badge.
- **Покупаемая ценность:** «Каждое действие агента авторизовано детерминированной политикой, остановлено на лимите до исполнения, и подтверждено подписанным receipt'ом, который ваш аудитор проверит оффлайн, не доверяя нашему серверу».

## 4. Карта экосистемы (консолидация)

| Репозиторий | Роль | Решение |
|---|---|---|
| verigate | Ядро | **CORE — не переписывать, наращивать** |
| verigate-portaldot | Pack-модель | Keep |
| OWNERA, OWNERA-Core | Treasury | Keep → «Verigate Treasury» (не развивать до первого revenue) |
| agent-guardrail | Policy firewall, 46 тестов | Merge как policy-firewall entry point → free funnel |
| aevum-agent-payment-gateway | Платёжный шлюз | Merge → `adapters/` |
| AttestGuard | Trade finance | Keep → vertical pack |
| MCP-Security-Check-for-GitHub | Скан MCP-атак | Keep → dev-security funnel |
| AegisForge | Multi-agent R&D | Keep отдельно |
| 5× guardian-вариации | Зомби-форки | **Archive** |
| p2p-swarm-agent | Ed25519 + Sui swarm | Keep, reusable |
| cashmere-solana-sig-bypass | Security research | Keep archived |
| arcium/tashi/titan/unichain/blockchain-nodes | Ноды | Keep, инфраструктура |
| xj-scanner | Jeep ECU + агент | Keep, killer-demo |
| Прочие вне фокуса | — | Archive до 2027 (не delete) |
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

**Дозавозка (вне core):** hosted API (ключи, rate limits, tenant-изоляция), Verigate Console, Agent SDK, Session-Channel adapter, Evidence Export, крипто-агильность в `proof_profiles`, KMS/HSM-путь для ключей (enterprise-блокер по Grok review — приоритет до enterprise-продаж).

**Инфраструктура:** PostgreSQL для hosted, Redis для rate limits, Docker готов.

## 6. Бизнес-модель

- Ядро MIT; деньги — hosted Verigate: Free (self-host) → Team ~$99/мес → Scale (metered, per-authorization fee) → Enterprise (on-prem, KMS, evidence export).
- Первая выручка (параллельно): платный пилот $8–12k / 2 недели (hosted USDC rail — pricing-hypothesis, валидировать на discovery) + Team-tier + консалтинг по governance.
- Первый клиент (discovery-пайплайн, не подтверждённые покупатели): x402-сервисы на Base и agent-wallet платформы.
- Рост: OSS-доверие → хакатоны (packs) → контент → hosted-подписка → стандарт.
- Moat: fail-closed семантика (архитектура, не feature), offline-верификация evidence, evidence-культура и track-record, protocol-agnostic.

## 7. Roadmap — MVP за 10 дней

| День | Задача | Статус |
|---|---|---|
| 1 | Зелёный CI на пилотной ветке | ✅ 2026-12-01 (`c7d6bbc`) |
| 2 | Live test-USDC + on-chain подтверждение + offline-верификация receipt | ✅ 2026-12-01: tx `0x0f03...93f3` верифицирован (PR #94); **merge PR #94 в main — за оператором** |
| 3 | Hosted API за публичным доменом | 🔄 порт 8001 (PR #95); оператор: остановить посторонний PID 3469999 на :8000, задеплоить |
| 4 | Tenant-изоляция + API-ключи + rate limits | pending (каркас `api/tenancy.py`, `api/auth.py` есть) |
| 5 | Verigate Console MVP | pending |
| 6 | Браузерная offline-проверка Ed25519-receipt | pending |
| 7 | Agent SDK ≤5 строк | 🔄 Реализация в main через PR #99; test fixture регрессия исправляется в PR #112, acceptance — только после зелёного CI на точном PR HEAD и main tip |
| 8 | Session-Channel adapter (MPP) | pending |
| 9 | Landing + тарифы | pending |
| 10 | Metered-биллинг (Stripe) | pending |

**Merge-дисциплина:** стек PR #69–83 (wallet-governance) заморожен до закрытия Дней 3–10; PR #88 (break import cycle) — кандидат в следующую merge-очередь после hosted-MVP. Дополнительно действует обязательный merge gate из checkpoint выше: ни один PR не вливается с красным или pending `test` job; после каждого merge-каскада проверяется актуальный `main` tip.

После MVP: Enterprise evidence export → пилоты с 2–3 платформами → Verigate Protocol Spec.

## 8. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| EIP-7702 delegator блокирует tx | Второй адрес / чистая EOA (ранбук §4) |
| «Ещё один guardrail»-восприятие | Дисциплина позиционирования: «предотвращение + доказательство», не мониторинг |
| Инкамбенты строят governance внутри своих рельсов (AWS, Fireblocks, Visa/Mastercard) | Protocol-agnostic + независимая offline-верификация без вендор-lock-in; их лимиты работают только в их системах |
| Enterprise-цикл долог | Team-tier + консалтинг + платный пилот финансируют разработку |
| Смена платёжного рельса | Protocol-agnostic; новый adapter, не переписывание |
| Размывание фокуса (72 репо, 20+ открытых PR) | Карта §4; новые идеи = pack/adapter; заморозка стека 69–83; merge-очередь |
| Local-disk ключи без KMS | KMS/HSM-путь в §5 до enterprise-продаж |

## 9. Ответ на главный вопрос

*«Если Verigate станет мировым стандартом через 10 лет, что должно существовать сегодня?»* — Протокол, который нельзя «отозвать»: MIT-ядро с fail-closed семантикой, независимо проверяемые доказательства, живой track-record честно размеченных результатов (живой USDC-трансфер верифицирован 2026-12-01), и hosted-сервис, продающий CFO контроль до исполнения и комплаенс после. Всё остальное — packs и adapters поверх.
