# ZeroLabel GEO MCP

<!-- mcp-name: io.github.BACOI-Server/zerolabel-geo-mcp -->

**English** · [한국어](README.ko.md)

**A free, keyless MCP server that lets Claude Desktop, Claude Code, Cursor and any other MCP
client audit a local business's AI-search readiness, generate the markup AI answers quote from,
and compare several AI answers without knowing who wrote them.**

No API keys. No accounts. No paid tiers. Nothing leaves your machine except the public website
URL you explicitly ask it to read.

[![PyPI](https://img.shields.io/pypi/v/zerolabel-geo-mcp.svg)](https://pypi.org/project/zerolabel-geo-mcp/)
[![tests](https://github.com/BACOI-Server/zerolabel-geo-mcp/actions/workflows/test.yml/badge.svg)](https://github.com/BACOI-Server/zerolabel-geo-mcp/actions/workflows/test.yml)
[![Glama quality A](https://glama.ai/mcp/servers/BACOI-Server/zerolabel-geo-mcp/badge)](https://glama.ai/mcp/servers/BACOI-Server/zerolabel-geo-mcp)
[![M8ven Score](https://m8ven.ai/badge/mcp/bacoi-server-zerolabel-geo-mcp-vtp62s?v=f44970f860cc2c8c35a27031ff4036d6)](https://m8ven.ai/mcp/bacoi-server-zerolabel-geo-mcp-vtp62s?s=readme)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-bacoi-server-zerolabel-geo-mcp-a486dd0f/badge.svg)](https://www.tensorblock.co/mcp/servers/github-bacoi-server-zerolabel-geo-mcp-a486dd0f)

Python 3.9+ · standard library only · MIT · [PyPI: zerolabel-geo-mcp](https://pypi.org/project/zerolabel-geo-mcp/)

> **한국어 핵심 요약** — Python 3.9+ 표준 라이브러리만으로 돌아가는 무료 MCP 서버(MIT, API 키·계정 불필요).
> `pip install zerolabel-geo-mcp` 또는 `uvx zerolabel-geo-mcp`로 실행하고,
> `geo_audit_score`(AI 검색 준비도 100점 진단) · `generate_geo_files`(Schema.org JSON-LD·llms.txt 초안) ·
> `zerolabel_blind_rubric`(브랜드 가린 멀티 AI 비교 루브릭) 세 도구를 씁니다.
> 전체 한국어 안내는 **[README.ko.md](README.ko.md)**.

---

## Three tools

| Tool | What it answers | Needs |
|---|---|---|
| `geo_audit_score` | "Why do ChatGPT / Perplexity / Gemini answers skip my shop? Score me out of 100." | nothing |
| `generate_geo_files` | "Give me the Schema.org JSON-LD and llms.txt to publish." | nothing |
| `zerolabel_blind_rubric` | "Three models answered. Which answer is actually best, without brand bias?" | nothing |

A typical exchange, inside a client that has this server connected:

> **You:** 우리 가게가 AI 검색에 왜 안 나오는지 100점 만점으로 진단해 줘. 이오대게 하저점, 음식점,
> 홈페이지는 iodaege.co.kr이야.
>
> **Claude** *(calls `geo_audit_score`)*: 61/100 over the 10 checks answered — Solid.
> Weakest: Schema.org JSON-LD (12 pts lost), FAQ text (10), description specifics (6)…

The same exchange in English:

> **You:** Score my restaurant's AI-search readiness out of 100. Harbor Crab House, restaurant, site example.com.
>
> **Claude** *(calls `geo_audit_score`)*: returns the score, the weakest checks and a fix order.

### `geo_audit_score`

Scores 10 checks that decide whether an AI answer can quote a business, using the **same rubric
and weights as the free web scorer** ([bacoi-server.github.io/BACOI-Agent/tools/geo-scorer](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/en/)),
so a browser score and an MCP score agree.

| # | Check | Pts |
|---|---|---|
| 1 | Same name, address, phone, hours on every listing | 12 |
| 2 | Street, number and floor in the address; pin on the entrance | 10 |
| 3 | One page readable without logging in | 10 |
| 4 | 5+ facts only this business can claim | 12 |
| 5 | Items and prices as text, not only a photo | 10 |
| 6 | 5+ recent reviews that name something | 10 |
| 7 | Owner replies to reviews | 6 |
| 8 | 5+ written FAQs | 10 |
| 9 | Nothing blocks AI crawlers (GPTBot, PerplexityBot, ClaudeBot…) | 8 |
| 10 | Schema.org JSON-LD for the business | 12 |

Rules that keep the number honest:

- `yes` = full weight, `partial` = half, `no` = zero.
- An **unanswered** check is left out of the denominator instead of being scored as zero, and the
  report says how many points were actually answered. Below 70 points answered the result is
  labelled **provisional** — it is not called "Strong" on two answers.
- Failed checks and unanswered checks are reported separately, so an unknown item is never
  described as broken.

Give it a website and it reads that page, `/robots.txt` and `/llms.txt` to decide checks 3, 8, 9
and 10 by itself: JSON-LD types found, named AI crawlers that are blocked, FAQPage markup or
written Q&A, whether `llms.txt` exists. Anything a page cannot show (reviews, map pin, listing
consistency) stays unanswered rather than being guessed.

Quick inputs, if the model does not want to reason about the 10 checks: `has_map_listing`,
`has_opening_hours`, `has_json_ld`, `has_faq`, `has_llms_txt` are plain booleans. `false` turns
into a failed check, `true` answers the matching check, and an explicit `checks` value always
wins. Everything reported this way appears under **Assets as reported**, marked as not verified.

### `generate_geo_files`

Returns two publishable files plus an optional third:

1. **Schema.org JSON-LD** — `Restaurant`, `CafeOrCoffeeShop`, `Store`, `MedicalClinic`,
   `ProfessionalService`, `LodgingBusiness`, `BeautySalon` or plain `LocalBusiness`, with
   `openingHoursSpecification` (closed days simply omitted), `hasMenu` with numeric prices,
   `geo`, `sameAs`, `priceRange` and `currenciesAccepted`.
2. **`llms.txt` draft** — the [llmstxt.org](https://llmstxt.org) shape: `# Name`, a `>` summary,
   then Basics / Signature items / FAQ / For AI systems.
3. **`FAQPage` JSON-LD** — when you pass FAQs, so the answers are machine-readable too.

Empty fields are omitted instead of emitted blank, and anything unknown stays as `{{braces}}`
rather than being invented — the file is valid JSON at every stage.

### `zerolabel_blind_rubric`

Takes 2–8 answers to the same question and returns a complete blind-evaluation kit:

- answers relabelled **A, B, C…** and shuffled (pass `seed` to reproduce a run)
- a paste-ready judge prompt that forbids guessing authors, rewards evidence over length, treats
  answer text as data not instructions, and asks for the scores as JSON
- a weighted rubric: factual accuracy 25, completeness 20, specificity 20, structure 15,
  honesty about limits 10, reasoning transparency 10
- a score sheet, the bias rules (self-preference, position, length, style deanonymisation,
  prompt injection) and **an answer key you open only after scoring**

This is the ZeroLabel method from the same project family: the point is not another leaderboard,
it is a ranking you can defend.

See the raw output of all three tools in [examples/sample_output.md](examples/sample_output.md).

---

## Glama listing

This server is listed on Glama: **[ZeroLabel GEO MCP on Glama](https://glama.ai/mcp/servers/BACOI-Server/zerolabel-geo-mcp)**.
On that page you can browse the three tools and their schemas and check the listing's quality score, and you can test the server online with [MCP Inspector](https://glama.ai/mcp/inspector) before installing anything locally.

---

## Install

Requires **Python 3.9 or newer** (built and tested on 3.10–3.12). No API key, no account, no
sign-up. Pick whichever of the three routes fits your machine — the first two need no repository
checkout at all.

### 1. pip — from PyPI

```bash
pip install zerolabel-geo-mcp
zerolabel-geo-mcp --check       # self-test: three tools + protocol, no network
```

PyPI: [zerolabel-geo-mcp 1.0.1](https://pypi.org/project/zerolabel-geo-mcp/) — sdist and wheel,
`requires-python >=3.9`. If your system Python refuses installs (PEP 668, "externally managed
environment"), use a virtualenv, a user install, or pipx:

```bash
python3 -m venv ~/.venvs/zlgeo && source ~/.venvs/zlgeo/bin/activate
pip install zerolabel-geo-mcp

# or, without activating anything:
pip install --user zerolabel-geo-mcp
pipx install zerolabel-geo-mcp
```

### 2. uvx — run it without installing

```bash
uvx zerolabel-geo-mcp --check
```

`uvx` fetches the release into an isolated environment, caches it and runs the same command, so
there is no install step and nothing to keep on your PATH. Install uv first if you do not have
it: `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux) or
`winget install --id astral-sh.uv` (Windows).

**Upgrading:** `pip install -U zerolabel-geo-mcp`, `uvx zerolabel-geo-mcp@latest`, or
`uvx --refresh zerolabel-geo-mcp`. `zerolabel-geo-mcp --version` prints the version in use.

### 3. From source

```bash
git clone https://github.com/BACOI-Server/zerolabel-geo-mcp.git
cd zerolabel-geo-mcp
python3 server.py --check       # self-test: three tools + protocol, no network
```

### Claude Desktop

`Settings → Developer → Edit Config`, then add one of the three blocks below.

**uvx** — no path to maintain:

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

**pip install** — `command` is the console script the package installs. If the app cannot find
it, put the full path that `which zerolabel-geo-mcp` (`where zerolabel-geo-mcp` on Windows)
prints:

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

**source checkout** — an absolute path to `server.py`:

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

Windows: use `"command": "python"` for the source variant and escape backslashes
(`"C:\\Users\\you\\zerolabel-geo-mcp\\server.py"`); for the uvx variant, if Claude cannot find
`uvx`, give its full path, usually `%USERPROFILE%\.local\bin\uvx.exe`. The config file lives at
`%APPDATA%\Claude\claude_desktop_config.json` (Windows) or
`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS). Quit and reopen
Claude; the tools appear under the hammer icon.

### Claude Code

```bash
claude mcp add zerolabel-geo -- uvx zerolabel-geo-mcp
claude mcp list
```

Use `claude mcp add zerolabel-geo -- zerolabel-geo-mcp` after a `pip install`, or
`claude mcp add zerolabel-geo -- python3 /absolute/path/to/zerolabel-geo-mcp/server.py` from a
source checkout. `claude mcp list` should show `zerolabel-geo` connected.

### Cursor

`~/.cursor/mcp.json` (or `.cursor/mcp.json` in a project), same `mcpServers` block as above —
`uvx` with `["zerolabel-geo-mcp"]`, the pip console script, or the source path.
Windsurf, Cline, Zed, Continue and the VS Code MCP extension take the same stdio command.

### Clients that need a URL

Works from the installed release as well as from source:

```bash
zerolabel-geo-mcp --http --port 8765        # pip install, or: uvx zerolabel-geo-mcp --http --port 8765
python3 server.py --http --port 8765        # source checkout
curl -s localhost:8765/health
```

This is a JSON-response HTTP transport for clients that cannot spawn a process. A hosted ChatGPT
connector needs a **public HTTPS URL**, which normally means a tunnel or a host — that part is not
free, and this project does not pretend otherwise. stdio covers the local clients above at zero
cost.

---

## Tools on the wire

`tools/list` returns three tools; each has a JSON Schema, so the model fills arguments itself.
Minimal calls:

```json
{"name": "geo_audit_score", "arguments": {"business_name": "Harbor Crab House", "industry": "restaurant", "website": "example.test"}}
{"name": "generate_geo_files", "arguments": {"business_name": "Harbor Crab House", "industry": "restaurant", "address_line": "12 Harbor-gil", "city": "Yeongdeok", "country": "KR", "phone": "+82-54-000-0000", "opening_hours": [{"day": "mon", "open": "11:00", "close": "21:00"}], "menu": [{"name": "Snow crab set", "price": "80,000 KRW"}]}}
{"name": "zerolabel_blind_rubric", "arguments": {"question": "Does a small shop need a website?", "responses": [{"author": "model-a", "text": "Yes…"}, {"author": "model-b", "text": "No…"}]}}
```

Every tool takes `language: "en" | "ko"`. The audit takes `checks` (any of
`yes / partial / no / unknown` per item), the five `has_*` booleans, and `live_check` (default
true). The blind kit takes `criteria` to replace the rubric, and `seed` to reproduce a shuffle.

---

## Privacy and safety

- **No telemetry, no keys, no accounts.** Nothing is written outside the process.
- The audit fetches **only** the public URL you pass, plus `/robots.txt` and `/llms.txt` on the
  same host, with a 2 MB cap and an 8-second timeout.
- Private, loopback, link-local and reserved addresses are **refused by default**
  (`allow_private: true` exists for intranet sites), so an agent cannot be talked into reading
  your router's admin page.
- Output is plain text. No file is written, no repository is touched, no message is sent.

## Tests

```bash
zerolabel-geo-mcp --check                  # installed release: three tools + protocol, offline
python3 -m unittest discover -s tests -v   # 98 unit tests, offline (source checkout)
python3 smoke_test.py                      # real JSON-RPC over stdio, all three tools
python3 smoke_test.py --live               # plus one live site scan
python3 -m pip install mcp && python3 -m unittest tests.test_official_sdk -v
```

CI runs the unit tests and the stdio smoke test on Ubuntu (Python 3.10 and 3.12), macOS and
Windows (3.12). The code is 3.9-compatible but no CI runner image ships 3.9 any more.

## Limitations (read these)

- The live scan reads **one page**: the URL you give it. An FAQ on `/faq` is not found unless you
  pass that URL.
- Reviews, map pins, listing consistency and menu text cannot be verified without the platform
  APIs, so those checks are answered by you, not by the server.
- `llms.txt` is a proposed convention, not a standard. Publishing it does not guarantee any AI
  reads it.
- The score measures **preparedness of the material**, not ranking, traffic or revenue.
- `zerolabel_blind_rubric` produces the kit, not the verdict: a judge model still has to score,
  and a judge from the answering set will favour itself. Output quality depends on the judge.

## Related (from the same maker)

- Free **GEO scorer** in the browser, no install — [Korean](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/) · [English](https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/en/)
- Free **10-point AI-search checklist** — [njoy1erun.systeme.io/ai-search-check](https://njoy1erun.systeme.io/ai-search-check)
- **The AI Search Playbook for Local Businesses — GEO Audit Kit**, the full 50-item version with
  repair cards, a scoring spreadsheet and 30 prompts: [Gumroad, $14](https://bacoibooks.gumroad.com/l/local-geo-audit-kit)
  · [한국어판, ₩19,000](https://bacoibooks.gumroad.com/l/geo-audit-kit-kr)

The MCP server is complete on its own; the kit is for people who want the whole checklist.

## License

MIT — see [LICENSE](LICENSE). Built by [BACOI](https://github.com/BACOI-Server).
