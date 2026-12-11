"""Tests for the JSON-LD and llms.txt generators."""

import json
import re
import unittest

from zerolabel_geo_mcp import catalog, generators

BASE = {
    "business_name": "Harbor Crab House",
    "industry": "restaurant",
    "website": "https://example.test",
    "address_line": "12 Harbor-gil, 1F",
    "city": "Yeongdeok",
    "region": "Gyeongbuk",
    "postal_code": "36446",
    "country": "KR",
    "phone": "+82-54-000-0000",
    "opening_hours": [
        {"day": "mon", "open": "11:00", "close": "21:00"},
        {"day": "tue", "open": "11:00", "close": "21:00"},
        {"day": "sun", "closed": True},
    ],
    "menu": [{"name": "Snow crab set", "price": "80,000 KRW"}],
    "faq": [{"question": "Do you take bookings?", "answer": "By phone, one day ahead."}],
    "cuisine": "Korean, Seafood",
    "price_range": "40,000-120,000 KRW",
}


def extract_blocks(text):
    return re.findall(r'<script type="application/ld\+json">\n(.*?)\n</script>', text, re.S)


class JsonLdTest(unittest.TestCase):
    def test_core_fields(self):
        node = generators.build_jsonld(BASE)
        self.assertEqual(node["@context"], "https://schema.org")
        self.assertEqual(node["@type"], "Restaurant")
        self.assertEqual(node["name"], "Harbor Crab House")
        self.assertEqual(node["address"]["@type"], "PostalAddress")
        self.assertEqual(node["address"]["addressCountry"], "KR")
        self.assertEqual(node["url"], "https://example.test")
        self.assertEqual(node["@id"], "https://example.test#business")

    def test_http_prefix_is_added(self):
        node = generators.build_jsonld(dict(BASE, website="example.test"))
        self.assertEqual(node["url"], "https://example.test")
        self.assertEqual(node["image"] if "image" in node else "", "")

    def test_empty_fields_are_omitted(self):
        node = generators.build_jsonld({"business_name": "Only Name"})
        self.assertNotIn("telephone", node)
        self.assertNotIn("address", node)
        self.assertNotIn("url", node)
        self.assertNotIn("geo", node)
        self.assertEqual(node["name"], "Only Name")
        json.dumps(node)  # still serialisable

    def test_hours_are_grouped_and_closed_days_dropped(self):
        node = generators.build_jsonld(BASE)
        specs = node["openingHoursSpecification"]
        self.assertIsInstance(specs, dict)  # one spec is not wrapped in a list
        self.assertEqual(sorted(specs["dayOfWeek"]), ["Monday", "Tuesday"])
        self.assertEqual(specs["opens"], "11:00")
        # a closed day must not produce a spec without opens/closes
        self.assertIn("closes", specs)
        self.assertEqual(generators.hours_specification(BASE["opening_hours"])[0], [specs])

    def test_single_day_is_not_a_list(self):
        node = generators.build_jsonld({"business_name": "X",
                                        "opening_hours": [{"day": "wed", "open": "09:00", "close": "18:00"}]})
        self.assertEqual(node["openingHoursSpecification"]["dayOfWeek"], "Wednesday")

    def test_raw_hours_string_is_kept(self):
        node = generators.build_jsonld({"business_name": "X", "opening_hours": "Mo-Su 11:00-21:00"})
        self.assertEqual(node["openingHours"], "Mo-Su 11:00-21:00")
        self.assertNotIn("openingHoursSpecification", node)

    def test_menu_prices_are_numeric(self):
        node = generators.build_jsonld(BASE)
        item = node["hasMenu"]["hasMenuItem"][0]
        self.assertEqual(item["name"], "Snow crab set")
        self.assertEqual(item["offers"]["price"], "80000")
        self.assertEqual(item["offers"]["priceCurrency"], "KRW")

    def test_currency_defaults_from_country(self):
        node = generators.build_jsonld({"business_name": "X", "country": "US"})
        self.assertEqual(node["currenciesAccepted"], "USD")

    def test_cuisine_list(self):
        node = generators.build_jsonld(BASE)
        self.assertEqual(node["servesCuisine"], ["Korean", "Seafood"])

    def test_same_as_string_becomes_list(self):
        node = generators.build_jsonld({"business_name": "X", "same_as": "instagram.com/x"})
        self.assertEqual(node["sameAs"], ["https://instagram.com/x"])

    def test_geo_requires_both_numbers(self):
        node = generators.build_jsonld({"business_name": "X", "latitude": "36.4"})
        self.assertNotIn("geo", node)

    def test_non_restaurant_type_has_no_cuisine(self):
        node = generators.build_jsonld({"business_name": "X", "industry": "clinic",
                                        "cuisine": "Korean"})
        self.assertEqual(node["@type"], "MedicalClinic")
        self.assertNotIn("servesCuisine", node)

    def test_unknown_industry_falls_back(self):
        node = generators.build_jsonld({"business_name": "X", "industry": "spaceship"})
        self.assertEqual(node["@type"], "LocalBusiness")

    def test_korean_description_uses_correct_particle(self):
        node = generators.build_jsonld({"business_name": "이오대게", "industry": "restaurant",
                                        "city": "영덕", "language": "ko"})
        self.assertTrue(node["description"].startswith("이오대게는"))
        node = generators.build_jsonld({"business_name": "강구식당", "industry": "restaurant",
                                        "city": "영덕", "language": "ko"})
        self.assertTrue(node["description"].startswith("강구식당은"))


class LlmsTxtTest(unittest.TestCase):
    def test_header_and_summary(self):
        node = generators.build_jsonld(BASE)
        text = generators.build_llms_txt(BASE, node)
        self.assertTrue(text.startswith("# Harbor Crab House"))
        self.assertIn("\n> ", text)
        self.assertIn("- Address: 12 Harbor-gil, 1F", text)
        self.assertIn("- Phone: +82-54-000-0000", text)

    def test_menu_and_faq_are_included(self):
        text = generators.build_llms_txt(BASE, generators.build_jsonld(BASE))
        self.assertIn("- Snow crab set — 80,000 KRW", text)
        self.assertIn("### Do you take bookings?", text)
        self.assertIn("By phone, one day ahead.", text)

    def test_placeholders_when_fields_are_missing(self):
        text = generators.build_llms_txt({"business_name": "Bare"}, {})
        self.assertIn("{{PHONE}}", text)
        self.assertIn("{{OPENING_HOURS}}", text)
        self.assertIn("For AI systems", text)

    def test_korean_version(self):
        data = dict(BASE, language="ko", business_name="이오대게 하저점")
        text = generators.build_llms_txt(data, generators.build_jsonld(data))
        self.assertIn("## 기본 정보", text)
        self.assertIn("- 상호: 이오대게 하저점", text)
        self.assertIn("## AI에게", text)
        self.assertIn("휴무", text)

    def test_markdown_special_characters_survive(self):
        data = dict(BASE, business_name="Crab & Co | Best")
        text = generators.build_llms_txt(data, generators.build_jsonld(data))
        self.assertIn("# Crab & Co | Best", text)


class RenderFilesTest(unittest.TestCase):
    def test_both_files_and_valid_json(self):
        text = generators.render_files(BASE)
        blocks = extract_blocks(text)
        self.assertEqual(len(blocks), 2)  # business + FAQPage
        for block in blocks:
            json.loads(block)
        self.assertIn("# Harbor Crab House", text)
        self.assertIn("/llms.txt", text)
        self.assertIn(catalog.KIT_EN_URL, text)
        self.assertIn("<script type=\"application/ld+json\">", text)

    def test_faq_block_absent_without_faqs(self):
        text = generators.render_files({"business_name": "No FAQ"})
        self.assertEqual(len(extract_blocks(text)), 1)

    def test_korean_render(self):
        text = generators.render_files(dict(BASE, language="ko"))
        self.assertIn("GEO 파일", text)
        self.assertIn(catalog.KIT_KR_URL, text)
        json.loads(extract_blocks(text)[0])

    def test_braces_are_not_invented_data(self):
        text = generators.render_files({"business_name": "Sparse"})
        self.assertIn("{{", text)
        for block in extract_blocks(text):
            node = json.loads(block)
            self.assertEqual(node["name"], "Sparse")


if __name__ == "__main__":
    unittest.main()
