# notion-okf

[English](./README.md) | **한국어**

단일 노션 데이터베이스를 **Open Knowledge Format (OKF v0.3)** 번들 구조로 설계해, AI 에이전트가 **Notion MCP**로 더 적은 호출과 토큰으로 조회하면서 필요할 때 로컬 OKF 번들로 1:1 내보낼 수 있게 해주는 스킬과 도구 모음입니다.

백그라운드 동기화 데몬이나 별도의 노션 Integration 토큰이 필요하지 않습니다.

## 왜 필요한가

일반적인 Notion MCP 사용 방식은 워크스페이스 전체 검색과 무작위 `notion-fetch` 호출이 반복되기 쉽습니다. 하나의 노션 데이터베이스를 OKF 규격으로 정리하고 `notion-okf` 스킬과 함께 쓰면 일반적인 조회가 **2턴**으로 압축됩니다.

1. `Active Index` 저장 뷰(`mode: "view"`, `filter_properties: "visible"`)를 1회 조회해 `Name`, `Slug`, `Type`, `Status`, `Description`, `Tags`, `Related`만 가볍게 확인합니다.
2. 조건에 맞는 1~3개 페이지만 골라 병렬로 `notion-fetch`합니다.

오프라인 스냅샷이나 Git 버전 관리가 필요할 때는 같은 데이터베이스를 표준 OKF v0.3 폴더(`index.md` + `concepts/<slug>.md`, YAML 1.2 frontmatter 및 상대 링크 자동 치환)로 바로 변환할 수 있습니다.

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
│   ├── README.md                     # 36회 반복 v2 Notion MCP 벤치마크 리포트 (영문)
│   ├── README.ko.md                  # 36회 반복 v2 Notion MCP 벤치마크 리포트 (한국어)
│   ├── dataset.json                  # 30개 개념 NovaPay 테스트 데이터셋
│   └── results_v2_raw.json           # 회차별 소요 시간, 호출 수, 페이로드 및 토큰 로그
├── examples/
│   └── sample-bundle/                # Export 결과물 예시 OKF v0.3 번들
└── tests/
    └── test_build_bundle.py          # build_bundle.py 단위 테스트
```

## 벤치마크 요약 (v2, 총 36회 실행)

30페이지 지식 베이스 × 3개 비교군 × 4개 독립 질문(단일 조회, 2-hop 연결, `deprecated` 함정, 없는 정보 판별) × `n=3` 반복 실행(36회 전체 정답률 100%):

| 조건 | 총 MCP 호출 (12회 합계) | 질의당 호출 (중앙값) | MCP 페이로드 (중앙값) | `deprecated` 오조회 | 비캐시 입력 토큰 (중앙값) |
|---|---:|---:|---:|---:|---:|
| Group A (일반 위키 + 노션 플러그인 자율 사용) | 122회 | 8.5회 | 27.0 KB | 1건 | 25,152 |
| Group B (OKF DB + 자율 사용, 스킬 없음) | 113회 | 8.5회 | 38.9 KB | 6건 | 36,279 |
| **Group C (OKF DB + `notion-okf` 스킬)** | **44회 (-64%)** | **3.5회** | **19.0 KB (-30% / -51%)** | **0건** | **22,420** |

- **구조와 스킬은 한 세트**: 스킬 없이 OKF DB만 쓰는 경우(Group B)는 DB 페이지마다 스키마 메타데이터가 중복 로드되고 `deprecated` 문서까지 조회해 오히려 일반 위키보다 불리했습니다.
- **연속 대화와 대형 워크스페이스에서 효과 극대화**: 새 세션 첫 질문에서는 `SKILL.md`와 도구 스키마를 읽는 일회성 준비 시간(약 8~10초)이 들지만, 같은 대화의 2번째 질문부터(또는 100페이지 이상 워크스페이스)는 **MCP 호출 -64% 절감**이 곧바로 응답 속도와 비용 절감으로 이어집니다.

질문별 상세 결과와 원본 로그는 [benchmarks/README.ko.md](./benchmarks/README.ko.md)에서 확인할 수 있습니다.

## 스킬 설치

`skills/notion-okf` 폴더를 사용하는 에이전트의 스킬 경로에 복사합니다.

- **Antigravity (워크스페이스)**: `.agents/skills/notion-okf/`
- **Antigravity (전역)**: `~/.gemini/config/skills/notion-okf/`
- **기타 Agent Skills 호환 도구**: 각 도구의 `skills/` 디렉터리에 `skills/notion-okf/` 복사

Notion MCP 플러그인(`https://mcp.notion.com/mcp`)이 연결되어 있어야 합니다.

## 사용 예시

스킬 설치 후 에이전트에게 자연스럽게 지시하면 됩니다.

- **새 노션 OKF DB 생성 (Bootstrap)**:
  > "`notion-okf` 스킬로 노션에 OKF 지식 데이터베이스를 하나 만들어줘."
- **MCP로 빠르게 조회 (Query)**:
  > "OKF 노션 DB에서 인증 토큰 갱신 정책을 확인해줘."
- **새 개념 기록 또는 초안 채우기 (Curate)**:
  > "방금 정리한 아키텍처 결정을 OKF 노션 DB에 추가해줘."
- **로컬 OKF 번들로 내보내기 (Export)**:
  > "OKF 노션 DB를 `./docs/knowledge-bundle`에 export하고 검증해줘."

## CLI 사용법 (`build_bundle.py`)

Python 3.10+ 환경에서 외부 패키지 설치 없이 표준 라이브러리만으로 동작합니다.

```bash
# Export한 JSON 파일로부터 OKF v0.3 번들 생성
python skills/notion-okf/scripts/build_bundle.py build \
  --input export.json \
  --output ./my-bundle \
  --title "My Knowledge Bundle"

# OKF v0.3 번들 검증
python skills/notion-okf/scripts/build_bundle.py validate ./my-bundle
python skills/notion-okf/scripts/build_bundle.py validate --strict ./my-bundle
```

## 테스트 실행

```bash
python -m unittest discover -s tests -v
```

## 라이선스

MIT
