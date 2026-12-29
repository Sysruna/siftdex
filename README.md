![siftdex banner](assets/banner.svg)

# siftdex

Permissive HTML-to-Markdown extractor, SSRF firewall, prompt-injection pre-screener, 100-line slicer, and BM25 local search index with MCP 2026-07-28.

- **License**: Apache-2.0 (Python standard library only, zero runtime dependencies)
- **Standalone Default Port**: `:8802`
- **Contracts**: Draft 2020-12 `v0.2.2` (`schemas/contracts/contracts.lock.json`)
- **Protocols**: HTTP/1.1, RFC 9457 `application/problem+json`, Stateless MCP `2026-07-28`

## Quickstart (Standalone)
```bash
python3 -m siftdex.cli serve --host 127.0.0.1 --port 8802
curl -fsS http://127.0.0.1:8802/health
curl -fsS http://127.0.0.1:8802/.well-known/sysruna-service.json
```

## EreOn MSA Integration
Configure `SIFTDEX_URL=http://labs-siftdex:8802` and `EREON_LABS_REGISTRY=1` on `Sysruna/ereon`.

## Verification
```bash
python3 tools/verify_contracts.py
python3 tools/verify_license_zones.py
python3 -m unittest discover -s tests -v
```

- Portal: https://www.sysruna.com/oss/siftdex
