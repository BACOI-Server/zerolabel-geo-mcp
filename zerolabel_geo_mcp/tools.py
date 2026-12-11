"""MCP tool definitions and handlers."""

from __future__ import annotations

from . import blind, catalog, generators, scoring

_STATE = {"type": "string", "enum": ["yes", "partial", "no", "unknown"]}

_CHECKS_SCHEMA = {
    "type": "object",
    "description": (
        "What the business already has. Use one of yes / partial / no / unknown per key; "
        "leave a key out when you do not know and it will be reported as not checked. "
        "Items marked (auto) are also detected from the live website when live_check is on."
    ),
    "properties": {
        "consistency": dict(_STATE, description="(1) Same name, address, phone and hours on every listing."),
        "pin": dict(_STATE, description="(2) Street, number and floor in the address; map pin on the real entrance."),
        "page": dict(_STATE, description="(3) One public page readable without login. (auto)"),
        "specifics": dict(_STATE, description="(4) 5+ facts only this business can claim in its description."),
        "menu": dict(_STATE, description="(5) Items and prices written as text, not only a photo."),
        "reviews": dict(_STATE, description="(6) 5+ reviews in the last 3 months that name something."),
        "replies": dict(_STATE, description="(7) Owner replies to recent reviews."),
        "faq": dict(_STATE, description="(8) 5+ FAQs written out on the page. (auto)"),
        "crawl": dict(_STATE, description="(9) robots.txt does not block AI crawlers. (auto)"),
        "structured": dict(_STATE, description="(10) Schema.org JSON-LD for the business. (auto)"),
    },
    "additionalProperties": False,
}

_HOURS_SCHEMA = {
    "description": (
        "Opening hours. Either a string such as 'Mo-Su 11:00-21:00' (kept as text) or a list of "
        "objects: {\"day\": \"mon\", \"open\": \"11:00\", \"close\": \"21:00\"} and "
        "{\"day\": \"tue\", \"closed\": true}."
    ),
    "anyOf": [
        {"type": "string"},
        {"type": "array", "items": {"type": "object"}},
    ],
}

_MENU_SCHEMA = {
    "type": "array",
    "description": "Signature items with prices, written as text.",
    "items": {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "price": {"type": "string", "description": "Price as shown, e.g. '38,000 KRW' or '$14'."},
            "note": {"type": "string"},
        },
        "required": ["name"],
    },
}

_FAQ_SCHEMA = {
    "type": "array",
    "description": "Real questions customers ask, with the factual answer. 5 or more is the target.",
    "items": {
        "type": "object",
        "properties": {
            "question": {"type": "string"},
            "answer": {"type": "string", "description": "A fact, not a slogan."},
        },
        "required": ["question", "answer"],
    },
}

_BUSINESS_PROPERTIES = {
    "business_name": {"type": "string", "description": "The business name exactly as it appears on listings."},
    "industry": {"type": "string", "enum": [t["value"] for t in catalog.TYPES],
                  "description": "What kind of local business it is. Defaults to 'other'."},
    "website": {"type": "string", "description": "Public site URL, with or without https://."},
    "address_line": {"type": "string", "description": "Street address including number and floor."},
    "city": {"type": "string"},
    "region": {"type": "string", "description": "State / province / do."},
    "postal_code": {"type": "string"},
    "country": {"type": "string", "description": "Two-letter country code, e.g. KR, US, JP."},
    "phone": {"type": "string"},
    "opening_hours": _HOURS_SCHEMA,
    "menu": _MENU_SCHEMA,
    "faq": _FAQ_SCHEMA,
    "description": {"type": "string", "description": "One or two factual sentences. Generic slogans hurt the audit."},
    "price_range": {"type": "string", "description": "e.g. '$$', '30,000-80,000 KRW'."},
    "cuisine": {"type": "string", "description": "Restaurants and cafes only, e.g. 'Korean, Seafood'."},
    "image_url": {"type": "string"},
    "same_as": {"type": "array", "items": {"type": "string"},
                 "description": "Links proving the same entity: Google/Naver Place, Instagram, YouTube, Facebook."},
    "map_url": {"type": "string"},
    "reservation_url": {"type": "string"},
    "area_served": {"type": "string", "description": "Area customers come from, e.g. 'Yeongdeok, Pohang'."},
    "latitude": {"type": "string"},
    "longitude": {"type": "string"},
    "currency": {"type": "string", "description": "ISO code for prices, e.g. KRW, USD. Guessed from country when omitted."},
    "language": {"type": "string", "enum": ["en", "ko"], "description": "Output language. Defaults to en."},
}


def _text(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": False}


def _error(message: str) -> dict:
    return {"content": [{"type": "text", "text": message}], "isError": True}


def geo_audit_score(args: dict) -> dict:
    name = str(args.get("business_name") or "").strip()
    if not name:
        return _error("business_name is required. Pass the business name as it appears on its listings.")
    industry = str(args.get("industry") or "other")
    website = str(args.get("website") or "").strip()
    language = str(args.get("language") or "en")
    try:
        top_n = int(args.get("top_n") or 3)
    except (TypeError, ValueError):
        top_n = 3
    top_n = max(1, min(top_n, 10))
    live_check = args.get("live_check")
    live_check = True if live_check is None else bool(live_check)

    checks = scoring.normalise_checks(args.get("checks"))
    assets, checks = _apply_asset_flags(args, checks)

    scan = {"checked": False}
    if live_check and website:
        scan = scoring.scan_site(website, timeout=float(args.get("timeout") or scoring.DEFAULT_TIMEOUT),
                                 allow_private=bool(args.get("allow_private")))
        checks = scoring.apply_scan(checks, scan)
    result = scoring.score(checks, top_n=top_n)
    return _text(scoring.render_audit(name, industry, website, result, checks, scan,
                                      language, assets))


# Simple yes/no inputs from the brief become rubric states; an explicit `checks`
# value always wins, and a flag that contradicts what the live scan found is kept
# as the caller reported it and shown as such.
_ASSET_FLAGS = (("has_map_listing", "map_listing"),
                ("has_opening_hours", "opening_hours"),
                ("has_json_ld", "json_ld"),
                ("has_faq", "faq"),
                ("has_llms_txt", "llms_txt"))


def _apply_asset_flags(args: dict, checks: dict):
    assets = {}
    for flag, key in _ASSET_FLAGS:
        value = args.get(flag)
        if value is None:
            continue
        state = value if isinstance(value, str) else ("yes" if value else "no")
        state = scoring.normalise_state(state)
        if state == "unknown":
            continue
        assets[key] = state == "yes"
        if key == "json_ld" and checks.get("structured", "unknown") == "unknown":
            checks["structured"] = state
        elif key == "faq" and checks.get("faq", "unknown") == "unknown":
            checks["faq"] = state
        elif key == "map_listing" and state == "no":
            for item_id in ("consistency", "pin"):
                if checks.get(item_id, "unknown") == "unknown":
                    checks[item_id] = "no"
        elif key == "opening_hours" and state == "no":
            if checks.get("consistency", "unknown") == "unknown":
                checks["consistency"] = "no"
    return assets, checks


def generate_geo_files(args: dict) -> dict:
    name = str(args.get("business_name") or "").strip()
    if not name:
        return _error("business_name is required. Pass the business name as it appears on its listings.")
    return _text(generators.render_files(args))


def zerolabel_blind_rubric(args: dict) -> dict:
    question = str(args.get("question") or "").strip()
    if not question:
        return _error("question is required: the prompt that every model was given.")
    responses = args.get("responses")
    if not responses:
        return _error("responses is required: pass the answers as a list of objects "
                      "{\"author\": \"model name\", \"text\": \"answer\"} or a list of answer strings.")
    try:
        max_chars = int(args.get("max_chars_per_response") or 16000)
    except (TypeError, ValueError):
        max_chars = 16000
    try:
        text = blind.render_text(question, responses, criteria=args.get("criteria"),
                                 language=str(args.get("language") or "en"),
                                 seed=args.get("seed"), max_chars=max_chars)
    except ValueError as exc:
        return _error(str(exc))
    return _text(text)


TOOLS = [
    {
        "name": "geo_audit_score",
        "title": "GEO audit score for a local business",
        "description": (
            "Scores how ready a local business is to be quoted in AI answers (GEO / AI search "
            "visibility) out of 100, using the same 10-item rubric as BACOI's free web scorer. "
            "Returns the score, the weakest checks and a fix order. With a website it also reads "
            "the public page, /robots.txt and /llms.txt to detect JSON-LD, AI-crawler rules and "
            "written FAQ text. No API key, no account, no cost. "
            "Use when asked why ChatGPT/Perplexity/Gemini recommendations skip a shop, whether a "
            "site is ready for AI search, or to benchmark a business before promoting it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "business_name": _BUSINESS_PROPERTIES["business_name"],
                "industry": _BUSINESS_PROPERTIES["industry"],
                "website": _BUSINESS_PROPERTIES["website"],
                "city": _BUSINESS_PROPERTIES["city"],
                "checks": _CHECKS_SCHEMA,
                "has_map_listing": {"type": "boolean",
                                    "description": "Does the business have a map / place listing (Google Business Profile, Naver Place)? No answers checks 1-2 as failed."},
                "has_opening_hours": {"type": "boolean",
                                      "description": "Are opening hours published anywhere? No answers check 1 as failed."},
                "has_json_ld": {"type": "boolean",
                                "description": "Does the site already carry Schema.org JSON-LD? Same as checks.structured."},
                "has_faq": {"type": "boolean",
                            "description": "Is there a written FAQ on the site? Same as checks.faq."},
                "has_llms_txt": {"type": "boolean",
                                 "description": "Is an llms.txt published? Reported as an asset; it is not one of the 10 scored checks."},
                "top_n": {"type": "integer", "minimum": 1, "maximum": 10,
                          "description": "How many weak checks to expand. Default 3."},
                "live_check": {"type": "boolean",
                               "description": "Read the public website for the auto items. Default true."},
                "timeout": {"type": "number", "description": "Per-request timeout in seconds. Default 8."},
                "allow_private": {"type": "boolean",
                                  "description": "Allow localhost/private addresses. Only for intranet sites. Default false."},
                "language": _BUSINESS_PROPERTIES["language"],
            },
            "required": ["business_name"],
            "additionalProperties": False,
        },
        "annotations": {"title": "GEO audit score", "readOnlyHint": True,
                         "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
        "handler": geo_audit_score,
    },
    {
        "name": "generate_geo_files",
        "title": "Generate JSON-LD and llms.txt",
        "description": (
            "Builds a ready-to-paste Schema.org JSON-LD block (LocalBusiness / Restaurant / Store "
            "and the other common local types) plus an llms.txt draft from the details you give it. "
            "Includes FAQPage JSON-LD when FAQs are supplied, opening hours as "
            "openingHoursSpecification when they are passed as a day list, and a menu with prices. "
            "Empty fields are omitted so the markup stays valid; anything unknown stays as "
            "{{braces}} instead of being invented. No key, no cost. "
            "Use after geo_audit_score, or when someone needs the actual markup to publish."
        ),
        "inputSchema": {
            "type": "object",
            "properties": dict(_BUSINESS_PROPERTIES),
            "required": ["business_name"],
            "additionalProperties": False,
        },
        "annotations": {"title": "Generate GEO files", "readOnlyHint": True,
                         "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "handler": generate_geo_files,
    },
    {
        "name": "zerolabel_blind_rubric",
        "title": "Blind multi-model evaluation kit",
        "description": (
            "Relabels and shuffles 2-8 AI answers so a judge scores them without knowing which "
            "model wrote which (ZeroLabel method), then returns: a paste-ready blind prompt, a "
            "weighted rubric (accuracy, completeness, specificity, structure, honesty, reasoning), "
            "a score sheet, bias rules, and an answer key to open only after scoring. "
            "Strips nothing from the answers, so it also warns when an author name survives inside "
            "the text. No API key: you paste the prompt into whichever judge you use. "
            "Use when several models answered the same question and someone needs a defensible "
            "ranking, a second opinion, or to check whether their favourite answer actually wins."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "The exact prompt every model received."},
                "responses": {
                    "type": "array",
                    "description": "The answers. Objects with author and text, or plain strings.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "author": {"type": "string", "description": "Who wrote it. Hidden from the judge."},
                            "text": {"type": "string"},
                        },
                        "required": ["text"],
                    },
                },
                "criteria": {
                    "type": "array",
                    "description": "Optional custom rubric. Weights are rescaled to 100.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "weight": {"type": "number"},
                            "description": {"type": "string"},
                        },
                        "required": ["name"],
                    },
                },
                "language": {"type": "string", "enum": ["en", "ko"], "description": "Default en."},
                "seed": {"type": "integer", "description": "Fix the shuffle to reproduce a run."},
                "max_chars_per_response": {"type": "integer",
                                            "description": "Trim each answer above this length. Default 16000."},
            },
            "required": ["question", "responses"],
            "additionalProperties": False,
        },
        "annotations": {"title": "Blind rubric", "readOnlyHint": True,
                         "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
        "handler": zerolabel_blind_rubric,
    },
]

TOOL_BY_NAME = {tool["name"]: tool for tool in TOOLS}


def public_tool(tool: dict) -> dict:
    """The fields a client should see (no handler)."""
    return {key: tool[key] for key in
            ("name", "title", "description", "inputSchema", "annotations") if key in tool}
