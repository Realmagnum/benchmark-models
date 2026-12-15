import unittest

import quality_suite as qs
import compare_quality as cq
from unittest.mock import patch
import io
import json


class ScoreTests(unittest.TestCase):
    def test_numeric_normalization(self):
        self.assertEqual(qs.normalize_number("1,200"), "1200")
        self.assertEqual(qs.normalize_number("12.0"), "12")
        self.assertIsNone(qs.normalize_number("about 12"))

    def test_answer_extraction_requires_explicit_final_line(self):
        self.assertEqual(qs.extract_answer("Work: 7\nAnswer: 12"), "12")
        self.assertEqual(qs.extract_answer("Решение\nОтвет: 12."), "12")
        self.assertIsNone(qs.extract_answer("The answer is 12"))
        self.assertIsNone(qs.extract_answer("12"))

    def test_canonical_answer_parsing(self):
        self.assertEqual(qs.expected_answer("gsm8k", {"answer": "calc\n#### 1,200"}), "1,200")
        self.assertEqual(qs.expected_answer("mgsm_ru", {"answer_number": 12, "answer": "12"}), "12")

    def test_sample_is_deterministic_and_stable_order(self):
        rows = [{"n": i} for i in range(20)]
        a = qs.sample(rows, 7, "gsm8k")
        b = qs.sample(rows, 7, "gsm8k")
        self.assertEqual([i for i, _ in a], [i for i, _ in b])
        self.assertEqual([i for i, _ in a], sorted(i for i, _ in a))

    def test_wilson_interval_bounds(self):
        low, high = qs.wilson(5, 10)
        self.assertLess(low, 0.5)
        self.assertGreater(high, 0.5)
        self.assertEqual(qs.wilson(0, 0), (0.0, 0.0))

    def test_exact_mcnemar(self):
        self.assertAlmostEqual(cq.mcnemar_exact(10, 0), 2 / 1024)
        self.assertEqual(cq.mcnemar_exact(0, 0), 1.0)

    def test_api_styles_are_distinct_and_disable_reasoning(self):
        class FakeResponse(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *args): self.close()

        captured = []

        def fake_open(req, timeout):
            captured.append(json.loads(req.data))
            return FakeResponse(json.dumps({"choices": [{"message": {"content": "Answer: 1"},
                                                       "finish_reason": "stop"}]}).encode())

        with patch.object(qs.urllib.request, "urlopen", side_effect=fake_open):
            qs.request("http://localhost", "model", "test", 10, "llama.cpp")
            qs.request("http://localhost", "model", "test", 10, "strata")
        self.assertEqual(captured[0]["chat_template_kwargs"], {"reasoning": False})
        self.assertEqual(captured[1]["reasoning_effort"], "none")
        self.assertFalse(captured[1]["enable_thinking"])


if __name__ == "__main__":
    unittest.main()
