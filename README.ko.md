# Sysruna / siftdex

구조화된 웹 크롤링 추출, 클린 Markdown 인덱싱 및 `factscan` Stage-1 인큐베이션을 제공하는 서비스(`:8802`)입니다.

[English README](./README.md) · [`llms.txt`](./llms.txt) · [`llms-full.txt`](./llms-full.txt) · [서비스 매니페스트](./manifest/sysruna-service.json) · [쇼케이스](https://www.sysruna.com/oss/siftdex?lang=ko)

## 핵심 기능
- 구조화 웹 추출 및 클린 Markdown 인덱싱 파이프라인
- Stateless MCP 5개 도구(`siftdex_extract`, `index`, `search`, `factscan_artifact`, `factscan_search`)
- `siftdex.factscan` 출처 DAG 인큐베이션 통합 및 제로-시크릿 컨테이너(`:8802`)

## 빠른 시작
```bash
git clone https://github.com/Sysruna/siftdex.git
```

## 생태계 호환성 및 라이선스
- **독립 실행 우선**: 다른 모듈 없이 단독으로 설치·실행·검증할 수 있습니다.
- **공통 계약**: Draft 2020-12 JSON Schema(`v0.2.2` 바이트 잠금) 및 RFC 9457 Problem Details 준수.
- **MSA 오케스트레이션**: [`Sysruna/ereon`](https://github.com/Sysruna/ereon) 뒤에 표준 HTTP/MCP 인터페이스로 연결됩니다.
- **라이선스 및 기여**: `Apache-2.0` (`git commit -s` DCO 1.1 서명 필수). 보안 제보: [`SECURITY.md`](./SECURITY.md) / `space@sysruna.com`.
