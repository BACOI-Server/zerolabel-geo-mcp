"""Static catalogue: the GEO rubric, business types, score bands and product links.

The 10 rubric items and their weights are identical to the free web scorer
(https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/) so a score from
this MCP server matches the one a user gets in the browser.
"""

from __future__ import annotations

REPO_OWNER = "BACOI-Server"
REPO_NAME = "zerolabel-geo-mcp"
REPO_URL = "https://github.com/%s/%s" % (REPO_OWNER, REPO_NAME)
VERSION = "1.0.0"
SERVER_NAME = "zerolabel-geo"

# --- product links -----------------------------------------------------------
# These are the only places this project points at paid or gated material.
KIT_EN_URL = "https://bacoibooks.gumroad.com/l/local-geo-audit-kit"
KIT_KR_URL = "https://bacoibooks.gumroad.com/l/geo-audit-kit-kr"
KIT_EN_PRICE = "$14"
KIT_KR_PRICE = "₩19,000"
WEB_SCORER_URL = "https://bacoi-server.github.io/BACOI-Agent/tools/geo-scorer/"
WEB_SCORER_EN_URL = WEB_SCORER_URL + "en/"
FREE_CHECKLIST_URL = "https://njoy1erun.systeme.io/ai-search-check"

# --- the 10 items ------------------------------------------------------------
# weight sums to 100. "detect" says whether a live site scan can decide the item.
ITEMS = [
    {
        "id": "consistency",
        "weight": 12,
        "en": "Name, address, phone and opening hours are identical on every listing (Google, Naver/Apple Maps, own site)",
        "ko": "상호·주소·전화·영업시간이 모든 등록정보에서 같다",
        "en_tip": "Open the listings side by side and match them word for word. One mismatch reads as “uncertain” and gets dropped from the answer.",
        "ko_tip": "세 곳을 나란히 열고 글자 하나까지 맞추세요. 한 곳이라도 다르면 AI는 그 항목을 “불확실”로 보고 답에서 빼냥니다.",
        "detect": False,
    },
    {
        "id": "pin",
        "weight": 10,
        "en": "The address has street, number and floor, and the map pin sits on the real entrance",
        "ko": "주소에 도로명·번지·층이 다 있고 지도 핀이 실제 출입구에 있다",
        "en_tip": "Move the pin to the door and paste the street address exactly. Side-street shops lose visitors here most often.",
        "ko_tip": "지도에서 핀을 출입구로 옮기고 도로명 주소를 그대로 붙이세요. 골목 안 가게일수록 손님이 헤매는 지점입니다.",
        "detect": False,
    },
    {
        "id": "page",
        "weight": 10,
        "en": "One representative page is readable without logging in (own site, store page or pinned post)",
        "ko": "로그인 없이 읽히는 대표 페이지가 하나 있다",
        "en_tip": "A social profile alone leaves AI nothing to read. Put the intro, menu, hours and directions as text on one page.",
        "ko_tip": "SNS 프로필만 있으면 AI가 읽을 본문이 없습니다. 한 페이지에 소개·메뉴·시간·오시는 길을 글로 두세요.",
        "detect": True,
    },
    {
        "id": "specifics",
        "weight": 12,
        "en": "The description carries 5+ facts only this business can claim (numbers, distances, times, dish names)",
        "ko": "소개문에 우리 가게만 쓸 수 있는 구체적 사실이 5개 이상 있다",
        "en_tip": "Replace “great food, warm service” with “5 minutes by car from the port, dog room on floor 1, snow-crab course at 11:00“. If it fits any shop, it is not information.",
        "ko_tip": "“정성 가득”을 “항구에서 차로 5분, 1층 반려견 룸, 대게찜 → 내장볶음밥 코스”처럼 바꾸세요. 다른 가게에 붙여도 말이 되면 AI에게는 정보가 아닙니다.",
        "detect": False,
    },
    {
        "id": "menu",
        "weight": 10,
        "en": "Signature items and prices are written as text (a table), not only inside an image",
        "ko": "대표 메뉴·서비스와 가격이 이미지가 아니라 글자(표)로 적혀 있다",
        "en_tip": "A photo of the menu hides the prices from AI. Write the same content once more as a table.",
        "ko_tip": "메뉴판 사진만 있으면 AI는 가격을 모릁니다. 같은 내용을 표로 한 번 더 적어 주세요.",
        "detect": False,
    },
    {
        "id": "reviews",
        "weight": 10,
        "en": "Five or more reviews in the last 3 months that name a dish, a service or an occasion",
        "ko": "최근 3개월 리뷰가 5건 이상이고 리뷰에 메뉴나 상황이 적혀 있다",
        "en_tip": "Ask recent happy customers for one specific sentence. A review has to name something to be worth quoting.",
        "ko_tip": "최근 고객에게 구체적인 한 문장을 부탁하세요. 메뉴 이름이 있어야 인용할 재료가 됩니다.",
        "detect": False,
    },
    {
        "id": "replies",
        "weight": 6,
        "en": "Recent reviews have owner replies that contain a fact",
        "ko": "최근 리뷰에 사장 답글이 달려 있다",
        "en_tip": "Add one factual line to each reply (menu, hours, parking). That line is what gets quoted.",
        "ko_tip": "답글에 메뉴·영업시간·주차 같은 사실을 한 줄 더 넣으세요. 그 한 줄이 인용됩니다.",
        "detect": False,
    },
    {
        "id": "faq",
        "weight": 10,
        "en": "Five or more FAQs are written out as text on the page (parking, booking, pets, group seats)",
        "ko": "자주 묻는 질문 5개 이상이 페이지에 글자로 있다",
        "en_tip": "Turn the questions people ask on the phone into Q&A. FAQ is the format AI answers quote most.",
        "ko_tip": "손님이 전화로 묻는 것을 그대로 Q&A로 옮기세요. FAQ는 AI 답변에 가장 잘 인용되는 형식입니다.",
        "detect": True,
    },
    {
        "id": "crawl",
        "weight": 8,
        "en": "Nothing blocks AI crawlers (GPTBot, OAI-SearchBot, PerplexityBot, ClaudeBot) — not robots.txt, not a full-screen banner",
        "ko": "홈페이지 robots.txt나 첫 화면 배너가 AI 크롤러를 막지 않는다",
        "en_tip": "Check robots.txt for those names under Disallow. Blocking AI training and blocking AI search are different switches.",
        "ko_tip": "robots.txt에 위 이름이 Disallow로 잡혀 있는지 보세요. “AI 학습 금지”와 “AI 검색 노출 금지”는 다른 설정입니다.",
        "detect": True,
    },
    {
        "id": "structured",
        "weight": 12,
        "en": "The page carries Schema.org JSON-LD for the business (LocalBusiness / Restaurant / Store)",
        "ko": "페이지에 사업장 구조화 데이터(JSON-LD: LocalBusiness·Restaurant)가 있다",
        "en_tip": "Paste the block from generate_geo_files into <head>, then check it once with Google Rich Results Test.",
        "ko_tip": "generate_geo_files가 만든 코드를 <head>에 붙이고 Google Rich Results Test로 한 번 확인하세요.",
        "detect": True,
    },
]

ITEM_BY_ID = {item["id"]: item for item in ITEMS}
TOTAL_WEIGHT = sum(item["weight"] for item in ITEMS)
assert TOTAL_WEIGHT == 100, TOTAL_WEIGHT

STATES = ("yes", "partial", "no", "unknown")
STATE_CREDIT = {"yes": 1.0, "partial": 0.5, "no": 0.0, "unknown": 0.0}

# --- business types ----------------------------------------------------------
TYPES = [
    {"value": "restaurant", "schema": "Restaurant", "cuisine": True,
     "en": "restaurant", "ko": "음식점·식당"},
    {"value": "cafe", "schema": "CafeOrCoffeeShop", "cuisine": True,
     "en": "café or bakery", "ko": "카페·베이커리"},
    {"value": "lodging", "schema": "LodgingBusiness", "cuisine": False,
     "en": "lodging business", "ko": "숙박업"},
    {"value": "beauty", "schema": "BeautySalon", "cuisine": False,
     "en": "beauty or nail studio", "ko": "미용·네일·피부관리"},
    {"value": "clinic", "schema": "MedicalClinic", "cuisine": False,
     "en": "clinic", "ko": "병원·의원·한의원"},
    {"value": "retail", "schema": "Store", "cuisine": False,
     "en": "retail shop", "ko": "소매·판매 매장"},
    {"value": "pro", "schema": "ProfessionalService", "cuisine": False,
     "en": "professional service", "ko": "전문 서비스"},
    {"value": "other", "schema": "LocalBusiness", "cuisine": False,
     "en": "local business", "ko": "기타 업종"},
]
TYPE_BY_VALUE = {t["value"]: t for t in TYPES}

# --- score bands (same wording as the web scorer) ----------------------------
BANDS = [
    {"min": 0, "max": 39, "en": "Foundation missing",
     "en_note": "Unify the basics before writing more promotion. In the other order each post adds confusion.",
     "ko": "기반 없음",
     "ko_note": "홍보 글을 더 쓰기 전에 기본 정보 통일부터. 순서를 바꾸면 쓸수록 혼란만 커집니다."},
    {"min": 40, "max": 59, "en": "Thin material",
     "en_note": "Add the facts, tables and structure AI can cite. Start with the three weak points below.",
     "ko": "재료 부족",
     "ko_note": "AI가 인용할 사실·표·구조를 보강하는 단계입니다. 위의 취약 3개부터."},
    {"min": 60, "max": 79, "en": "Solid",
     "en_note": "What is left is measurement and repetition. Log the same questions the same way.",
     "ko": "양호",
     "ko_note": "측정과 반복만 남았습니다. 같은 질문을 같은 방식으로 기록하세요."},
    {"min": 80, "max": 100, "en": "Strong",
     "en_note": "Keep it up and widen to nearby areas and other questions.",
     "ko": "우수",
     "ko_note": "유지하면서 인근 지역·다른 질문으로 넓히세요."},
]

# --- AI crawlers the crawl check looks at ------------------------------------
AI_CRAWLERS = [
    "GPTBot", "OAI-SearchBot", "ChatGPT-User",
    "PerplexityBot", "ClaudeBot", "Claude-User",
    "Google-Extended", "CCBot", "Applebot-Extended",
]

USER_AGENT = "zerolabel-geo-mcp/%s (+%s)" % (VERSION, REPO_URL)


def band(pct: int) -> dict:
    for item in BANDS:
        if item["min"] <= pct <= item["max"]:
            return item
    return BANDS[-1]


def type_info(value) -> dict:
    if not value:
        return TYPE_BY_VALUE["other"]
    key = str(value).strip().lower()
    return TYPE_BY_VALUE.get(key, TYPE_BY_VALUE["other"])
