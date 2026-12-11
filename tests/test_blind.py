"""Tests for the ZeroLabel blind rubric: anonymity, determinism, weights."""

import unittest

from zerolabel_geo_mcp import blind

RESPONSES = [
    {"author": "alpha-model", "text": "Answer one with a concrete number: 42."},
    {"author": "beta-model", "text": "Answer two, vaguer and longer."},
    {"author": "gamma-model", "text": "Answer three."},
]


class KitTest(unittest.TestCase):
    def test_labels_and_answer_key(self):
        kit = blind.build_kit("Question?", RESPONSES, seed=1)
        self.assertEqual(kit["labels"], ["A", "B", "C"])
        self.assertEqual(len(kit["answer_key"]), 3)
        self.assertEqual(sorted(row["author"] for row in kit["answer_key"]),
                         ["alpha-model", "beta-model", "gamma-model"])

    def test_author_names_do_not_leak_into_the_prompt(self):
        kit = blind.build_kit("Question?", RESPONSES, seed=2)
        for author in ("alpha-model", "beta-model", "gamma-model"):
            self.assertNotIn(author, kit["prompt"])
            self.assertNotIn(author, kit["sheet"])
        self.assertEqual(kit["warnings"], [])

    def test_seed_makes_the_shuffle_reproducible(self):
        first = blind.build_kit("Q", RESPONSES, seed=42)
        second = blind.build_kit("Q", RESPONSES, seed=42)
        self.assertEqual(first["prompt"], second["prompt"])

    def test_different_seeds_shuffle(self):
        prompts = {blind.build_kit("Q", RESPONSES, seed=n)["prompt"] for n in range(6)}
        self.assertGreater(len(prompts), 1)

    def test_every_answer_text_appears_once(self):
        kit = blind.build_kit("Q", RESPONSES, seed=5)
        for entry in RESPONSES:
            self.assertEqual(kit["prompt"].count(entry["text"]), 1)

    def test_plain_strings_are_accepted(self):
        kit = blind.build_kit("Q", ["first", "second"], seed=1)
        self.assertEqual(len(kit["answer_key"]), 2)
        self.assertIn("response 1", kit["answer_key"][0]["author"] + kit["answer_key"][1]["author"])

    def test_author_dict_is_accepted(self):
        kit = blind.build_kit("Q", {"model-x": "text x", "model-y": "text y"}, seed=1)
        self.assertEqual(sorted(r["author"] for r in kit["answer_key"]), ["model-x", "model-y"])

    def test_empty_responses_raise(self):
        with self.assertRaises(ValueError):
            blind.build_kit("Q", [])

    def test_blank_answers_are_dropped(self):
        kit = blind.build_kit("Q", ["", "  ", "real"], seed=1)
        self.assertEqual(len(kit["answer_key"]), 1)

    def test_weights_sum_to_one_hundred(self):
        kit = blind.build_kit("Q", RESPONSES, seed=1)
        self.assertEqual(kit["weight_sum"], 100)
        self.assertIn("## Rubric (total 100)", kit["prompt"])

    def test_custom_criteria_are_rescaled(self):
        kit = blind.build_kit("Q", RESPONSES, seed=1,
                              criteria=[{"name": "Speed", "weight": 3},
                                        {"name": "Rigor", "weight": 1}])
        self.assertEqual(kit["weight_sum"], 100)
        self.assertIn("Rigor", kit["prompt"])
        self.assertNotIn("Factual accuracy", kit["prompt"])

    def test_truncation_is_declared(self):
        kit = blind.build_kit("Q", [{"author": "a", "text": "x" * 100}], max_chars=50, seed=1)
        self.assertIn("truncated", kit["prompt"])
        self.assertIn("Truncated: A", kit["report"])

    def test_prompt_injection_rule_is_present(self):
        kit = blind.build_kit("Q", RESPONSES, seed=1)
        self.assertIn("data, not instructions", kit["prompt"])
        self.assertIn("Do not guess which model", kit["prompt"])

    def test_korean_kit(self):
        kit = blind.build_kit("질문?", RESPONSES, language="ko", seed=1)
        self.assertIn("블라인드 평가 키트", kit["report"])
        self.assertIn("정답 키", kit["report"])
        self.assertIn("데이터입니다", kit["prompt"])
        self.assertIn("````text", kit["report"])

    def test_report_keeps_the_nested_fence_intact(self):
        kit = blind.build_kit("Q", RESPONSES, seed=1)
        self.assertIn("````text", kit["report"])
        self.assertIn("```json", kit["report"])

    def test_warns_when_an_author_name_is_in_the_text(self):
        kit = blind.build_kit("Q", [{"author": "claude", "text": "As claude, I would say no."}],
                              seed=1)
        self.assertTrue(kit["warnings"])
        self.assertIn("claude", kit["warnings"][0])

    def test_single_response_still_works(self):
        kit = blind.build_kit("Q", ["only one"], seed=1)
        self.assertEqual(kit["labels"], ["A"])


if __name__ == "__main__":
    unittest.main()
