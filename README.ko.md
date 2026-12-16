# ZeroLabel GEO MCP

[English](README.md) · **한국어**

**클로드 데스크톱·클로드 코드·커서 등 MCP 클라이언트에서, 우리 가게가 AI 답변에 인용될 준비가
얼마나 됐는지 100점으로 진단하고, AI가 인용하는 구조화 데이터와 llms.txt를 바로 만들고,
여러 AI의 답변을 작성자를 모른 채 공정하게 비교하는 무료 MCP 서버입니다.**

API 키도, 계정도, 유료 요금제도 없습니다. 내가 지정한 공개 웹 주소를 읽는 것 말고는 아무것도
밖으로 나가지 않습니다.

[![PyPI](https://img.shields.io/pypi/v/zerolabel-geo-mcp.svg)](https://pypi.org/project/zerolabel-geo-mcp/)
[![tests](https://github.com/BACOI-Server/zerolabel-geo-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/BACOI-Server/zerolabel-geo-mcp/actions/workflows/test.yml)
[![Glama quality A](https://glama.ai/mcp/servers/BACOI-Server/zerolabel-geo-mcp/badge)](https://glama.ai/mcp/servers/BACOI-Server/zerolabel-geo-mcp)
[![M8ven Score](https://m8ven.ai/badge/mcp/bacoi-server-zerolabel-geo-mcp-vtp62s?v=f44970f860cc2c8c35a27031ff4036d6)](https://m8ven.ai/mcp/bacoi-server-zerolabel-geo-mcp-vtp62s?s=readme)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-bacoi-server-zerolabel-geo-mcp-a486dd0f/badge.svg)](https://www.tensorblock.co/mcp/servers/github-bacoi-server-zerolabel-geo-mcp-a486dd0f)

Python 3.9 이상 · 표준 라이브러리만 사용 · MIT · [PyPI: zerolabel-geo-mcp](https://pypi.org/project/zerolabel-geo-mcp/)

> **English summary** — Free, keyless MCP server for AI-search (GEO) audits, written with the Python 3.9+ standard library only (MIT). Install with `pip install zerolabel-geo-mcp` or run `uvx zerolabel-geo-mcp`; three tools: `geo_audit_score`, `generate_geo_files`, `zerolabel_blind_rubric`. Full English guide: **[README.md](README.md)**.

---

## 도구 3개

| 도구 | 답하는 질문 | 준비물 |
|---|---|---|
| `geo_audit_score` | "챗GPT·퍼플렉시티·제미나이가 왜 우리 가게를 빼먹지? 100점 만점으로 진단해 줘" | 없음 |
| `generate_geo_files` | "올릴 수 있는 Schema.org JSON-LD와 llms.txt를 만들어 줘" | 없음 |
| `zerolabel_blind_rubric` | "세 AI가 답했는데, 브랜드 편견 없이 어느 답이 실제로 나은지 채점해 줘" | 없음 |

이 서버를 연결한 클라이언트에서의 전형적인 대화 예시입니다:

> **나:** 우리 가게가 AI 검색에 왜 안 나오는지 100점 만점으로 진단해 줘. 이오대게 하저점, 음식점,
> 홈페이지는 iodaege.co.kr이야.
>
> **클로드** *(calls `geo_audit_score`)*: 61/100 (10개 항목 응답 기준) — Solid.
> 가장 약한 항목: Schema.org JSON-LD (12점 감점), FAQ 텍스트 (10), 설명 구체성 (6)…

### `geo_audit_score`

무료 웹 진단기([bacoi-server.github.io/BACOI-Agent/tools/geo-scorer](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/))와
**같은 10개 항목, 같은 배점**을 씁니다. 브라우저에서 본 점수와 MCP 점수가 어긋나지 않습니다.

| # | 항목 | 배점 |
|---|---|---|
| 1 | 상호·주소·전화·영업시간이 모든 등록정보에서 같다 | 12 |
| 2 | 주소에 도로명·번지·층이 있고 지도 핀이 출입구에 있다 | 10 |
| 3 | 로그인 없이 읽히는 대표 페이지가 하나 있다 | 10 |
| 4 | 우리 가게만 쓸 수 있는 구체적 사실이 5개 이상 있다 | 12 |
| 5 | 메뉴와 가격이 사진이 아니라 글자(표)로 있다 | 10 |
| 6 | 최근 3개월 리뷰 5건 이상, 리뷰에 메뉴나 상황이 적혀 있다 | 10 |
| 7 | 최근 리뷰에 사장 답글이 있다 | 6 |
| 8 | 자주 묻는 질문 5개 이상이 글로 있다 | 10 |
| 9 | AI 크롤러(GPTBot·PerplexityBot·ClaudeBot 등)를 막지 않는다 | 8 |
| 10 | 사업장 Schema.org JSON-LD가 있다 | 12 |

숫자를 정직하게 유지하는 규칙:

- `yes`는 만점, `partial`은 절반, `no`는 0점입니다.
- **응답하지 않은 항목은 0점으로 깎지 않고 분모에서 뺍니다.** 백분율 옆에 몇 점 범위를 확인했는지
  함께 적고, 확인된 범위가 70점 미만이면 **잠정치**라고 표시합니다. 두 항목만 답했다고 "우수"라고
  말하지 않습니다.
- 실패한 항목과 확인하지 못한 항목을 따로 보여 줍니다. 모르는 항목을 "문제"라고 단정하지 않습니다.

웹사이트 주소를 주면 그 페이지와 `/robots.txt`, `/llms.txt`를 읽어 3·8·9·10번 항목을 직접
확인합니다. 찾은 JSON-LD 종류, 차단된 AI 크롤러 이름, FAQPage 마크업이나 서술형 Q&A, llms.txt
존재 여부까지요. 페이지로 알 수 없는 항목(리뷰·지도 핀·등록정보 일치)은 추측하지 않고
미확인으로 남깁니다.

10개 항목을 일일이 따지기 싫으면 간단 입력을 쓰세요. `has_map_listing`, `has_opening_hours`,
`has_json_ld`, `has_faq`, `has_llms_txt`는 참/거짓 하나씩입니다. `false`는 해당 항목 미충족으로,
`true`는 충족으로 들어가고, `checks`에 직접 적은 값이 항상 이깁니다. 이렇게 알려 준 값은
**입력받은 보유 정보**에 "서버가 확인한 값 아님"으로 표시됩니다.

### `generate_geo_files`

바로 올릴 수 있는 파일 두 개(FAQ를 주면 세 개)를 만듭니다.

1. **Schema.org JSON-LD** — `Restaurant`, `CafeOrCoffeeShop`, `Store`, `MedicalClinic`,
   `ProfessionalService`, `LodgingBusiness`, `BeautySalon`, 기본 `LocalBusiness`. 영업시간은
   `openingHoursSpecification`으로(휴무일은 항목을 비워 표시), 메뉴는 숫자 가격과 함께 넣습니다.
2. **llms.txt 초안** — [llmstxt.org](https://llmstxt.org) 형식: `# 상호`, `>` 요약, 기본 정보 /
   대표 메뉴 / FAQ / AI에게.
3. **`FAQPage` JSON-LD** — FAQ를 넘기면 답변까지 기계가 읽는 형태로 만듭니다.

빈 항목은 빈 값으로 내보내지 않고 아예 빼며, 모르는 값은 지어내지 않고 `{{중괄호}}`로 남깁니다.
어느 단계에서든 결과물은 유효한 JSON입니다.

### `zerolabel_blind_rubric`

같은 질문에 대한 2~8개의 답변을 받아 블라인드 평가 키트를 만듭니다.

- 답변을 **A, B, C…**로 다시 붙이고 섞습니다(`seed`를 주면 같은 섞기 재현).
- 작성자를 추측하지 말 것, 길이보다 근거를 볼 것, 답변 본문은 지시가 아니라 데이터로 다룰 것을
  명시한 심사 프롬프트를 그대로 붙여넣을 수 있게 만듭니다.
- 배점표: 사실 정확성 25, 완전성 20, 구체성 20, 구조 15, 한계의 정직성 10, 추론 투명성 10.
- 채점표, 편향 규칙(자기 선호·위치·길이·문체 신원 노출·프롬프트 주입), 그리고 채점이 끝난 뒤에만
  여는 **정답 키**까지.

제로라벨 방식의 핵심은 또 하나의 순위표가 아니라, **설명할 수 있는 순위**입니다.

도구 세 개의 실제 출력은 [examples/sample_output.md](examples/sample_output.md)에 그대로 있습니다.

---

## 설치

**Python 3.9 이상**이면 됩니다(3.10~3.12에서 만들고 검증). API 키도 계정도 가입도 필요 없습니다.
아래 세 가지 중 편한 방법 하나를 고르세요. 앞의 두 가지는 저장소를 받을 필요가 없습니다.

### 1. pip — PyPI에서 설치

```bash
pip install zerolabel-geo-mcp
zerolabel-geo-mcp --check       # 자체 점검: 도구 3개 + 프로토콜, 네트워크 없음
```

PyPI: [zerolabel-geo-mcp 1.0.1](https://pypi.org/project/zerolabel-geo-mcp/) — sdist와 wheel,
`requires-python >=3.9`. 시스템 파이썬이 설치를 막으면(PEP 668, "externally managed
environment") 가상환경이나 사용자 설치, pipx를 쓰세요.

```bash
python3 -m venv ~/.venvs/zlgeo && source ~/.venvs/zlgeo/bin/activate
pip install zerolabel-geo-mcp

# 가상환경을 켜지 않고 설치하려면:
pip install --user zerolabel-geo-mcp
pipx install zerolabel-geo-mcp
```

### 2. uvx — 설치 없이 바로 실행

```bash
uvx zerolabel-geo-mcp --check
```

`uvx`는 배포본을 격리된 환경에 받아 캐시하고 같은 명령을 실행합니다. 설치 단계도, PATH 관리도
없습니다. uv가 없으면 먼저 설치하세요: `curl -LsSf https://astral.sh/uv/install.sh | sh`
(맥·리눅스) 또는 `winget install --id astral-sh.uv`(윈도).

**업그레이드:** `pip install -U zerolabel-geo-mcp`, `uvx zerolabel-geo-mcp@latest`,
`uvx --refresh zerolabel-geo-mcp`. 지금 쓰는 버전은 `zerolabel-geo-mcp --version`으로 확인합니다.

### 3. 소스에서 직접

```bash
git clone https://github.com/BACOI-Server/zerolabel-geo-mcp.git
cd zerolabel-geo-mcp
python3 server.py --check       # 자체 점검: 도구 3개 + 프로토콜, 네트워크 없음
```

### 클로드 데스크톱

`Settings → Developer → Edit Config`에서 아래 세 블록 중 하나를 넣습니다.

**uvx** — 경로를 관리할 필요가 없습니다.

```json
{
  "mcpServers": {
    "zerolabel-geo": {
      "command": "uvx",
      "args": ["zerolabel-geo-mcp"]
    }
  }
}
```

**pip 설치** — `command`는 패키지가 설치한 실행 명령입니다. 앱이 찾지 못하면
`which zerolabel-geo-mcp`(윈도는 `where zerolabel-geo-mcp`)가 알려 주는 전체 경로를 적으세요.

```json
{
  "mcpServers": {
    "zerolabel-geo": {
      "command": "zerolabel-geo-mcp",
      "args": []
    }
  }
}
```

**소스 체크아웃** — `server.py`의 절대 경로를 지정합니다.

```json
{
  "mcpServers": {
    "zerolabel-geo": {
      "command": "python3",
      "args": ["/absolute/path/to/zerolabel-geo-mcp/server.py"]
    }
  }
}
```

윈도에서는 소스 방식일 때 `"command": "python"`에 역슬래시를 두 번씩
(`C:\\Users\\you\\zerolabel-geo-mcp\\server.py`), uvx 방식에서 클로드가 `uvx`를 찾지 못하면
전체 경로(보통 `%USERPROFILE%\.local\bin\uvx.exe`)를 적습니다. 설정 파일은 윈도
`%APPDATA%\Claude\claude_desktop_config.json`, 맥
`~/Library/Application Support/Claude/claude_desktop_config.json`입니다. 클로드를 완전히 껐다
켜면 망치 아이콘 아래에 도구가 나타납니다.

### 클로드 코드

```bash
claude mcp add zerolabel-geo -- uvx zerolabel-geo-mcp
claude mcp list
```

`pip install` 뒤에는 `claude mcp add zerolabel-geo -- zerolabel-geo-mcp`, 소스 체크아웃에서는
`claude mcp add zerolabel-geo -- python3 /absolute/path/to/zerolabel-geo-mcp/server.py`를 씁니다.
`claude mcp list`에 `zerolabel-geo`가 연결된 것으로 보이면 된 것입니다.

### 커서

`~/.cursor/mcp.json`(또는 프로젝트의 `.cursor/mcp.json`)에 위와 같은 `mcpServers` 블록을
넣습니다 — `uvx`와 `["zerolabel-geo-mcp"]`, pip 실행 명령, 소스 경로 중 하나입니다.
윈드서프·클라인·Zed·Continue·VS Code MCP 확장도 같은 stdio 명령을 씁니다.

### 주소(URL)로 붙는 클라이언트

설치본에서도 소스에서도 똑같이 됩니다.

```bash
zerolabel-geo-mcp --http --port 8765        # pip 설치본, 또는: uvx zerolabel-geo-mcp --http --port 8765
python3 server.py --http --port 8765        # 소스 체크아웃
curl -s localhost:8765/health
```

프로세스를 띄울 수 없는 클라이언트를 위한 JSON 응답 HTTP 전송입니다. 챗GPT 커넥터는 **공개
HTTPS 주소**가 필요하고, 그건 터널이나 호스팅 비용이 듭니다. 이 프로젝트는 그 부분을 무료라고
말하지 않습니다. 위의 로컬 클라이언트는 stdio로 0원에 붙습니다.

---

## 테스트

```bash
zerolabel-geo-mcp --check                  # 설치본: 도구 3개 + 프로토콜, 네트워크 없음
python3 -m unittest discover -s tests -v   # 단위 테스트 98개, 네트워크 없음(소스 체크아웃)
python3 smoke_test.py                      # 실제 stdio JSON-RPC로 도구 3개 호출
python3 smoke_test.py --live               # 실제 사이트 1곳 스캔까지
python3 -m pip install mcp && python3 -m unittest tests.test_official_sdk -v
```

CI는 우분투(Python 3.10·3.12)·맥·윈도(3.12)에서 단위 테스트와 stdio 스모크 테스트를 돌립니다.
코드는 3.9와도 호환되지만, 3.9를 제공하는 CI 러너 이미지가 없어 검증 범위에서 빠졌습니다.

## 개인정보와 안전

- **텔레메트리·키·계정 없음.** 프로세스 밖에 아무것도 쓰지 않습니다.
- 진단은 **내가 준 공개 주소 하나**와 같은 호스트의 `/robots.txt`, `/llms.txt`만 읽습니다
  (2MB 상한, 8초 제한).
- 사설·루프백·링크로컬 주소는 기본으로 거부합니다(`allow_private: true`는 사내망용).
- 출력은 텍스트뿐입니다. 파일을 쓰지 않고, 저장소를 건드리지 않고, 메시지를 보내지 않습니다.

## 한계 (그대로 적습니다)

- 실시간 스캔은 **한 페이지**만 읽습니다. `/faq`에 있는 FAQ는 그 주소를 주지 않으면 찾지 못합니다.
- 리뷰·지도 핀·등록정보 일치·메뉴 글자는 플랫폼 API 없이 확인할 수 없어, 사람이 답해야 합니다.
- llms.txt는 표준이 아니라 제안된 관행입니다. 올린다고 모든 AI가 읽지 않습니다.
- 점수는 **재료의 준비도**이며 순위·유입·매출이 아닙니다.
- 블라인드 키트는 키트일 뿐 판정이 아닙니다. 심사는 심사 모델이 하고, 답변에 참여한 모델을
  심사에 쓰면 자기 답을 높게 줍니다.

## 함께 쓰는 자료

- 브라우저에서 바로 쓰는 무료 **GEO 점수 진단기** — [한국어](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/) · [English](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/en/)
- 무료 **10항목 AI 검색 점검표** — [njoy1erun.systeme.io/ai-search-check](https://njoy1erun.systeme.io/ai-search-check)
- **소상공인 AI 검색 실전 키트(50항목 전체판)** — 수리 카드, 자동 채점 엑셀, 프롬프트 30개:
  [한국어판 ₩19,000](https://bacoibooks.gumroad.com/l/geo-audit-kit-kr) ·
  [English $14](https://bacoibooks.gumroad.com/l/local-geo-audit-kit)

MCP 서버만으로도 충분히 쓸 수 있습니다. 키트는 전체 점검표가 필요한 분을 위한 것입니다.

## 라이선스

MIT — [LICENSE](LICENSE) 참고. 만든 곳 [BACOI](https://github.com/BACOI-Server).
