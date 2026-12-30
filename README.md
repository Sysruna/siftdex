<p align="center">
  <img src="./assets/banner.svg" alt="siftdex — RFC 9309 Web Crawl Extraction & Clean Markdown Indexer" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/Sysruna/siftdex/actions/workflows/ci.yml"><img src="https://github.com/Sysruna/siftdex/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/Sysruna/siftdex/releases/tag/v0.2.2"><img src="https://img.shields.io/badge/Release-v0.2.2-6366f1?style=flat-square" alt="Release v0.2.2" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-3b82f6?style=flat-square" alt="Apache-2.0" /></a>
  <a href="./llms.txt"><img src="https://img.shields.io/badge/AI%20Index-llms.txt-22d3ee?style=flat-square" alt="llms.txt" /></a>
  <a href="https://www.sysruna.com/oss/siftdex"><img src="https://img.shields.io/badge/Portal-sysruna.com%2Foss%2Fsiftdex-0ea5e9?style=flat-square" alt="Portal" /></a>
</p>

# siftdex — RFC 9309 Web Crawl Extraction & Clean Markdown Indexer

[Korean (`README.ko.md`)](./README.ko.md) · [Agent Spec (`llms.txt`)](./llms.txt) · [Full Context (`llms-full.txt`)](./llms-full.txt) · [Showcase](https://www.sysruna.com/oss/siftdex)

> Zero-dependency Python service for structured web extraction, robots/ai.txt compliance, and clean Markdown indexing for AI agents.

## Architecture & Open-Standards Design

`siftdex` distills raw HTML/web content into clean, token-efficient Markdown documents and structured snippets suitable for RAG and agent tool loops — enforcing **RFC 9309** crawler etiquette and deterministic deduplication without storing third-party credentials.

- **RFC 9309 & ToS-safe boundaries**: Built to respect `robots.txt` / content-usage signals and isolate untrusted markup before it reaches an LLM context window.
- **Zero external runtime dependencies**: Pure Python 3.12 standard library; deploys cleanly in a `read_only: true`, `cap_drop: ALL`, `96 MB` container.
- **Interoperable contract**: Byte-pinned Draft 2020-12 shared contracts (`v0.2.2`), RFC 9457 Problem Details, and stateless MCP `2026-07-28`.

## Quickstart (Standalone)

```bash
# Python CLI
python3 -m siftdex.cli serve --host 127.0.0.1 --port 8802

# Docker
docker build -t sysruna-siftdex .
docker run --rm -p 127.0.0.1:8802:8802 --read-only --cap-drop ALL sysruna-siftdex
```

## Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` / `/ready` | Liveness and readiness probes |
| `GET` | `/.well-known/sysruna-service.json` | Service manifest & MCP tool index |
| `GET` | `/.well-known/oauth-protected-resource` | OAuth 2.1 protected resource metadata |
| `GET` | `/llms.txt` | Agent-readable guide |
| `POST` | `/mcp` | Stateless MCP `2026-07-28` JSON-RPC endpoint |

## Stateless MCP `2026-07-28` Usage

```bash
curl -fsS -X POST http://127.0.0.1:8802/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'

curl -fsS -X POST http://127.0.0.1:8802/mcp \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"siftdex_extract","arguments":{"url":"https://example.com","html":"<main><h1>Spec</h1><p>Clean text</p></main>"}}}'
```

Exposed tools: `siftdex_extract`, `siftdex_index`, `siftdex_search`.

## Integration with `Sysruna/ereon`

```bash
export SIFTDEX_URL=http://127.0.0.1:8802
```

Optional environment variables: `SIFTDEX_HOST` (default `127.0.0.1`), `SIFTDEX_PORT` (default `8802`), `SIFTDEX_API_TOKEN` (optional Bearer auth).

## Verification

```bash
python3 tools/verify_contracts.py
python3 tools/verify_license_zones.py
python3 -m unittest discover -s tests -v
```

<!-- sysruna-ecosystem-v022 -->
## Sysruna Agent-Native Control Plane (31 Modular Repositories)

Every module in the **[Sysruna](https://github.com/Sysruna)** ecosystem is **100% standalone**, vendor-neutral, licensed under **Apache-2.0**, and shares **byte-pinned `v0.2.2` Draft 2020-12 JSON Schema contracts**, **RFC 9457 Problem Details**, and **stateless MCP `2026-07-28`**. Compose any subset independently or orchestrate **29 registered downstream services** behind [`Sysruna/ereon`](https://github.com/Sysruna/ereon) (`factscan` incubates Stage-1 inside `siftdex`).

- **Identity & Secrets**: [`ufq-id`](https://github.com/Sysruna/ufq-id) · [`safedok`](https://github.com/Sysruna/safedok) · [`sigpass`](https://github.com/Sysruna/sigpass)
- **Governance, Evaluation, Grants & Discovery**: [`rolemd`](https://github.com/Sysruna/rolemd) · [`vestmd`](https://github.com/Sysruna/vestmd) · [`agentapis`](https://github.com/Sysruna/agentapis) · [`toolskim`](https://github.com/Sysruna/toolskim) · [`gorigate`](https://github.com/Sysruna/gorigate) · [`spanproof`](https://github.com/Sysruna/spanproof) · [`seednow`](https://github.com/Sysruna/seednow) · [`factscan`](https://github.com/Sysruna/factscan)
- **Memory, Kinship & Routing**: [`memseal`](https://github.com/Sysruna/memseal) · [`wayve`](https://github.com/Sysruna/wayve) · [`fromfive`](https://github.com/Sysruna/fromfive) · [`folkdex`](https://github.com/Sysruna/folkdex)
- **Execution, Browser, Voice, KVM, Spatial & Alerts**: [`kaged`](https://github.com/Sysruna/kaged) · [`leowser`](https://github.com/Sysruna/leowser) · [`clearsip`](https://github.com/Sysruna/clearsip) · [`knokup`](https://github.com/Sysruna/knokup) · [`brefin`](https://github.com/Sysruna/brefin) · [`cellvane`](https://github.com/Sysruna/cellvane) · [`siftdex`](https://github.com/Sysruna/siftdex) · [`keyhelm`](https://github.com/Sysruna/keyhelm) · [`tiltmo`](https://github.com/Sysruna/tiltmo)
- **Orchestration, Stage, Intents, Intake & Settlement**: [`ereon`](https://github.com/Sysruna/ereon) · [`syncdok`](https://github.com/Sysruna/syncdok) · [`relaypad`](https://github.com/Sysruna/relaypad) · [`vroker`](https://github.com/Sysruna/vroker) · [`mimeroom`](https://github.com/Sysruna/mimeroom) · [`podtap`](https://github.com/Sysruna/podtap) · [`askbay`](https://github.com/Sysruna/askbay)

Indexes: [Portal (`www.sysruna.com/oss`)](https://www.sysruna.com/oss) · [Org Profile](https://github.com/Sysruna) · [OSS Benchmarks](https://github.com/Sysruna/.github/blob/main/docs/OSS_BENCHMARKS.md) · [`llms.txt`](https://www.sysruna.com/llms.txt) · [`llms-full.txt`](https://www.sysruna.com/llms-full.txt)
<!-- /sysruna-ecosystem-v022 -->
