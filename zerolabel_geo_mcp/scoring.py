"""Scoring, live site scanning and report rendering for geo_audit_score."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

from . import catalog

MAX_BYTES = 2_000_000
DEFAULT_TIMEOUT = 8.0


# ---------------------------------------------------------------------------
# check normalisation and scoring
# ---------------------------------------------------------------------------
_TRUE = {"yes", "y", "true", "1", "done", "have", "has", "ok", "o", "예", "네", "있음"}
_PARTIAL = {"partial", "partly", "part", "half", "some", "sometimes", "50", "일부", "부분"}
_FALSE = {"no", "n", "false", "0", "none", "missing", "absent", "없음", "아니오", "미보유"}


def normalise_state(value) -> str:
    """Map the many ways a caller may express a check to yes/partial/no/unknown."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return "unknown"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value >= 1:
            return "yes"
        if value > 0:
            return "partial"
        return "no"
    text = str(value).strip().lower()
    if text in _TRUE:
        return "yes"
    if text in _PARTIAL:
        return "partial"
    if text in _FALSE:
        return "no"
    return "unknown"


def normalise_checks(checks) -> dict:
    """Return {item_id: state} for all 10 items, defaulting to unknown."""
    out = {item["id"]: "unknown" for item in catalog.ITEMS}
    if not isinstance(checks, dict):
        return out
    for key, value in checks.items():
        item_id = str(key).strip().lower().replace("-", "_").replace(" ", "_")
        if item_id in out:
            out[item_id] = normalise_state(value)
    return out


def score(checks, top_n: int = 3) -> dict:
    """Score a normalised check map.

    Items answered "unknown" are left out of the denominator, so the percentage
    is what is *confirmed*, and ``coverage`` says how much of the 100 points was
    actually answered. When all 10 are answered the score equals the web tool.
    """
    rows = []
    earned = 0.0
    possible = 0
    for item in catalog.ITEMS:
        state = checks.get(item["id"], "unknown")
        credit = catalog.STATE_CREDIT.get(state, 0.0)
        points = item["weight"] * credit
        if state != "unknown":
            possible += item["weight"]
            earned += points
        rows.append({
            "id": item["id"],
            "weight": item["weight"],
            "state": state,
            "points": points,
            "lost": item["weight"] - points if state != "unknown" else item["weight"],
        })
    pct = int(round(earned * 100.0 / possible)) if possible else 0
    # Weakest first: what is still on the table weighs most. Failed checks and
    # unanswered checks are kept apart so an unknown item is never reported as broken.
    failed = [row for row in rows if row["state"] in ("no", "partial")]
    failed.sort(key=lambda r: (-r["lost"], -r["weight"]))
    unverified = [row for row in rows if row["state"] == "unknown"]
    unverified.sort(key=lambda r: -r["weight"])
    return {
        "score": pct,
        "points": earned,
        "possible": possible,
        "coverage": possible,
        "band": catalog.band(pct),
        "rows": rows,
        "weak": failed[:top_n],
        "unverified": unverified,
        "provisional": possible < 70,
        "answered": sum(1 for r in rows if r["state"] != "unknown"),
        "count": sum(1 for r in rows if r["state"] == "yes"),
        "total": len(rows),
    }


# ---------------------------------------------------------------------------
# live scan (no API key, no cost)
# ---------------------------------------------------------------------------
def _host_is_private(host: str):
    """True for private/loopback targets, False for public, None when it does not resolve."""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return None
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr.split("%")[0])
        except ValueError:
            continue
        if (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
            return True
    return False


def fetch_text(url: str, timeout: float = DEFAULT_TIMEOUT, allow_private: bool = False,
               max_bytes: int = MAX_BYTES) -> dict:
    """Fetch a public URL with a size cap. Never raises."""
    result = {"ok": False, "status": None, "url": url, "final_url": None,
              "text": "", "error": None, "content_type": None}
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError as exc:
        result["error"] = "invalid url: %s" % exc
        return result
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        result["error"] = "only http/https urls are supported"
        return result
    if not allow_private:
        verdict = _host_is_private(parsed.hostname)
        if verdict is None:
            result["error"] = "refused: host does not resolve (DNS lookup failed)"
            return result
        if verdict:
            result["error"] = "refused: url resolves to a private or loopback address"
            return result
    request = urllib.request.Request(url, headers={
        "User-Agent": catalog.USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
        "Accept-Language": "en,ko;q=0.8",
    })
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(max_bytes + 1)
            result["status"] = getattr(response, "status", None) or response.getcode()
            result["final_url"] = response.geturl()
            result["content_type"] = response.headers.get("Content-Type")
            if len(raw) > max_bytes:
                raw = raw[:max_bytes]
                result["truncated"] = True
            charset = None
            if result["content_type"] and "charset=" in result["content_type"].lower():
                charset = result["content_type"].lower().split("charset=")[-1].split(";")[0].strip()
            result["text"] = raw.decode(charset or "utf-8", errors="replace")
            result["ok"] = 200 <= (result["status"] or 0) < 300
    except urllib.error.HTTPError as exc:
        result["status"] = exc.code
        result["final_url"] = exc.geturl()
        result["error"] = "HTTP %s" % exc.code
    except urllib.error.URLError as exc:
        result["error"] = "network error: %s" % (exc.reason,)
    except (socket.timeout, TimeoutError):
        result["error"] = "timed out after %ss" % timeout
    except Exception as exc:  # pragma: no cover - defensive
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
    return result


def _walk_types(node, found: set) -> None:
    if isinstance(node, dict):
        value = node.get("@type")
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, list):
            for entry in value:
                if isinstance(entry, str):
                    found.add(entry)
        for value in node.values():
            _walk_types(value, found)
    elif isinstance(node, list):
        for entry in node:
            _walk_types(entry, found)


def detect_structured(html: str):
    """Return (state, types) from Schema.org JSON-LD blocks."""
    blocks = re.findall(
        r'<script[^>]+type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html or "", flags=re.S | re.I)
    types = set()
    parsed = 0
    for block in blocks:
        text = block.strip()
        if not text:
            continue
        try:
            data = json.loads(text)
        except ValueError:
            continue
        parsed += 1
        _walk_types(data, types)
    business = {t for t in types if t in _BUSINESS_TYPES}
    if business:
        return "yes", sorted(types)
    if parsed:
        return "partial", sorted(types)
    return "no", sorted(types)


_BUSINESS_TYPES = {
    "LocalBusiness", "Restaurant", "CafeOrCoffeeShop", "Bakery", "BarOrPub",
    "LodgingBusiness", "Hotel", "BedAndBreakfast", "BeautySalon", "HairSalon",
    "NailSalon", "DaySpa", "MedicalClinic", "Dentist", "Physician",
    "Store", "GroceryStore", "ClothingStore", "ProfessionalService",
    "LegalService", "AccountingService", "RealEstateAgent", "HomeAndConstructionBusiness",
    "AutoRepair", "TravelAgency", "HealthAndBeautyBusiness", "SportsActivityLocation",
    "EntertainmentBusiness", "EducationalOrganization", "ChildCare", "VeterinaryCare",
}


def detect_faq(html: str, jsonld_types) -> (str, str):
    """Return (state, signal) for written-out FAQ content."""
    if "FAQPage" in (jsonld_types or []):
        return "yes", "FAQPage structured data found"
    text = html or ""
    details = len(re.findall(r"<details[\s>]", text, flags=re.I))
    if details >= 3:
        return "partial", "%d <details> blocks found" % details
    questions = 0
    for match in re.finditer(r"<(h2|h3|h4|summary)[^>]*>(.*?)</\1>", text, flags=re.S | re.I):
        inner = re.sub(r"<[^>]+>", "", match.group(2))
        if "?" in inner or "？" in inner:
            questions += 1
    if questions >= 3:
        return "partial", "%d question-style headings found" % questions
    if re.search(r"\b(faq|f\.a\.q)\b|자주\s*묻는", text, flags=re.I):
        return "partial", "an FAQ section is mentioned but not marked up"
    return "no", "no FAQ text or FAQPage data found"


def parse_robots(text: str) -> dict:
    """Return {bot: 'blocked'|'allowed'|'absent'} for the AI crawlers we track."""
    groups = []
    current = {"agents": [], "rules": []}
    for raw in (text or "").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, _, value = line.partition(":")
        field = field.strip().lower()
        value = value.strip()
        if field == "user-agent":
            if current["rules"] and current["agents"]:
                groups.append(current)
                current = {"agents": [], "rules": []}
            current["agents"].append(value.lower())
        elif field in ("allow", "disallow") and current["agents"]:
            current["rules"].append((field, value))
    if current["agents"]:
        groups.append(current)

    result = {bot: "absent" for bot in catalog.AI_CRAWLERS}
    for group in groups:
        for agent in group["agents"]:
            targets = []
            if agent == "*":
                targets = [b for b in catalog.AI_CRAWLERS if result[b] == "absent"]
            else:
                for bot in catalog.AI_CRAWLERS:
                    if agent == bot.lower():
                        targets.append(bot)
            for bot in targets:
                verdict = "allowed"
                for field, value in group["rules"]:
                    if field == "disallow" and value in ("/", "/*"):
                        verdict = "blocked"
                    elif field == "allow" and value in ("/", "/*"):
                        verdict = "allowed"
                result[bot] = verdict
    return result


def scan_site(website: str, timeout: float = DEFAULT_TIMEOUT,
              allow_private: bool = False) -> dict:
    """Look at a live site for the signals that can be checked without an API."""
    base = website.strip()
    if not base:
        return {"checked": False, "reason": "no website given"}
    if not re.match(r"^https?://", base, flags=re.I):
        base = "https://" + base
    parts = urllib.parse.urlsplit(base)
    root = "%s://%s%s" % (parts.scheme, parts.netloc, "" if parts.path in ("", "/") else "")
    home = fetch_text(base, timeout=timeout, allow_private=allow_private)
    scan = {"checked": True, "url": base, "final_url": home.get("final_url"),
            "status": home.get("status"), "error": home.get("error"), "notes": []}
    if not home.get("ok"):
        scan["notes"].append(
            "The site could not be read (%s). Items that need the live page stay unanswered."
            % (home.get("error") or "unknown error"))
        scan["reachable"] = False
        return scan
    scan["reachable"] = True
    html = home.get("text", "")
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.S | re.I)
    scan["title"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title_match.group(1))).strip() \
        if title_match else ""

    structured_state, types = detect_structured(html)
    faq_state, faq_signal = detect_faq(html, types)
    scan["structured"] = {"state": structured_state, "types": types}

    robots = fetch_text(root + "/robots.txt", timeout=timeout, allow_private=allow_private)
    if robots.get("ok") and robots.get("text", "").strip():
        verdicts = parse_robots(robots["text"])
        blocked = [bot for bot, verdict in verdicts.items() if verdict == "blocked"]
        scan["robots_found"] = True
        scan["blocked_bots"] = blocked
        if not blocked:
            crawl_state = "yes"
        elif len(blocked) >= 3:
            crawl_state = "no"
        else:
            crawl_state = "partial"
    else:
        scan["robots_found"] = False
        scan["blocked_bots"] = []
        crawl_state = "yes"  # no robots.txt means every crawler is allowed
        if robots.get("status") not in (404, None) and not robots.get("ok"):
            scan["notes"].append("robots.txt could not be read (%s)." % robots.get("error"))
    scan["crawl"] = {"state": crawl_state}

    llms = fetch_text(root + "/llms.txt", timeout=timeout, allow_private=allow_private)
    scan["llms_txt"] = {
        "present": bool(llms.get("ok") and llms.get("text", "").strip()),
        "status": llms.get("status"),
        "bytes": len(llms.get("text", "")) if llms.get("ok") else 0,
    }
    scan["faq"] = {"state": faq_state, "signal": faq_signal}
    if faq_state == "no":
        scan["notes"].append(
            "No FAQ text was found on the home page; the check only reads the page at "
            "the given URL, so an FAQ on another path is not seen.")
    return scan


def apply_scan(checks: dict, scan: dict) -> dict:
    """Fill checks that are still unknown from the live scan. Caller decisions win."""
    updated = dict(checks)
    if not scan or not scan.get("checked") or not scan.get("reachable"):
        return updated
    mapping = {
        "page": "yes",
        "structured": scan["structured"]["state"],
        "crawl": scan["crawl"]["state"],
        "faq": scan["faq"]["state"],
    }
    for item_id, state in mapping.items():
        if updated.get(item_id, "unknown") == "unknown":
            updated[item_id] = state
    return updated


# ---------------------------------------------------------------------------
# report rendering
# ---------------------------------------------------------------------------
_STATE_LABEL = {
    "en": {"yes": "yes", "partial": "partial", "no": "no", "unknown": "not checked"},
    "ko": {"yes": "충족", "partial": "일부", "no": "미충족", "unknown": "미확인"},
}


def render_audit(business_name: str, industry: str, website: str, result: dict,
                 checks: dict, scan: dict, language: str = "en", assets: dict = None) -> str:
    lang = "ko" if language == "ko" else "en"
    en = lang == "en"
    t = catalog.type_info(industry)
    band = result["band"]
    out = []

    if en:
        out.append("# GEO audit — %s (%s)" % (business_name, t["en"]))
        if website:
            read = scan.get("reachable")
            label = ("Site read" if read else "Site (could not be read)") if en else \
                    ("읽은 주소" if read else "주소(읽지 못함)")
            out.append("%s: %s" % (label, scan.get("final_url") or website))
        out.append("")
        if result["possible"] == 0:
            out.append("**No score yet** — none of the 10 checks was answered or detected.")
        elif result["provisional"]:
            out.append("**Score: %d / 100 over the %d points answered** — provisional, not a verdict yet"
                       % (result["score"], result["coverage"]))
            out.append("")
            out.append("%d of %d checks answered, so this percentage says how the answered "
                       "checks stand, not how the business ranks. Answer the rest for a real band."
                       % (result["answered"], result["total"]))
        else:
            out.append("**Score: %d / 100** — %s" % (result["score"], band["en"]))
            out.append("")
            out.append(band["en_note"])
            if result["coverage"] < 100:
                out.append("")
                out.append("_Over the %d of 100 points answered; unanswered checks are left out, "
                           "not scored as zero._" % result["coverage"])
    else:
        out.append("# GEO 진단 — %s (%s)" % (business_name, t["ko"]))
        if website:
            read = scan.get("reachable")
            label = ("Site read" if read else "Site (could not be read)") if en else \
                    ("읽은 주소" if read else "주소(읽지 못함)")
            out.append("%s: %s" % (label, scan.get("final_url") or website))
        out.append("")
        if result["possible"] == 0:
            out.append("**아직 점수 없음** — 10개 항목 중 응답되거나 확인된 항목이 없습니다.")
        elif result["provisional"]:
            out.append("**점수: %d / 100 (확인된 %d점 범위)** — 잠정치이며 아직 판정이 아닙니다"
                       % (result["score"], result["coverage"]))
            out.append("")
            out.append("10개 중 %d개만 응답해, 이 백분율은 응답한 항목의 상태일 뿐 사업장의 순위가 아닙니다. "
                       "나머지를 답하면 실제 구간이 나옵니다." % result["answered"])
        else:
            out.append("**점수: %d / 100** — %s" % (result["score"], band["ko"]))
            out.append("")
            out.append(band["ko_note"])
            if result["coverage"] < 100:
                out.append("")
                out.append("_100점 중 %d점 범위만 확인했습니다. 미확인 항목은 0점으로 깎지 않고 제외합니다._"
                           % result["coverage"])
    out.append("")

    header = "| check | weight | state | points |" if en else "| 항목 | 배점 | 상태 | 획득 |"
    divider = "|---|---|---|---|"
    labels = _STATE_LABEL[lang]
    out.append("## " + ("All 10 checks" if en else "10개 항목 전체"))
    out.append("")
    out.append(header)
    out.append(divider)
    for row in result["rows"]:
        item = catalog.ITEM_BY_ID[row["id"]]
        title = item["en"] if en else item["ko"]
        points = ("%g" % row["points"]) if row["state"] != "unknown" else "-"
        out.append("| %s | %d | %s | %s |" % (title.replace("|", "/"), row["weight"],
                                              labels[row["state"]], points))
    out.append("")

    if result["weak"]:
        out.append("## " + ("Weakest %d of the checks answered" % len(result["weak"]) if en
                           else "응답한 항목 중 취약 %d개" % len(result["weak"])))
        out.append("")
        for index, row in enumerate(result["weak"], 1):
            item = catalog.ITEM_BY_ID[row["id"]]
            title = item["en"] if en else item["ko"]
            tip = item["en_tip"] if en else item["ko_tip"]
            state = labels[row["state"]]
            out.append("%d. **%s** (%d pts, %s) — %s" % (index, title, row["weight"], state, tip))
        out.append("")

        out.append("## " + ("Fix in this order" if en else "이 순서로 고치세요"))
        out.append("")
        for index, row in enumerate(result["weak"], 1):
            action = _ACTION.get(row["id"], {}).get(lang, "")
            out.append("%d. %s" % (index, action))
        out.append("")
    elif result["answered"]:
        out.append("## " + ("Weakest checks" if en else "취약 항목"))
        out.append("")
        out.append("- " + ("Every answered check is already met." if en
                          else "응답한 항목은 모두 충족입니다."))
        out.append("")

    if scan.get("checked"):
        out.append("## " + ("What the live scan saw" if en else "실제 사이트에서 확인한 것"))
        out.append("")
        if not scan.get("reachable"):
            out.append("- " + ("Site unreachable: %s" % (scan.get("error") or "?")))
        else:
            types = scan["structured"]["types"]
            out.append("- " + ("JSON-LD: %s%s" % (
                scan["structured"]["state"],
                (" (" + ", ".join(types[:6]) + ")") if types else "")))
            out.append("- " + ("AI crawlers: %s%s" % (
                scan["crawl"]["state"],
                (" — blocked: " + ", ".join(scan["blocked_bots"])) if scan["blocked_bots"] else "")))
            out.append("- " + ("FAQ: %s (%s)" % (scan["faq"]["state"], scan["faq"]["signal"])))
            out.append("- " + ("llms.txt: %s" % ("published" if scan["llms_txt"]["present"]
                                                 else "not found at /llms.txt")))
        for note in scan.get("notes", []):
            out.append("- " + note)
        out.append("")

    reported = {key: value for key, value in (assets or {}).items() if value is not None}
    if reported:
        out.append("## " + ("Assets as reported" if en else "입력받은 보유 정보"))
        out.append("")
        for key, value in reported.items():
            label = (ASSET_LABELS[key][lang] if key in ASSET_LABELS else key)
            mark = ("yes" if value else "no") if en else ("있음" if value else "없음")
            out.append("- %s: %s" % (label, mark))
        out.append("")
        out.append("_" + ("Reported by the caller, not verified." if en
                          else "호출한 쪽이 알려 준 값이며, 서버가 직접 확인한 것은 아닙니다.") + "_")
        out.append("")

    if result["unverified"]:
        out.append("## " + ("Not checked (%d points)" % sum(r["weight"] for r in result["unverified"])
                           if en else "미확인 (%d점)" % sum(r["weight"] for r in result["unverified"])))
        out.append("")
        for row in result["unverified"]:
            item = catalog.ITEM_BY_ID[row["id"]]
            out.append("- %s — %d pts" % (item["en"] if en else item["ko"], row["weight"]))
        out.append("")
        out.append("_" + ("Answer these checks too, then run the audit again for a full score."
                          if en else "이 항목까지 답하고 다시 진단하면 전체 점수가 나옵니다.") + "_")
        out.append("")

    if result["score"] < 100 and (scan.get("structured", {}).get("state") != "yes"
                                  or not scan.get("llms_txt", {}).get("present")):
        out.append("## " + ("Next step" if en else "다음 단계"))
        out.append("")
        out.append("- " + ("Run `generate_geo_files` with the same details to get a ready "
                           "Schema.org JSON-LD block and an llms.txt draft." if en else
                           "같은 정보로 `generate_geo_files`를 실행하면 Schema.org JSON-LD와 "
                           "llms.txt 초안이 바로 나옵니다."))
        out.append("")

    out.append(footer(lang, include_kit=True))
    return "\n".join(out)


_ACTION = {
    "consistency": {
        "en": "Pick one canonical name/address/phone/hours string and replace it everywhere.",
        "ko": "상호·주소·전화·영업시간의 기준 문장을 하나 정해 모든 등록정보에 같은 값으로 넣으세요.",
    },
    "pin": {
        "en": "Fix the map pin to the entrance and use the full street address including floor.",
        "ko": "지도 핀을 출입구로 옮기고 도로명·번지·층까지 주소를 완성하세요.",
    },
    "page": {
        "en": "Publish one crawlable page with intro, menu, hours and directions as text.",
        "ko": "소개·메뉴·영업시간·오시는 길을 글로 담은 공개 페이지를 하나 만드세요.",
    },
    "specifics": {
        "en": "Rewrite the description with 5 numbers, distances, times or item names.",
        "ko": "소개문을 숫자·거리·시간·메뉴 이름 5개가 들어가게 다시 쓰세요.",
    },
    "menu": {
        "en": "Add a text table of signature items and prices next to the menu photo.",
        "ko": "메뉴 사진 옆에 대표 메뉴와 가격을 글자 표로 한 번 더 적으세요.",
    },
    "reviews": {
        "en": "Ask five recent customers for one specific sentence naming what they had.",
        "ko": "최근 손님 5명에게 무엇을 먹었는지 한 문장으로 남겨 달라고 부탁하세요.",
    },
    "replies": {
        "en": "Reply to the last ten reviews, one factual line each.",
        "ko": "최근 리뷰 10건에 사실 한 줄이 들어간 답글을 다세요.",
    },
    "faq": {
        "en": "Write 5 Q&As from real phone questions and mark them up as FAQPage.",
        "ko": "전화로 실제로 받는 질문 5개를 Q&A로 쓰고 FAQPage로 표시하세요.",
    },
    "crawl": {
        "en": "Remove AI crawler disallow rules for the search bots you want to be found by.",
        "ko": "노출되고 싶은 AI 검색 봇의 Disallow 규칙을 robots.txt에서 빼세요.",
    },
    "structured": {
        "en": "Paste the JSON-LD from generate_geo_files into <head> and validate it once.",
        "ko": "generate_geo_files가 만든 JSON-LD를 <head>에 넣고 한 번 검증하세요.",
    },
}


ASSET_LABELS = {
    "map_listing": {"en": "Map / place listing", "ko": "지도·플레이스 등록"},
    "opening_hours": {"en": "Opening hours published", "ko": "영업시간 공개"},
    "json_ld": {"en": "Schema.org JSON-LD", "ko": "Schema.org JSON-LD"},
    "faq": {"en": "Written FAQ", "ko": "서술형 FAQ"},
    "llms_txt": {"en": "llms.txt", "ko": "llms.txt"},
}


def footer(language: str = "en", include_kit: bool = True) -> str:
    if language == "ko":
        parts = ["— ZeroLabel GEO MCP v%s · %s" % (catalog.VERSION, catalog.REPO_URL)]
        parts.append("무료 웹 진단기: %s" % catalog.WEB_SCORER_URL)
        if include_kit:
            parts.append("50항목 전체 점검 키트: %s (%s)" % (catalog.KIT_KR_URL, catalog.KIT_KR_PRICE))
        return "\n".join(parts)
    parts = ["— ZeroLabel GEO MCP v%s · %s" % (catalog.VERSION, catalog.REPO_URL)]
    parts.append("Free web scorer: %s" % catalog.WEB_SCORER_EN_URL)
    if include_kit:
        parts.append("Full 50-item audit kit: %s (%s)" % (catalog.KIT_EN_URL, catalog.KIT_EN_PRICE))
    return "\n".join(parts)
