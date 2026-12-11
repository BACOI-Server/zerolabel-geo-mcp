"""Tests for the 10-item rubric, the live scan and the report."""

import unittest

from zerolabel_geo_mcp import catalog, scoring


class NormaliseStateTest(unittest.TestCase):
    def test_accepts_booleans_and_words(self):
        self.assertEqual(scoring.normalise_state(True), "yes")
        self.assertEqual(scoring.normalise_state(False), "no")
        self.assertEqual(scoring.normalise_state("YES"), "yes")
        self.assertEqual(scoring.normalise_state("partial"), "partial")
        self.assertEqual(scoring.normalise_state("없음"), "no")
        self.assertEqual(scoring.normalise_state("maybe"), "unknown")
        self.assertEqual(scoring.normalise_state(None), "unknown")
        self.assertEqual(scoring.normalise_state(1), "yes")
        self.assertEqual(scoring.normalise_state(0), "no")

    def test_unknown_keys_are_ignored(self):
        checks = scoring.normalise_checks({"faq": "yes", "nonsense": "yes"})
        self.assertEqual(checks["faq"], "yes")
        self.assertNotIn("nonsense", checks)
        self.assertEqual(len(checks), 10)


class ScoreTest(unittest.TestCase):
    def test_weights_sum_to_one_hundred(self):
        self.assertEqual(sum(item["weight"] for item in catalog.ITEMS), 100)

    def test_all_yes_is_a_hundred(self):
        checks = {item["id"]: "yes" for item in catalog.ITEMS}
        result = scoring.score(checks)
        self.assertEqual(result["score"], 100)
        self.assertEqual(result["coverage"], 100)
        self.assertEqual(result["band"]["en"], "Strong")
        self.assertFalse(result["provisional"])
        self.assertEqual(result["weak"], [])

    def test_all_no_is_zero(self):
        checks = {item["id"]: "no" for item in catalog.ITEMS}
        result = scoring.score(checks)
        self.assertEqual(result["score"], 0)
        self.assertEqual(result["band"]["en"], "Foundation missing")

    def test_partial_counts_half(self):
        checks = {item["id"]: "no" for item in catalog.ITEMS}
        checks["structured"] = "partial"  # weight 12
        self.assertEqual(scoring.score(checks)["points"], 6)

    def test_unknown_is_excluded_not_penalised(self):
        result = scoring.score({"faq": "yes", "reviews": "yes"})
        self.assertEqual(result["possible"], 20)
        self.assertEqual(result["score"], 100)
        self.assertTrue(result["provisional"])  # 20 of 100 points is not a verdict
        self.assertEqual(result["answered"], 2)

    def test_nothing_answered_gives_no_score(self):
        result = scoring.score({})
        self.assertEqual(result["possible"], 0)
        self.assertEqual(result["score"], 0)
        self.assertEqual(len(result["unverified"]), 10)

    def test_weak_lists_failed_before_unanswered(self):
        result = scoring.score({"structured": "no", "faq": "partial"})
        self.assertEqual(result["weak"][0]["id"], "structured")
        self.assertEqual(len(result["weak"]), 2)
        self.assertTrue(all(row["state"] != "unknown" for row in result["weak"]))
        self.assertEqual(len(result["unverified"]), 8)

    def test_top_n_limits_the_weak_list(self):
        checks = {item["id"]: "no" for item in catalog.ITEMS}
        self.assertEqual(len(scoring.score(checks, top_n=1)["weak"]), 1)

    def test_band_edges(self):
        self.assertEqual(catalog.band(0)["en"], "Foundation missing")
        self.assertEqual(catalog.band(39)["en"], "Foundation missing")
        self.assertEqual(catalog.band(40)["en"], "Thin material")
        self.assertEqual(catalog.band(79)["en"], "Solid")
        self.assertEqual(catalog.band(80)["en"], "Strong")
        self.assertEqual(catalog.band(100)["en"], "Strong")


class RobotsTest(unittest.TestCase):
    def test_no_robots_means_allowed(self):
        verdicts = scoring.parse_robots("")
        self.assertTrue(all(value == "absent" for value in verdicts.values()))

    def test_wildcard_disallow_blocks_everything(self):
        verdicts = scoring.parse_robots("User-agent: *\nDisallow: /\n")
        self.assertTrue(all(value == "blocked" for value in verdicts.values()))

    def test_named_bot_blocked_others_allowed(self):
        robots = "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /admin\n"
        verdicts = scoring.parse_robots(robots)
        self.assertEqual(verdicts["GPTBot"], "blocked")
        self.assertEqual(verdicts["ClaudeBot"], "allowed")

    def test_allow_after_disallow_wins(self):
        robots = "User-agent: ClaudeBot\nDisallow: /\nAllow: /\n"
        self.assertEqual(scoring.parse_robots(robots)["ClaudeBot"], "allowed")


SAMPLE_HTML = """
<html><head><title>Sample Shop</title>
<script type="application/ld+json">
{"@context":"https://schema.org","@graph":[
  {"@type":"Restaurant","name":"Sample"},
  {"@type":"FAQPage","mainEntity":[]}]}
</script></head>
<body><h2>Do you take bookings?</h2><h2>Is parking free?</h2></body></html>
"""


class DetectionTest(unittest.TestCase):
    def test_finds_business_jsonld(self):
        state, types = scoring.detect_structured(SAMPLE_HTML)
        self.assertEqual(state, "yes")
        self.assertIn("Restaurant", types)
        self.assertIn("FAQPage", types)

    def test_jsonld_without_business_type_is_partial(self):
        html = '<script type="application/ld+json">{"@type":"WebSite"}</script>'
        self.assertEqual(scoring.detect_structured(html)[0], "partial")

    def test_no_jsonld_is_no(self):
        self.assertEqual(scoring.detect_structured("<html></html>")[0], "no")

    def test_broken_jsonld_is_not_counted(self):
        html = '<script type="application/ld+json">{not json}</script>'
        self.assertEqual(scoring.detect_structured(html)[0], "no")

    def test_faqpage_is_yes(self):
        self.assertEqual(scoring.detect_faq(SAMPLE_HTML, ["FAQPage"])[0], "yes")

    def test_question_headings_need_three_to_count(self):
        three = SAMPLE_HTML.replace("</body>", "<h3>Are dogs welcome?</h3></body>")
        self.assertEqual(scoring.detect_faq(three, [])[0], "partial")
        self.assertEqual(scoring.detect_faq(SAMPLE_HTML, [])[0], "no")
        self.assertEqual(scoring.detect_faq("<html><body>Hello</body></html>", [])[0], "no")

    def test_details_blocks_count_as_faq(self):
        html = "<details><summary>Q1</summary>A</details>" * 3
        self.assertEqual(scoring.detect_faq(html, [])[0], "partial")


class FetchGuardTest(unittest.TestCase):
    def test_rejects_non_http(self):
        self.assertFalse(scoring.fetch_text("file:///etc/passwd")["ok"])

    def test_rejects_private_addresses(self):
        result = scoring.fetch_text("http://127.0.0.1:8000/")
        self.assertFalse(result["ok"])
        self.assertIn("private", result["error"])

    def test_rejects_localhost_name(self):
        self.assertFalse(scoring.fetch_text("http://localhost:8765/")["ok"])

    def test_unresolvable_host_says_so(self):
        result = scoring.fetch_text("https://no-such-domain-xyz-12345.invalid/")
        self.assertFalse(result["ok"])
        self.assertIn("resolve", result["error"])


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.checks = {"structured": "no", "faq": "partial", "page": "yes",
                       "consistency": "yes", "pin": "yes", "specifics": "no",
                       "menu": "no", "reviews": "yes", "replies": "no", "crawl": "yes"}
        self.result = scoring.score(self.checks)
        self.text = scoring.render_audit("Sample Shop", "restaurant", "", self.result,
                                         self.checks, {"checked": False}, "en")

    def test_report_has_score_and_links(self):
        self.assertIn("Score:", self.text)
        self.assertIn(catalog.KIT_EN_URL, self.text)
        self.assertIn(catalog.WEB_SCORER_EN_URL, self.text)
        self.assertIn(catalog.REPO_URL, self.text)

    def test_report_lists_all_ten_checks(self):
        for item in catalog.ITEMS:
            self.assertIn(item["en"].replace("|", "/")[:40], self.text)

    def test_korean_report(self):
        text = scoring.render_audit("샘플", "restaurant", "", self.result, self.checks,
                                    {"checked": False}, "ko")
        self.assertIn("점수:", text)
        self.assertIn(catalog.KIT_KR_URL, text)

    def test_provisional_wording_when_half_answered(self):
        result = scoring.score({"faq": "yes", "reviews": "yes"})
        text = scoring.render_audit("Sample", "other", "", result, {}, {"checked": False}, "en")
        self.assertIn("provisional", text.lower())
        self.assertNotIn("Strong", text)

    def test_scan_results_are_reported(self):
        scan = {"checked": True, "reachable": True, "final_url": "https://x.test/",
                "status": 200, "structured": {"state": "yes", "types": ["Restaurant"]},
                "crawl": {"state": "yes"}, "blocked_bots": [],
                "faq": {"state": "yes", "signal": "FAQPage structured data found"},
                "llms_txt": {"present": False, "status": 404, "bytes": 0}, "notes": []}
        checks = scoring.apply_scan(scoring.normalise_checks({}), scan)
        self.assertEqual(checks["structured"], "yes")
        self.assertEqual(checks["page"], "yes")
        self.assertEqual(checks["faq"], "yes")
        self.assertEqual(checks["crawl"], "yes")
        self.assertEqual(checks["menu"], "unknown")  # not inferable from the page
        text = scoring.render_audit("Sample", "restaurant", "https://x.test/",
                                    scoring.score(checks), checks, scan, "en")
        self.assertIn("What the live scan saw", text)

    def test_user_answer_beats_scan(self):
        scan = {"checked": True, "reachable": True, "structured": {"state": "yes", "types": []},
                "crawl": {"state": "yes"}, "blocked_bots": [],
                "faq": {"state": "no", "signal": "none"}, "llms_txt": {"present": False},
                "notes": []}
        checks = scoring.apply_scan(scoring.normalise_checks({"structured": "no"}), scan)
        self.assertEqual(checks["structured"], "no")


if __name__ == "__main__":
    unittest.main()
