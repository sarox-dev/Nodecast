## v1.8.0 (2027-01-01)

- Polish MCP setup guides and settings navigation (8be90f1)
- Give the owner a Library and configurable MCP access (e74d0cf)
- Guide first-run accounts and multi-client MCP setup (58d1f46)
- Guide Nodecast users through ChatGPT MCP setup (b0304f7)
- Authorize ChatGPT MCP with per-Library OAuth grants (5f06bbb)
- Track capture channel separately and expose immediate MCP note reads (5b46499)
- Add authenticated Nodecast MCP preview and capture attribution (ba6126c)
- fix: show saved evidence text and preserve explicit time relations (789ee26)
- feat: add persistent saved-library filters and natural-language dates (3f7c314)
- fix: normalize translated search phrases after real-provider validation (865c30a)
- fix: preserve Ask conditions and identifiers across query translation (02edd1d)
- fix: enforce explicit Ask conditions against original evidence (adaada0)
- Merge verified Ask source diversity and quality baseline (a4564e1)
- test: wait for workspace initialization before replay (e57f234)
- fix: preserve distinct sources in bounded Ask packets (253ec68)
- Merge integrated Ask, onboarding and security improvements (db50531)
- test: close Discord event file before reading on Windows (eb284c7)
- fix: preserve integrated asset versions and document Ask state (e9fa8f0)
- Integrate account, capture and LAN-compatible security hardening (ff89550)
- Integrate reviewed no-AI indexing and workspace tour (004f157)
- Merge current main while preserving local Ask work (459e2b3)
- feat: preserve working onboarding and local Ask improvements (8e7cb02)
- feat: index captures without HTML and guide first-time members (000506e)
- fix: highlight new Discord release version and simplify changelog (77f6a6c)
- fix: deliver Discord notifications for major and minor releases (a4eb6df)
- test: compare serialized PowerShell origins case sensitively (b9ec47f)
- fix: normalize preserved HTTPS origins to browser serialization (56bb51a)
- test: preserve HTTPS scheme case variants in installer reconfiguration (d2aab9a)
- fix: serialize capture quota, share reauthentication limits and preserve HTTPS origins (9694321)
- fix: initialize private writable data directory for standalone Docker runs (9f4f6a4)
- test: read multilingual evaluation fixture as UTF-8 on Windows (f6bbc55)
- fix: rotate authenticated account membership in one transaction (65ba530)
- fix: harden saved content, setup and sessions while preserving LAN access (77e5b8a)


## v1.7.0 (2026-11-06)

- fix: harden capture and provider security boundaries (4970629)
- feat: improve Ask workspace and account switching (ab7d29e)
- feat: add AI-assisted Ask search and cached recall (d4a8e91)
- feat: add optional capture reasons and AI follow-up (ac78e8a)


## v1.6.0 (2026-10-23)

- feat: add cross-platform installation profiles (98dc3a0)
- feat: add evidence-first ChatGPT recall summaries (2b25cfe)
- feat: add multilingual recall foundation (54aa12c)


## v1.5.0 (2026-10-22)

- chore: bump version to 1.4.3 (b93dcdf)
- feat: improve admin AI configuration (2bcc04f)
- feat: add secure account administration and recovery (24d3a6b)
- feat: stabilize workspace UI and account sessions (f6d8e2e)
- Support LibreWolf crypto and async model catalogs (413da3e)
- Fix ChatGPT dynamic OAuth callback (ad0f35b)
- Fix LAN binding and settings loading (85a522b)
- feat: stream evidence-cited recall responses (5b4dd5a)


## v1.4.3 (2026-10-22)

- feat: improve admin AI configuration (2bcc04f)
- feat: add secure account administration and recovery (24d3a6b)
- feat: stabilize workspace UI and account sessions (f6d8e2e)
- Support LibreWolf crypto and async model catalogs (413da3e)
- Fix ChatGPT dynamic OAuth callback (ad0f35b)
- Fix LAN binding and settings loading (85a522b)
- feat: stream evidence-cited recall responses (5b4dd5a)


## v1.4.2 (2026-10-21)

- Fix Docker runtime and static asset requests (16b5904)


## v1.4.1 (2026-10-20)

- fix: harden authentication storage and update boundaries (d9164a7)


## v1.4.0 (2026-10-20)

- feat: add ChatGPT recall workflow and atomic memory UI (0637811)
- chore: add release push helper (52a464b)
- feat: ship AI-first memory workspace v1.4.0 (2290599)
- refactor: migrate knowledge pipeline to atomics (f32d011)


## v1.3.1 (2026-08-19)

- ci: add Discord webhook notification on release (804ac0c)


## v1.3.0 (2026-08-11)

- feat: Library dashboard, Entity View, Facts pipeline, intent detection, comparison, toast system (96494cf)
- feat: Library dashboard, Entity API + View, intent detection, comparison renderer (8bc400a)


## v1.3.0 (2026-07-30)

- feat: Browse dashboard with stats, recent, tags, entities
- feat: GET /api/entities + GET /api/entity/{id} with real capture count
- feat: Entity view (list + detail with sources + related entities)
- feat: Slash command hints dropdown on /, 8 commands
- feat: routeQuery + intent detection (compare, entity match)
- feat: Comparison renderer (side-by-side entity comparison)
- feat: Facts pipeline (DB, AI extraction, /api/facts, /facts view)
- feat: KV Facts tab + Extract Facts button
- feat: Auto-trigger fact extraction after entity extraction
- feat: Toast notification system (showToast from anywhere)
- feat: Tags + facts count in dashboard stats
- feat: /commands without args show all results
- fix: api_fetch_models returns {error: "offline"} instead of 502
- fix: decrypt_api_key fallback (no crash on invalid key)
- fix: _call_ai_model max_tokens keyword
- fix: Infinite scroll — hasMore based on total count
- fix: .env mounted in Docker (consistent ENCRYPTION_KEY)

## v1.2.2 (2026-07-28)

- feat: auto-updater system + entity toggle + health endpoint (5693072)


## v1.2.2 (2026-07-27)

- feat: auto-updater system (cron/Scheduled Task + /api/server/health endpoint)
- feat: include_entity_relations toggle in graph settings (show/hide entity nodes)
- fix: version.json moved to app/ for hot-reload
- fix: graph hamburger menu registered once (no more stale after reload)
- fix: type-relations-all queries 'related' in addition to 'related_to'
- fix: graph stats node count at bottom
- fix: graph shows orphan captures as dimmed simulation nodes
- fix: .env removed from git tracking
- chore: autoUpdate setting saved to server DB, not just localStorage

## v1.2.1 (2026-07-27)

- feat: AI connection typing (Stage 2) + graph overhaul (dbfb0c4)
- feat: edge labels hidden by default, show on zoom≥1.5, node hover, or edge hover (9698c4b)
- feat: add center gravity slider to graph, forceX/forceY pull nodes toward center (c04ba79)


## v1.2.0 (2026-07-21)

- fix: wrap content in #content-view div, toggle single container vs graph-area (685de36)
- fix: graph drag always restarts sim, update forces in-place, hamburger menu, hide search form in graph mode (87a1194)
- feat: graph spacing slider, cleaner D3 sim rebuild (bc253c9)
- feat: graph view with D3.js force-directed layout, global graph endpoint (de7f8b8)
- fix: sqlite3.Row has no .get(), use row['summary'] or '' (460151f)
- fix: remove content from _to_item, captures table has no content column (d62f0bb)
- fix: fetch /api/version for current_version, not just /api/update/check (b36cab5)


## v1.1.1 (2026-07-21)

- fix: release workflow pushes to main, moves tag, updates version.json and CHANGELOG (e7eebe2)
- fix: read from /dev/tty when piping install.sh via curl | bash (38afb8b)
- fix: searxng permission conflict on install, read APP_PORT from .env (9db9831)
- feat: auto-update system with version.json, notification banner, updates settings tab, install TUI (8d3a3a6)


# Changelog

## v1.1.1 (2026-07-21)

- Auto-update system: version.json as single source of truth, update notification banner, Updates settings tab with version info, check for updates, release notes, and install command
- Install scripts: custom directory prompt, APP_PORT from .env, searxng permission fix, /dev/tty for piped install
- CI: auto-bump version.json and CHANGELOG.md on tag push, commit to main before release

## v1.0.0 — Nodecast rebrand (2026-07-13)

### Breaking changes

- Complete rebrand: **Recollect → Nodecast**
- All code, URLs, Docker configs, DB files renamed
- New website: [nodecast.dev](https://nodecast.dev)
- GitHub: [sarox-dev/Nodecast](https://github.com/sarox-dev/Nodecast)
- Extension rebranded as [Nodecast-Extension](https://github.com/sarox-dev/Nodecast-Extension)

### Notes

- Old `recollect.db` files automatically renamed to `nodecast.db`
- Cookie name changed from `recollect_token` to `nodecast_token`
- LocalStorage keys migrated from `recollect.*` to `nodecast.*`
- All old data preserved — no migration needed

## v0.2.0 — AI Tagging & Connections (2026-07-10)

### New Features

**AI Connections (Settings → AI)**
- Add/edit/delete AI providers (OpenAI-compatible APIs)
- Supports local (LM Studio, Ollama) and cloud providers
- API keys encrypted at rest with Fernet (ENCRYPTION_KEY in .env)
- Auto-detect Docker environment: `localhost` → `host.docker.internal`
- Fetch available models from provider endpoint
- Assign providers + models to features (currently: Tag Knowledge Objects)

**AI Tagging**
- Automatic tagging on every new capture save
- Context Builder: 4 priority levels (anchor → metadata → extractor data → document blocks)
- Token-efficient: respects ~2000 token budget, truncates from bottom
- Generates 3-5 tags, one-sentence summary, and 2-3 key concepts
- **Existing tag awareness**: AI sees all previously used tags and reuses them when applicable
- **Tag normalization**: lowercase, hyphen-separated, site-name filtering, deduplication
- Manual tagging: "AI Tag" button in Knowledge Viewer
- Bulk tagging: "Tag all untagged" in Settings → AI
- RETAG all: destructive re-tag with confirmation prompt

**Knowledge Viewer**
- New "AI Analysis" card in Overview tab (tags, summary, key concepts, model)
- New `badge-concept` CSS style for key concepts
- "AI Tag" action button for manual re-tagging

### Infrastructure
- `cryptography` dependency added (Fernet encryption)
- `extra_hosts: host.docker.internal:host-gateway` in docker-compose.yml
- DB migration: `ai_providers`, `ai_feature_assignments`, `capture_ai_tags` tables
- Auto-ENCRYPTION_KEY generation on first startup

### Bug Fixes
- z-index conflict between Settings panel and AI provider modal
- `btn.closest('[data-feature]')` returning the button instead of container
- LM Studio model fetch: fallback to manual model input when connection fails
- `localhost` not reachable from Docker containers (auto-rewritten to `host.docker.internal`)

---

## v0.1.0 — Capture Infrastructure & Knowledge Layer (2026-07-06)

### New Features
- Capture Package JSON schema (URL, source, page_metadata, anchor, tags, project)
- Capture Layout YAML configuration (domain matching, capture type)
- Extension sends full Capture Package with page HTML, OG/Twitter/Schema metadata
- Knowledge Object model with 6 types: document, video, reddit_post, json_ld, anchor, metadata
- GenericHtmlExtractor v3.0 — DOM-ordered content blocks, SPA shell detection
- Config Engine — YAML configs extract with json_var, json_ld, CSS selectors, $meta sources
- YouTubeExtractor (Python) — full video info
- Reddit config — old.reddit.com support with URL rewriting
- URL Rewriting: www.reddit.com → old.reddit.com automatically
- Anchor as Knowledge Object (selected_text, css_selector, xpath, context)
- 4 shared tools: html_tools, path_tools, url_tools
- Markdown + JSON renderers
- Knowledge Viewer: 5 tabs (Overview, Renderers, Knowledge, Raw, History)
- 48 tests passing

### Infrastructure
- Multi-user auth with JWT, bcrypt, SQLite
- Setup flow, login/register, API Token support
- Docker + Docker Compose with SearXNG

---

## v0.0.3 — MVP Release (2026-06-30)

- Browser Extension with highlight → save → API
- Backend with SQLite storage
- Web UI with merged search (saved + web)
- SearXNG meta search engine
- Docker + Docker Compose deployment
