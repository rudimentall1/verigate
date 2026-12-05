# GENESIS PLAN — Verigate: The Authorization Layer for the Agentic Economy

> **Статус документа:** активная стратегия (живой документ).
> **Владелец:** Founder/CTO. **Обновлено:** 2026-12-02.
> **Правило истины:** факты отличать от допущений; проверенные вещи помечать как проверенные, планы — как планы (правила из `AGENTS.md` сохраняют силу и здесь).

---

## 0. CHECKPOINT (живой журнал изменений)

> Этот раздел обновляется при каждом значимом изменении. Новые записи сверху.

### 2026-12-02 — Browser ProofPackage verification passed on feature branch

**Проверка эталонного ProofPackage в браузере: PASS:**
- Локальная browser reference page вернула `VALID — all authority-proof-v1 checks passed`; все **17/17** проверок PASS, включая issuer signature, graph integrity, governance quorum, historical attestor authority, authorization, execution, outcome attestation, learning и post-learning authority.
- Root digest: `acf48b1bf734d0d71930bd53e6d319dd347ccd335d2b089f0c1b64fe82dd988d`.
- Package SHA-256: `093ffac6800185a8c05597de3bb3009173f8161b6179d300eef294834f0145cd`.
- Assertion-set SHA-256: `db44c24b4e52d08a071df5f0dfe86232302430a3f6e4581d93f8842841ed1161`.
- Исправлен Base64 decoder в `ui/verify-package-crypto.js`: корректная обработка padded/unpadded Base64, whitespace и malformed padding/length. Добавлены regression tests; пользовательский Node run: **8/8 PASS**.
- **Trust caveat:** `governance_policy_pinned = NOT PINNED`. Quorum и встроенная governance policy прошли криптографическую проверку, но независимый trusted governance digest не был передан. Не считать roster независимо закреплённым.
- Исходники и тесты записаны в `feature/browser-proof-package-verify`. Это ещё не merge в `main`.

**Оставшиеся merge gates:**
- Сгенерированная standalone HTML page и её build script пока остаются локальными артефактами и должны быть добавлены в репозиторий для воспроизводимой сборки.
- Browser negative tests (tampered package, substituted issuer key, altered signature, wrong governance digest) ещё не выполнены.
- CI для итогового branch head ещё не подтверждён. До закрытия этих пунктов ветку не вливать.

### 2026-12-02 — Vault Transit live integration and rotation verified in CI

**Результат PR #117:**
- PR #117 merged в main commit `2ee8fa9dd088848e677873b9b10365d1af7fd584`.
- Post-merge CI run `46876821607`: все 4 jobs зелёные; **768 Python tests**, **69/69 Anna UI flow tests**, contracts и container checks.
- В test job теперь запускается ephemeral HashiCorp Vault 1.18.3 с Transit engine. Интеграционный тест создаёт Ed25519 key, подписывает/проверяет payload >9 KiB, ротирует ключ и проверяет, что старый signer остаётся на v1, а новый provider использует v2.
- Проверен реальный формат Vault public key: base64 от raw 32-byte Ed25519 key. Адаптер декодирует его и сохраняет PEM fallback.
- Это доказывает совместимость адаптера с реальным Vault Transit API и семантику key-version pinning в CI. Это **не** доказывает работу в customer/production Vault, recovery в production, governance-key KMS или физический HSM.

**Текущий KMS scope:**
- Vault Transit покрывает issuer signing key. Governance signing key остаётся на локальном key path.
- Production Vault deployment, ACL/token provisioning, backup/recovery drill и HSM-backed custody требуют отдельной настройки и проверки.
- Локальный запуск полного test suite без `VERIGATE_VAULT_TEST_ADDR` пропускает live integration class; CI test job поднимает Vault и выполняет оба live-теста.

### 2026-12-02 — ProofPackage export API merged; Evidence Export gate closed

**Реализация и CI проверены:**
- PR #115 merged в main commit `8d771dcdc82dab4901693019acd66fa525adcae8`.
- Добавлен authenticated `GET /v1/evidence/proof-package/{authorization_id}`: строит signed manifest, формирует ProofPackage v1, проверяет пакет перед отправкой, возвращает canonical JSON attachment с `private, no-store`.
- Missing evidence → 404; malformed/invalid signature → 422; публичного доступа к export route нет.
- `docs/PROOF-PACKAGE-EXPORT.md` описывает скачивание и независимую проверку. В README добавлен hosted download workflow.
- PR CI run `46875011761`: 766 Python tests, contracts, container, anna-ui — 4/4 success.
- Post-merge main CI run `46875344729`: 766 Python tests, 69/69 Anna UI flow tests, contracts, container — 4/4 success.
- Проверка подписи на стороне API использует ключ из собственного manifest только для self-consistency. Клиент обязан отдельно pin issuer public key; embedded key сам по себе не является trust anchor.

**Статус Genesis:**
- Evidence Export API gate закрыт; ProofPackage v1 и standalone verifier теперь связаны с hosted API.
- Authority Proof Protocol v1 уже существует. Следующий protocol этап — независимые conformance vectors и межъязыковая проверка SDK/verifier, а не новый формат с нуля.
- `ui/verify.html` проверяет подписанный receipt; полная проверка ProofPackage выполняется standalone `verigate-verify`. Полная browser ProofPackage reference page локально прошла 17/17 проверок на feature branch; генератор/HTML ещё требуется зафиксировать, а negative tests и CI остаются merge gates.

### 2026-12-02 — Main восстановлен; аудит MVP; следующий этап — KMS и платные пилоты

**SDK-регрессия закрыта (проверено):**
- Main HEAD: `39bc13a0621158331a4029b4a578eb179c935c1a`.
- PR #112 исправил fixture в `tests/test_verigate_sdk.py`: реальный in-memory Ed25519 key + production `public_identity()`, HTTP client остаётся stub. Issue #111 закрыт слиянием.
- CI после merge: run `46871843695`, все 4 jobs зелёные (`test`, `contracts`, `container`, `anna-ui`). Python suite на main — 753/753; шесть SDK-тестов проходят.
- Локальная команда `python -m unittest tests.test_verigate_sdk` в GitHub-коннекторе не выполнялась: локального checkout/терминала в этом контуре нет. Не подменять локальный результат GitHub Actions.

**Merge-дисциплина (обязательное правило):**
- Не вливать PR, если его `test` job не завершился `success` на точном HEAD PR.
- Перед merge проверить все обязательные jobs и отсутствие ожидающих проверок; зелёный статус старого коммита не засчитывается.
- После каждого merge и после каждого каскада merge-операций повторно проверить CI на актуальном `main` HEAD. Если `test` красный или pending — остановить дальнейшие merge.
- CI-flake не считать зелёным и не маскировать как инфраструктурную проблему: rerun, установить причину, получить успешный результат на точном HEAD.
- Merge gate — часть fail-closed продукта и его продаваемого evidence/track record.

**Результат проверки GENESIS и репозитория:**
- PR #94 (идемпотентный реран + P1 evidence) и PR #95 (hosted API / port 8001) уже merged в `main`; старое требование ручного merge снято. Публичный deployment за доменом и фактическое состояние процесса на сервере из GitHub не подтверждены.
- В `main` есть hosted API/auth, tenant-scoped SQLite storage, локальный tenant key provider, Vault Transit issuer KMS adapter, token-bucket rate limiter, SDK, browser receipt verifier, session-channel adapter, ProofPackage v1 + authenticated download endpoint + standalone verifier и Authority Proof Protocol v1.
- Ограничения: tenant storage пока SQLite file-per-tenant; rate limiter in-process и выключен без конфигурации; `ui/console.html` — payment-check console, не полноценная SaaS admin console; Stripe usage reporter — интерфейс/адаптерный контракт без подтверждённого production Stripe lifecycle.
- Session-channel adapter ограничивает и фиксирует stream, но сам не перемещает средства: on-chain settlement передан callback вызывающей системе.
- `core/proof_package.py`, standalone `verigate-verify` и `docs/verigate-authority-proof-v1.md` уже существовали. На момент этой записи hosted export route ещё предстояло связать; этот пункт закрыт PR #115 и зафиксирован в более новом checkpoint выше.

**Vault Transit issuer KMS merged в main:**
- PR #113 merged в commit `d7dba62e93e46daaa8993917dc5f0eb9a8032b11`.
- Post-merge CI run `46873829272`: все 4 jobs зелёные (`test`, `contracts`, `container`, `anna-ui`); Python suite — 763/763.
- Реализована удалённая Ed25519-подпись через Vault Transit, tenant→key mapping, pinning версии ключа, startup validation, TLS и fail-closed без fallback на локальный issuer key.
- Это software KMS integration только для issuer signing key. Governance key пока остаётся на локальном key path. Физический HSM не считается поддержанным или проверенным автоматически; это зависит от HSM/managed-key конфигурации Vault и отдельной проверки.
- Customer/production Vault instance, production credentials и HSM не предоставлены. Эфемерная Vault integration/rotation проверена в CI; production deployment/recovery и HSM всё ещё не подтверждены.

**Решение по готовности:**
- Protocol/USDC pilot core и offline proof MVP готовы к ограниченным design-partner пилотам после подтверждения публичного hosted deployment и KMS-пути клиента.
- Полноценный self-service SaaS ещё не готов: PostgreSQL/Redis, RBAC/SSO, полноценная admin console, реальный Stripe billing lifecycle, live KMS/HSM deployment и support/SLO остаются отдельными работами.
- Прайс $8–12k за двухнедельный pilot остаётся гипотезой для discovery, не подтверждённой выручкой или подписанным заказом.

### 2026-12-02 — P1 закрыт (живой USDC-трансфер верифицирован); рыночная боль подтверждена Bain; оператор подтвердил консенсус

**Сделано (проверено):**
- Второй live-прогон пилота закрыл P1: tx `0x0f031c5263bcfed6eaab7c109bf250ab28a1ceb47c41c50d6ccaf6ec36d793f3` (Base Sepolia, блок 66095921, success, 120+ подтверждений на момент проверки 2026-12-01, авторизованный calldata — точное совпадение). SUBMITTED-receipt с реальным tx hash; evidence-пара Run 1 (честный FAILED-note) / Run 2 (SUBMITTED) зафиксирована в PR #94 вместе с фикс-ом идемпотентного рерана пилота.
- Рынок: **Bain Agentic AI Cost Governance Survey** (октябрь 2026, n=150; публикация 23.11.2026): >75% фин. лидеров — неожиданные агентные затраты; только **17%** могут автоматически остановить агента на лимите; 30% имеют агентные spend-лимиты; 87% требуют human-review значимых действий агента. Позиционирование доформулировано: продаём **«предотвращение до исполнения + независимо проверяемое доказательство»**, а не «мониторинг расходов» (dashboard объясняет перерасход постфактум — Bain; Verigate предотвращает его до исполнения).
- Конкурентный ландшафт: spend-control/policy layer переполнен одноцелевыми ранними тулами (PinkWallet market map, 28.09.2026); инкамбенты встраивают лимиты в собственные рельсы (AWS AgentCore Payments GA 18.08.2026; Fireblocks Agentic Payments Suite 20.05.2026; Visa TAP; AP2 → FIDO Alliance 28.04.2026) — но привязанные к своим кошелькам/системам. Окно для независимого protocol-agnostic control-слоя оценено в 12–18 месяцев (**оценка, не факт**).
- CI на main восстановлен после SDK fixture regression: main HEAD `39bc13a`; post-merge run `46871843695`, 4/4 jobs success (2026-12-02).
- Аудит коммерческой готовности (2026-12-02): ядро сохраняем; PR #94/#95 уже в main. Основные оставшиеся блокеры — публичный deployment не подтверждён, hosted storage пока SQLite, rate limits не распределены, нет полного SaaS RBAC/admin console/Stripe lifecycle, KMS/HSM deployment ещё не подтверждён.

**Консенсус решений (подтверждён оператором 2026-12-02):**
- Ядро не переписывать, продолжать упаковку. Оператор подтвердил стратегию в целом.
- PR #94 и PR #95 уже merged в main; их дальнейший merge не требуется. Проверить deployment PR #95 на сервере отдельно.
- Стек PR #69–83 (wallet-governance, 11 цепных черновиков) — **заморожен до hosted-MVP**: не вливать и не развивать до закрытия Дней 3–10; ветки оставить открытыми, активность прекратить.
- Buyer-value формулировка: «каждое действие агента авторизовано детерминированной политикой, остановлено на лимите **до** исполнения, и подтверждено подписанным receipt'ом, который ваш аудитор проверит оффлайн, не доверяя нашему серверу».

**Требуется (оператор, порядок):**
1. Проверить на сервере, что hosted API из PR #95 действительно слушает порт **8001**, доступен за публичным доменом и имеет рабочие TLS/auth/health checks. Исторический PID 3469999 на :8000 требует повторной проверки; не завершать процесс без идентификации владельца.
2. Для первого клиента согласовать pilot scope, supported adapter, trusted issuer key distribution, тестовую среду и способ оплаты.
3. Для KMS-пилота предоставить/развернуть Vault Transit и выдать runtime token с минимальными ACL; не передавать токен в Git.
4. Продолжить §7: закрыть SaaS-операционные пробелы, Evidence Export workflow и protocol conformance.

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

**Уже реализовано в репозитории:** hosted API/auth; tenant-scoped SQLite storage и локальный tenant key directory; базовый token-bucket rate limiter; Agent SDK; browser offline verifier; payment-check console; Session-Channel adapter; proof package + standalone verifier; Authority Proof Protocol v1.

**Дозавозка до hosted SaaS:** PostgreSQL + migrations; Redis/distributed rate limits; организации/users/RBAC/SSO; полноценная admin console; production billing provider/webhooks; KMS/HSM deployment and rotation drills; operational SLO/backup/incident support. Vault Transit issuer adapter и authenticated ProofPackage export endpoint merged; ephemeral Vault API/rotation integration проходит в CI; governance key остаётся локальным, production Vault recovery и HSM-backed custody не проверены.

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
| 2 | Live test-USDC + on-chain подтверждение + offline-верификация receipt | ✅ 2026-12-01: tx `0x0f03...93f3` верифицирован; PR #94 merged |
| 3 | Hosted API за публичным доменом | 🟡 API code/port 8001 merged via PR #95; public DNS/TLS/deployment/health on server not independently verified |
| 4 | Tenant-изоляция + API-ключи + rate limits | 🟡 Basic: tenant API keys + per-tenant SQLite + in-process token bucket; no PostgreSQL/Redis/distributed limits yet |
| 5 | Verigate Console MVP | 🟡 Basic payment-check UI only; no full organization/user/policy/key admin console |
| 6 | Offline verification | 🟡 Signed-receipt UI + standalone CLI are in main; full ProofPackage browser reference run passed 17/17 on `feature/browser-proof-package-verify`; generated page/build script, negative tests and branch CI remain before merge |
| 7 | Agent SDK ≤5 строк | ✅ SDK in main; PR #112 fixed fixture; six SDK tests pass in 763-test main suite and post-merge CI is green |
| 8 | Session-Channel adapter (MPP) | 🟡 Implemented with bounded streaming/tests; on-chain settlement remains caller callback, not a Verigate funds transfer |
| 9 | Landing + тарифы | 🟡 Static landing/pricing exists; SDK snippet now matches the real callable SDK; no validated sales/contact workflow yet |
| 10 | Metered-биллинг (Stripe) | 🔴 Usage reporter contract only; no verified Stripe checkout/subscription/webhook/invoice lifecycle |

**Merge-дисциплина:** стек PR #69–83 (wallet-governance) заморожен до закрытия Дней 3–10; PR #88 (break import cycle) — кандидат в следующую merge-очередь после hosted-MVP. Дополнительно действует обязательный merge gate из checkpoint выше: ни один PR не вливается с красным или pending `test` job; после каждого merge-каскада проверяется актуальный `main` tip.

Следующий этап: (1) production Vault deployment, least-privilege ACL, backup/recovery drill и отдельный governance-key KMS path; (2) protocol conformance vectors и cross-language verifier/SDK tests для существующего Authority Proof v1; (3) завершить browser ProofPackage verifier: зафиксировать standalone HTML/build script, выполнить negative tests и получить green CI; (4) 2–3 paid design-partner pilots по x402/agent-wallet pipeline. Физический HSM, PostgreSQL/Redis, SSO и Stripe остаются отдельными enterprise/SaaS gates.

## 8. Риски и обходные пути

| Риск | Обходной путь |
|---|---|
| EIP-7702 delegator блокирует tx | Второй адрес / чистая EOA (ранбук §4) |
| «Ещё один guardrail»-восприятие | Дисциплина позиционирования: «предотвращение + доказательство», не мониторинг |
| Инкамбенты строят governance внутри своих рельсов (AWS, Fireblocks, Visa/Mastercard) | Protocol-agnostic + независимая offline-верификация без вендор-lock-in; их лимиты работают только в их системах |
| Enterprise-цикл долог | Team-tier + консалтинг + платный пилот финансируют разработку |
| Смена платёжного рельса | Protocol-agnostic; новый adapter, не переписывание |
| Размывание фокуса (72 репо, 20+ открытых PR) | Карта §4; новые идеи = pack/adapter; заморозка стека 69–83; merge-очередь |
| Local-disk ключи без KMS | Vault Transit issuer KMS adapter merged and exercised against ephemeral Vault in CI; governance key remains local; production Vault recovery and HSM-backed custody proof remain required before enterprise claims |

## 9. Ответ на главный вопрос

*«Если Verigate станет мировым стандартом через 10 лет, что должно существовать сегодня?»* — Протокол, который нельзя «отозвать»: MIT-ядро с fail-closed семантикой, независимо проверяемые доказательства, живой track-record честно размеченных результатов (живой USDC-трансфер верифицирован 2026-12-01), и hosted-сервис, продающий CFO контроль до исполнения и комплаенс после. Всё остальное — packs и adapters поверх.


## 2026-12-05 — Browser ProofPackage verifier status note (status only; roadmap unchanged)

- The browser ProofPackage work remains on `feature/browser-proof-package-verify`; no change to the existing roadmap, product priorities, merge discipline, trust requirements or adoption criteria is made by this note.
- CI run [47513323928](https://github.com/rudimentall1/verigate/actions/runs/47513323928) passed `container`, `test`, and `anna-ui`, and passed fixture export after the exporter indentation repair. The `contracts` job then failed in the new negative-test harness: 3/8 tests passed; the failures exposed test adapter assumptions (`Set` normalization and access to a module-scoped SHA helper).
- Commit `0ccc2f1b50e744c21d6a454b753b5176e47d308f` corrects those test-harness assumptions without changing verifier trust or authorization behavior.
- Exact-head CI run [47513621748](https://github.com/rudimentall1/verigate/actions/runs/47513621748) was queued at the time of this note. Therefore browser negative-test CI is still **pending**; the browser reference-vector result remains a separate user-run 17/17 result, with governance policy pin explicitly **NOT PINNED**.
- Continue the existing Day 6 gate as already defined: exact-head green CI, reproducible standalone browser artifact/build path, complete diff review, then a separate follow-up PR. No roadmap status is promoted on the basis of a queued run.
