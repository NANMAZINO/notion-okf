# notion-okf

[English](./README.md) | **한국어**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![OKF](https://img.shields.io/badge/OKF-v0.3-emerald.svg)](./skills/notion-okf/references/schema.md)
[![Python](https://img.shields.io/badge/Python-3.10%2B%20(stdlib%20only)-3776AB.svg)](./skills/notion-okf/scripts/build_bundle.py)
[![Benchmark](https://img.shields.io/badge/Notion%20MCP%20Calls--64%25-orange.svg)](./benchmarks/README.ko.md)

**로컬 동기화나 별도 API 토큰 없이 Notion MCP를 더 빠르고 저렴하고 정확하게 쓰는 방법**

`notion-okf`는 단일 노션 데이터베이스를 **Open Knowledge Format (OKF v0.3)** 번들 구조로 설계해 운영하는 에이전트 스킬 및 경량 도구 모음입니다. AI 에이전트가 **예측 가능한 2턴**으로 필요한 문서만 조회하고, 폐기된(`deprecated`) 문서를 걸러내며, 필요할 때는 언제든 표준 로컬 OKF 마크다운 번들로 1:1 내보낼 수 있습니다.

---

## 동작 방식

```mermaid
flowchart LR
    subgraph Default["일반 Notion MCP 사용"]
        A1[질문] --> A2["워크스페이스 전체 검색 (3~4회)"]
        A2 --> A3["무관한 문서 · deprecated 문서까지 fetch"]
        A3 --> A4["추가 검색 및 재시도"]
    end

    subgraph OKF["notion-okf 적용 (2턴 빠른 조회)"]
        B1[질문] --> B2["1턴: Active Index 뷰 1회 조회"]
        B2 --> B3["2턴: 필요한 1~3개 페이지만 병렬 fetch"]
        B3 --> B4["답변 완료 (deprecated 오조회 0건)"]
    end
```

### 핵심 구조 (노션 DB 1개 = OKF 번들 1개)

**필수 컬럼 5개**와 저장 뷰 1개(`Active Index`, `Status != deprecated` 필터)만 지키면 나머지는 자유롭게 커스터마이징할 수 있습니다.

| 컬럼 | 역할 | 왜 중요한가 |
|---|---|---|
| `Name` | 문서 제목 | 노션 기본 제목 속성 |
| `Slug` | 고정 영문 별명 (`auth-token-policy`) | 노션 제목을 바꿔도 로컬 Export 파일명과 링크가 깨지지 않음 |
| `Type` | 문서 분류 (`concept`, `decision`, `runbook` 등) | OKF v0.3의 유일한 필수 필드 (도메인에 맞게 자유 변경 가능) |
| `Status` | `draft` / `stable` / `deprecated` | 삭제 대신 폐기 표시로 이력 보존 및 검색 노이즈 차단 |
| `Description` | 1~2문장 핵심 요약 | 본문을 열기 **전에** AI가 읽을 페이지를 정확히 고르는 기준 |

그 외 컬럼(`Related`, `Tags`, `Resource`, `Sources`, `Stale After` 또는 사용자 정의 컬럼)은 필요에 따라 자유롭게 추가하거나 생략할 수 있습니다.

---

## 벤치마크 핵심 결과 (실제 36회 실행)

30페이지 지식 베이스 × 3개 비교군 × 4개 독립 질문(단일 조회, 2-hop 연결, `deprecated` 함정, 없는 정보 판별) × `n=3` 반복 실행(**36회 전체 정답률 100%**):

| 조건 | 총 MCP 호출 (12회 합계) | 질의당 호출 (중앙값) | MCP 페이로드 (중앙값) | `deprecated` 오조회 | 비캐시 입력 토큰 (중앙값) |
|---|---:|---:|---:|---:|---:|
| Group A (일반 위키 + 노션 플러그인 자율 사용) | 122회 | 8.5회 | 27.0 KB | 1건 | 25,152 |
| Group B (OKF DB + 자율 사용, 스킬 없음) | 113회 | 8.5회 | 38.9 KB | 6건 | 36,279 |
| **Group C (OKF DB + `notion-okf` 스킬)** | **44회 (-64%)** | **3.5회** | **19.0 KB (-30% / -51%)** | **0건** | **22,420** |

> **핵심 해석**
> - **구조와 스킬은 한 세트**: 스킬 없이 OKF DB만 쓰는 경우(Group B)는 DB 페이지마다 스키마 메타데이터가 중복 로드되고 `deprecated` 문서까지 조회해 오히려 일반 위키보다 불리했습니다.
> - **연속 대화와 대형 워크스페이스에서 효과 극대화**: 새 세션 첫 질문에서는 `SKILL.md`와 도구 스키마를 읽는 일회성 준비 시간(약 8~10초)이 들지만, 같은 대화의 2번째 질문부터(또는 100페이지 이상 워크스페이스)는 **MCP 호출 -64% 절감**이 곧바로 응답 속도와 비용 절감으로 이어집니다.

상세 분석, 질문별 결과, 원본 데이터: [benchmarks/README.ko.md](./benchmarks/README.ko.md)

---

## 설치 방법

### 사전 준비
- **Notion MCP 서버**(`https://mcp.notion.com/mcp`)가 연결된 AI 에이전트
- *(선택, 로컬 OKF Export 사용 시)* Python 3.10+ (표준 라이브러리만 사용, 별도 패키지 설치 불필요)

### 스킬 설치

[최신 GitHub Release](https://github.com/NANMAZINO/notion-okf/releases/latest)에서 `notion-okf-skill.zip`을 내려받아 사용 중인 에이전트의 스킬 경로에 압축을 풉니다.

| 에이전트 / 도구 | 프로젝트 단위 경로 | 전역 경로 |
|---|---|---|
| **Claude Code** | `.claude/skills/notion-okf/` | `~/.claude/skills/notion-okf/` |
| **Codex CLI** | `.agents/skills/notion-okf/` | `~/.codex/skills/notion-okf/` |
| **Cursor** | `.cursor/skills/notion-okf/` | `~/.cursor/skills/notion-okf/` |
| **Antigravity** | `.agents/skills/notion-okf/` | `~/.gemini/config/skills/notion-okf/` |
| **기타 MCP 에이전트** | `AGENTS.md`, `CLAUDE.md` 또는 시스템 프롬프트에 [SKILL.md](./skills/notion-okf/SKILL.md) 내용 연결 | — |

```bash
# Release zip으로 바로 설치 (git clone 불필요)
mkdir -p .agents/skills
curl -fsSL https://github.com/NANMAZINO/notion-okf/releases/latest/download/notion-okf-skill.zip -o notion-okf-skill.zip
unzip -o notion-okf-skill.zip -d .agents/skills && rm notion-okf-skill.zip
```

---

## 빠른 사용 예시

스킬 설치 후 에이전트에게 자연스럽게 요청하면 됩니다.

| 작업 | 프롬프트 예시 |
|---|---|
| **새 OKF DB 생성** | *"`notion-okf` 스킬로 노션 Engineering 페이지 아래에 OKF 지식 데이터베이스를 만들어줘."* |
| **빠른 2턴 조회** | *"OKF 노션 DB에서 웹훅 재시도 정책을 찾아줘."* |
| **문서 기록 · 초안 채우기** | *"이 아키텍처 결정을 OKF 노션 DB에 정리해줘"* / *"방금 만든 빈 페이지 채워줘."* |
| **로컬 OKF Export** | *"OKF 노션 DB를 `./docs/knowledge-bundle`로 export하고 검증해줘."* |

---

## 로컬 OKF Export CLI (`build_bundle.py`)

오프라인 스냅샷이나 Git 버전 관리가 필요할 때 표준 OKF v0.3 번들(`index.md` + `concepts/<slug>.md`, YAML 1.2 frontmatter 및 상대 링크 자동 치환)로 변환합니다.

```bash
# Export한 JSON 파일로부터 OKF v0.3 번들 생성
python skills/notion-okf/scripts/build_bundle.py build \
  --input export.json \
  --output ./my-bundle \
  --title "My Knowledge Bundle"

# OKF v0.3 규격 검증 (--strict 옵션 시 경고도 실패로 처리)
python skills/notion-okf/scripts/build_bundle.py validate --strict ./my-bundle
```

변환 결과 예시는 [examples/sample-bundle/index.md](./examples/sample-bundle/index.md)에서 확인할 수 있습니다.

---

## 저장소 구조

```text
notion-okf/
├── README.md                         # 영문 README
├── README.ko.md                      # 한국어 README
├── skills/
│   └── notion-okf/
│       ├── SKILL.md                  # 에이전트 스킬 (Bootstrap, Query, Curate, Export)
│       ├── references/
│       │   └── schema.md             # 노션 DDL, OKF 매핑표, Export JSON 계약
│       └── scripts/
│           └── build_bundle.py       # 표준 라이브러리 기반 OKF v0.3 빌더 및 검증기
├── benchmarks/
│   ├── README.md                     # 36회 반복 v2 벤치마크 리포트 (영문)
│   ├── README.ko.md                  # 36회 반복 v2 벤치마크 리포트 (한국어)
│   ├── dataset.json                  # 30개 개념 NovaPay 테스트 데이터셋
│   └── results_v2_raw.json           # 회차별 소요 시간, 호출 수, 페이로드 및 토큰 로그
├── examples/
│   └── sample-bundle/                # Export 결과물 예시 OKF v0.3 번들
└── tests/
    └── test_build_bundle.py          # build_bundle.py 단위 테스트
```

## 테스트 실행

```bash
python -m unittest discover -s tests -v
```

## 라이선스

[MIT](./LICENSE)
