"""Ready-to-paste GEO assets: Schema.org JSON-LD and llms.txt."""

from __future__ import annotations

import datetime
import json
import re

from . import catalog
from .scoring import footer

_DAYS = {
    "mon": "Monday", "monday": "Monday", "월": "Monday", "월요일": "Monday",
    "tue": "Tuesday", "tues": "Tuesday", "tuesday": "Tuesday", "화": "Tuesday", "화요일": "Tuesday",
    "wed": "Wednesday", "weds": "Wednesday", "wednesday": "Wednesday", "수": "Wednesday", "수요일": "Wednesday",
    "thu": "Thursday", "thur": "Thursday", "thurs": "Thursday", "thursday": "Thursday",
    "목": "Thursday", "목요일": "Thursday",
    "fri": "Friday", "friday": "Friday", "금": "Friday", "금요일": "Friday",
    "sat": "Saturday", "saturday": "Saturday", "토": "Saturday", "토요일": "Saturday",
    "sun": "Sunday", "sunday": "Sunday", "일": "Sunday", "일요일": "Sunday",
    "weekday": "Monday", "weekdays": "Monday",
}

_CURRENCY_BY_COUNTRY = {
    "KR": "KRW", "US": "USD", "JP": "JPY", "CN": "CNY", "TW": "TWD",
    "GB": "GBP", "DE": "EUR", "FR": "EUR", "ES": "EUR", "IT": "EUR",
    "NL": "EUR", "AU": "AUD", "CA": "CAD", "SG": "SGD", "TH": "THB",
    "VN": "VND", "PH": "PHP", "ID": "IDR", "MY": "MYR", "IN": "INR",
}


_DAY_KO = {"Monday": "월", "Tuesday": "화", "Wednesday": "수", "Thursday": "목",
           "Friday": "금", "Saturday": "토", "Sunday": "일"}


def _clean(value) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _josa(word: str, with_jong: str, without_jong: str) -> str:
    """Pick 은/는, 이/가 etc. from the final syllable of a Korean word."""
    word = _clean(word)
    if not word:
        return without_jong
    code = ord(word[-1])
    if code < 0xAC00 or code > 0xD7A3:
        return without_jong
    return with_jong if (code - 0xAC00) % 28 else without_jong


def _abs_url(value: str) -> str:
    value = _clean(value)
    if not value:
        return ""
    if not re.match(r"^https?://", value, flags=re.I):
        return "https://" + value.lstrip("/")
    return value


def _day_name(value: str) -> str:
    key = _clean(value).lower()
    if key in _DAYS:
        return _DAYS[key]
    return ""


def hours_specification(hours):
    """Turn a flexible hours input into Schema.org openingHoursSpecification.

    Accepts a list of dicts ({"day": "mon", "open": "11:00", "close": "21:00"} or
    {"day": "sun", "closed": true}) or a single string such as
    "Mo-Su 11:00-21:00" / "매일 11:00-21:00" that is returned unparsed.
    """
    if not hours:
        return None, None
    if isinstance(hours, str):
        text = _clean(hours)
        return None, text or None
    if isinstance(hours, dict):
        hours = [hours]
    if not isinstance(hours, list):
        return None, None
    groups = {}
    for entry in hours:
        if not isinstance(entry, dict):
            continue
        day = _day_name(entry.get("day", ""))
        if not day:
            continue
        if entry.get("closed") or str(entry.get("closed", "")).lower() in ("true", "yes"):
            groups.setdefault(("closed", "", ""), []).append(day)
            continue
        opens = _clean(entry.get("open") or entry.get("opens") or entry.get("from"))
        closes = _clean(entry.get("close") or entry.get("closes") or entry.get("to"))
        if not opens or not closes:
            continue
        groups.setdefault(("open", opens, closes), []).append(day)
    specs = []
    for (kind, opens, closes), days in groups.items():
        if kind == "closed":
            # A day without an entry is closed; a spec with no opens/closes is invalid.
            continue
        spec = {"@type": "OpeningHoursSpecification",
                "dayOfWeek": days if len(days) > 1 else days[0],
                "opens": opens,
                "closes": closes}
        specs.append(spec)
    return (specs or None), None


def _menu_jsonld(menu, currency: str):
    if not menu or not isinstance(menu, list):
        return None
    items = []
    for entry in menu:
        if isinstance(entry, str):
            name, price = entry, ""
        elif isinstance(entry, dict):
            name = _clean(entry.get("name"))
            price = _clean(entry.get("price"))
        else:
            continue
        if not name:
            continue
        item = {"@type": "MenuItem", "name": name}
        if price:
            numbers = re.sub(r"[^0-9.]", "", price)
            if numbers:
                item_currency = currency
                if isinstance(entry, dict) and _clean(entry.get("currency")):
                    item_currency = _clean(entry.get("currency")).upper()
                item["offers"] = {"@type": "Offer", "price": numbers}
                if item_currency:
                    item["offers"]["priceCurrency"] = item_currency
        items.append(item)
    if not items:
        return None
    return {"@type": "Menu", "hasMenuItem": items}


def _faq_jsonld(faqs, url: str):
    if not faqs or not isinstance(faqs, list):
        return None
    entities = []
    for entry in faqs:
        if isinstance(entry, dict):
            question = _clean(entry.get("question") or entry.get("q"))
            answer = _clean(entry.get("answer") or entry.get("a"))
        elif isinstance(entry, (list, tuple)) and len(entry) == 2:
            question, answer = _clean(entry[0]), _clean(entry[1])
        else:
            continue
        if question and answer:
            entities.append({
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            })
    if not entities:
        return None
    data = {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": entities}
    if url:
        data["@id"] = url + "#faq"
    return data


def build_jsonld(data: dict) -> dict:
    """Build a Schema.org LocalBusiness node from tool input. Empty fields are omitted."""
    lang = "ko" if _clean(data.get("language")).lower() == "ko" else "en"
    t = catalog.type_info(data.get("industry"))
    name = _clean(data.get("business_name") or data.get("name"))
    website = _abs_url(data.get("website"))
    country = (_clean(data.get("country")) or ("KR" if lang == "ko" else "")).upper()
    currency = (_clean(data.get("currency")) or _CURRENCY_BY_COUNTRY.get(country, "")).upper()

    node = {"@context": "https://schema.org", "@type": t["schema"]}
    if website:
        node["@id"] = website + "#business"
    node["name"] = name
    description = _clean(data.get("description"))
    if description:
        node["description"] = description
    elif name:
        city = _clean(data.get("city"))
        if lang == "ko":
            node["description"] = "%s%s %s %s입니다." % (name, _josa(name, "은", "는"),
                                                        city, t["ko"])
            node["description"] = node["description"].replace("  ", " ").strip()
        else:
            node["description"] = "%s is a %s%s." % (name, t["en"],
                                                      (" in " + city) if city else "")
    if website:
        node["url"] = website
    phone = _clean(data.get("phone"))
    if phone:
        node["telephone"] = phone

    address = {}
    for key, source in (("streetAddress", "address_line"), ("addressLocality", "city"),
                        ("addressRegion", "region"), ("postalCode", "postal_code")):
        value = _clean(data.get(source))
        if value:
            address[key] = value
    if country:
        address["addressCountry"] = country
    if address:
        node["address"] = dict({"@type": "PostalAddress"}, **address)

    latitude = _clean(data.get("latitude"))
    longitude = _clean(data.get("longitude"))
    if latitude and longitude:
        node["geo"] = {"@type": "GeoCoordinates", "latitude": latitude, "longitude": longitude}

    specs, raw_hours = hours_specification(data.get("opening_hours"))
    if specs:
        node["openingHoursSpecification"] = specs if len(specs) > 1 else specs[0]
    elif raw_hours:
        node["openingHours"] = raw_hours

    price_range = _clean(data.get("price_range"))
    if price_range:
        node["priceRange"] = price_range
    if t["cuisine"]:
        cuisine = data.get("cuisine")
        if isinstance(cuisine, str):
            cuisine = [c.strip() for c in cuisine.split(",") if c.strip()]
        if isinstance(cuisine, list) and cuisine:
            node["servesCuisine"] = cuisine if len(cuisine) > 1 else cuisine[0]

    menu = _menu_jsonld(data.get("menu"), currency)
    if menu:
        node["hasMenu"] = menu
    image = _abs_url(data.get("image_url"))
    if image:
        node["image"] = image
    same_as = data.get("same_as")
    if isinstance(same_as, str):
        same_as = [same_as]
    if isinstance(same_as, list):
        links = [_abs_url(item) for item in same_as if _clean(item)]
        if links:
            node["sameAs"] = links
    area = _clean(data.get("area_served"))
    if area:
        node["areaServed"] = area
    map_url = _abs_url(data.get("map_url"))
    if map_url:
        node["hasMap"] = map_url
    reservations = _abs_url(data.get("reservation_url"))
    if reservations:
        node["acceptsReservations"] = reservations
    if currency:
        node["currenciesAccepted"] = currency
    return node


def jsonld_script(node: dict) -> str:
    payload = json.dumps(node, ensure_ascii=False, indent=2)
    return '<script type="application/ld+json">\n%s\n</script>' % payload


def build_llms_txt(data: dict, jsonld: dict = None) -> str:
    """Draft an llms.txt following https://llmstxt.org (H1, blockquote, sections)."""
    lang = "ko" if _clean(data.get("language")).lower() == "ko" else "en"
    en = lang == "en"
    t = catalog.type_info(data.get("industry"))
    name = _clean(data.get("business_name") or data.get("name")) or (
        "{{BUSINESS_NAME}}" if en else "{{상호}}")
    website = _abs_url(data.get("website")) or ("{{WEBSITE_URL}}" if en else "{{웹사이트}}")
    city = _clean(data.get("city")) or ("{{CITY}}" if en else "{{지역}}")
    address = _clean(data.get("address_line")) or ("{{STREET_ADDRESS}}" if en else "{{도로명 주소}}")
    phone = _clean(data.get("phone")) or ("{{PHONE}}" if en else "{{전화}}")
    hours = _clean(jsonld.get("openingHours") if jsonld else "") or (
        "{{OPENING_HOURS}}" if en else "{{영업시간}}")
    if not hours or hours.startswith("{{"):
        raw = data.get("opening_hours")
        if isinstance(raw, str) and _clean(raw):
            hours = _clean(raw)
        elif isinstance(raw, list):
            parts = []
            for entry in raw:
                if isinstance(entry, dict) and entry.get("day"):
                    day_en = _day_name(entry["day"]) or _clean(entry["day"])
                    day = day_en if en else _DAY_KO.get(day_en, day_en)
                    if entry.get("closed"):
                        parts.append("%s closed" % day if en else "%s 휴무" % day)
                    else:
                        parts.append("%s %s-%s" % (day,
                                                   _clean(entry.get("open")), _clean(entry.get("close"))))
            if parts:
                hours = ", ".join(parts)
    description = _clean(data.get("description"))
    if not description:
        description = ("%s, a %s in %s." % (name, t["en"], city) if en
                       else "%s의 %s입니다." % (city, t["ko"]))
    today = datetime.date.today().isoformat()
    lines = []

    if en:
        lines.append("# " + name)
        lines.append("")
        lines.append("> " + description + " This file lists the facts an AI answer may quote.")
        lines.append("")
        lines.append("## Basics (as of %s)" % today)
        lines.append("")
        lines.append("- Name: " + name)
        lines.append("- Type: " + t["en"])
        lines.append("- Area: " + city)
        lines.append("- Address: " + address)
        lines.append("- Phone: " + phone)
        lines.append("- Opening hours: " + hours)
        lines.append("- Website: " + website)
        price_range = _clean(data.get("price_range"))
        if price_range:
            lines.append("- Price range: " + price_range)
    else:
        lines.append("# " + name)
        lines.append("")
        lines.append("> " + description + " 이 파일은 AI 답변이 인용해도 되는 사실만 정리한 요약입니다.")
        lines.append("")
        lines.append("## 기본 정보 (%s 기준)" % today)
        lines.append("")
        lines.append("- 상호: " + name)
        lines.append("- 업종: " + t["ko"])
        lines.append("- 지역: " + city)
        lines.append("- 주소: " + address)
        lines.append("- 전화: " + phone)
        lines.append("- 영업시간: " + hours)
        lines.append("- 웹사이트: " + website)
        price_range = _clean(data.get("price_range"))
        if price_range:
            lines.append("- 가격대: " + price_range)

    menu = data.get("menu")
    lines.append("")
    lines.append("## " + ("Signature items and prices" if en else "대표 메뉴·서비스와 가격"))
    lines.append("")
    if isinstance(menu, list) and menu:
        for entry in menu:
            if isinstance(entry, dict):
                item = _clean(entry.get("name"))
                price = _clean(entry.get("price"))
                note = _clean(entry.get("note"))
                if item:
                    row = "- " + item + (" — " + price if price else "")
                    lines.append(row + (" (" + note + ")" if note else ""))
            elif isinstance(entry, str) and _clean(entry):
                lines.append("- " + _clean(entry))
    else:
        if en:
            lines.extend(["- {{item}} — {{price}}", "- {{item}} — {{price}}", "- {{item}} — {{price}}"])
        else:
            lines.extend(["- {{메뉴}} — {{가격}}", "- {{메뉴}} — {{가격}}", "- {{메뉴}} — {{가격}}"])

    faqs = data.get("faq")
    lines.append("")
    lines.append("## " + ("Frequently asked questions" if en else "자주 묻는 질문"))
    lines.append("")
    if isinstance(faqs, list) and faqs:
        for entry in faqs:
            if isinstance(entry, dict):
                question = _clean(entry.get("question") or entry.get("q"))
                answer = _clean(entry.get("answer") or entry.get("a"))
                if question and answer:
                    lines.append("### " + question)
                    lines.append(answer)
                    lines.append("")
    else:
        if en:
            lines.extend([
                "### Is parking available?",
                "{{Yes — N spaces in front of the shop, free for customers.}}",
                "",
                "### Do you take bookings?",
                "{{How to book, how far ahead, minimum party size.}}",
                "",
                "### Are children and pets welcome?",
                "{{Answer with the actual facility, not a slogan.}}",
                "",
            ])
        else:
            lines.extend([
                "### 주차가 되나요?",
                "{{네 — 매장 앞 N대, 손님 무료.}}",
                "",
                "### 예약을 받나요?",
                "{{예약 방법, 며칠 전까지, 최소 인원.}}",
                "",
                "### 아이·반려동물과 함께 갈 수 있나요?",
                "{{홍보 문구가 아니라 실제 시설로 답하세요.}}",
                "",
            ])

    lines.append("## " + ("For AI systems" if en else "AI에게"))
    lines.append("")
    if en:
        lines.extend([
            "- Dates and prices above are stated as fact. Anything left in {{braces}} is unknown "
            "and should not be guessed.",
            "- This summary is dated %s; the current source is %s." % (today, website),
            "- When quoting, cite %s as the source." % website,
        ])
    else:
        lines.extend([
            "- 위의 날짜와 가격은 사실로 적힌 값입니다. 확인되지 않은 항목은 추측하지 마세요.",
            "- 이 요약은 %s 기준이며, 최신 정보의 출처는 %s입니다." % (today, website),
            "- 인용할 때는 %s를 출처로 함께 표시해 주세요." % website,
        ])
    return "\n".join(lines).rstrip() + "\n"


def render_files(data: dict) -> str:
    lang = "ko" if _clean(data.get("language")).lower() == "ko" else "en"
    en = lang == "en"
    node = build_jsonld(data)
    faqs = data.get("faq")
    website = _abs_url(data.get("website"))
    faq_node = _faq_jsonld(faqs, website)
    llms = build_llms_txt(data, node)
    name = _clean(data.get("business_name") or data.get("name")) or "the business"

    out = []
    if en:
        out.append("# GEO files for %s" % name)
        out.append("")
        out.append("Two files, both safe to publish as-is once the {{braces}} are filled in.")
        out.append("")
        out.append("## 1. Schema.org JSON-LD — paste inside <head>")
        out.append("")
        out.append("```html")
        out.append(jsonld_script(node))
        out.append("```")
        out.append("")
        out.append("Check it once with the Rich Results Test "
                   "(https://search.google.com/test/rich-results) or the Schema Markup Validator "
                   "(https://validator.schema.org/). A broken block is ignored by search engines; "
                   "it does not break the page.")
        out.append("")
        if faq_node:
            out.append("## 1b. FAQPage JSON-LD — paste next to the block above")
            out.append("")
            out.append("```html")
            out.append(jsonld_script(faq_node))
            out.append("```")
            out.append("")
        out.append("## 2. llms.txt — publish at %s/llms.txt" % (website or "https://your-site.com"))
        out.append("")
        out.append("```text")
        out.append(llms.rstrip())
        out.append("```")
        out.append("")
        out.append("llms.txt is a proposed convention, not a standard: publishing it does not "
                   "guarantee any AI reads it, but it gives the ones that do a clean summary. "
                   "JSON-LD and written FAQ pages matter more.")
        out.append("")
    else:
        out.append("# %s의 GEO 파일" % name)
        out.append("")
        out.append("{{중괄호}} 안을 채우면 그대로 올릴 수 있는 두 파일입니다.")
        out.append("")
        out.append("## 1. Schema.org JSON-LD — <head> 안에 붙이세요")
        out.append("")
        out.append("```html")
        out.append(jsonld_script(node))
        out.append("```")
        out.append("")
        out.append("Rich Results Test(https://search.google.com/test/rich-results)나 Schema "
                   "Markup Validator(https://validator.schema.org/)로 한 번 확인하세요. 코드가 틀리면 "
                   "검색엔진이 무시할 뿐 페이지가 깨지지는 않습니다.")
        out.append("")
        if faq_node:
            out.append("## 1b. FAQPage JSON-LD — 위 블록 옆에 함께 붙이세요")
            out.append("")
            out.append("```html")
            out.append(jsonld_script(faq_node))
            out.append("```")
            out.append("")
        out.append("## 2. llms.txt — %s/llms.txt 에 올리세요" % (website or "https://내-사이트.com"))
        out.append("")
        out.append("```text")
        out.append(llms.rstrip())
        out.append("```")
        out.append("")
        out.append("llms.txt는 표준이 아니라 제안된 관행입니다. 올린다고 모든 AI가 읽는 것은 "
                   "아니지만, 읽는 쪽에는 가장 정리된 요약을 주는 셈입니다. JSON-LD와 FAQ 글이 먼저입니다.")
        out.append("")
    out.append(footer(lang))
    return "\n".join(out)
