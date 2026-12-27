"""Tests for the shared repository tools: standard-library unittest, no GPU and no network.

The forbidden values are assembled here at run time: a test file that spells them out would
itself stop the tree from being published.

run: python -m unittest discover -s scripts/tests
"""
from __future__ import annotations

import re
import sys
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_links  # noqa: E402  (sibling scripts, not a package)
import publish_check  # noqa: E402
import repo_check  # noqa: E402

BACKSLASH = chr(92)
SOMEONE = "some" + "one"
OTHER_HOME = "/ho" + "me/" + SOMEONE + "/models"
OTHER_PROFILE = "C:" + BACKSLASH + "Users" + BACKSLASH + SOMEONE + BACKSLASH + "x"
OTHER_TAILSCALE = "100." + "64." + "7.9:41641"
CREDENTIAL_URL = "https://user:secret" + "pw@example.invalid/x.git"


def hits(text: str, path: str = "docs/x.md") -> list[str]:
    """Names of the rules a file with this content trips."""
    problems, _, _ = publish_check.scan([(path, text.encode("utf-8"))])
    return [re.match(r"\[(.+?)\]", problem).group(1) for problem in problems]


class PublishRules(unittest.TestCase):
    def test_masked_values_pass(self):
        for text in (f"C:{BACKSLASH}Users{BACKSLASH}realmagnum{BACKSLASH}x", "C:/Users/realmagnum/x",
                     "/home/realmagnum/models", "node 100.64.0.0/10",
                     "https://github.com/Realmagnum/benchmark-models"):
            with self.subTest(text=text):
                self.assertEqual(hits(text), [])

    def test_unmasked_values_are_flagged(self):
        self.assertIn("windows-profile-path", hits(OTHER_PROFILE))
        self.assertIn("windows-profile-path", hits(OTHER_PROFILE.replace(BACKSLASH, "/")))
        self.assertIn("home-directory", hits(OTHER_HOME))
        self.assertIn("tailscale-address", hits("peer " + OTHER_TAILSCALE))
        self.assertIn("tailscale-address", hits("100." + "64.0.1"))

    def test_tokens_are_flagged(self):
        for text in ("ghp_" + "a" * 30, "sk-" + "b" * 30, "Bearer " + "c" * 30,
                     "api_key = " + chr(34) + "d" * 20 + chr(34), CREDENTIAL_URL, "AKIA" + "A" * 16):
            with self.subTest(text=text[:12]):
                self.assertTrue(hits(text), text[:12])

    def test_corpus_is_checked_for_tokens_only(self):
        self.assertEqual(hits(OTHER_HOME, "corpus/book.txt"), [])
        self.assertTrue(hits("sk-" + "b" * 30, "corpus/book.txt"))

    def test_binary_files_are_skipped(self):
        self.assertEqual(publish_check.scan([("a.bin", b"\0" * 10 + b"sk-" + b"a" * 30)]), ([], 0, 1))

    def test_report_never_shows_the_value(self):
        problems, scanned, _ = publish_check.scan([("docs/a.md", ("path " + OTHER_PROFILE).encode())])
        self.assertEqual((len(problems), scanned), (1, 1))
        self.assertIn("[windows-profile-path] docs/a.md:1", problems[0])
        self.assertNotIn(SOMEONE, problems[0])

    def test_report_hides_a_second_value_in_the_same_context(self):
        token = "ghp_" + "a" * 30
        text = OTHER_PROFILE + " and token " + token
        problems, _, _ = publish_check.scan([("docs/a.md", text.encode("utf-8"))])
        self.assertEqual(len(problems), 2)
        for problem in problems:
            self.assertNotIn(SOMEONE, problem)
            self.assertNotIn(token, problem)

    def test_public_target(self):
        self.assertTrue(publish_check.is_public_target("github", "anything"))
        self.assertTrue(publish_check.is_public_target("x", "git@GitHub.com:Realmagnum/benchmark-models.git"))
        self.assertFalse(publish_check.is_public_target("origin", "https://example.invalid/a.git"))

    def test_pre_push_records(self):
        zero = publish_check.ZERO
        update = "refs/heads/main " + "a" * 40 + " refs/heads/main " + zero
        second = "main~1 " + "b" * 40 + " refs/heads/x " + "c" * 40
        deletion = "(delete) " + zero + " refs/heads/main " + "d" * 40
        self.assertEqual(publish_check.parse_updates("\n".join([update, second, deletion]) + "\n"), [
            ("a" * 40, "refs/heads/main", zero), ("b" * 40, "refs/heads/x", "c" * 40),
            (zero, "refs/heads/main", "d" * 40)])
        self.assertEqual(publish_check.parse_updates(update + "\0"), [("a" * 40, "refs/heads/main", zero)])
        self.assertEqual(publish_check.parse_updates(""), [])
        self.assertIsNone(publish_check.parse_updates("garbage"))


class Links(unittest.TestCase):
    def test_resolve(self):
        self.assertEqual(check_links.resolve("../../scripts/a.py", "docs/RESULTS/r.md"), ("scripts/a.py", False))
        self.assertEqual(check_links.resolve("x.md", "README.md"), ("x.md", False))
        self.assertEqual(check_links.resolve("../x.md", "README.md"), (None, True))

    def test_link_target(self):
        self.assertEqual(check_links.link_target("<a b.md#anchor>"), "a b.md")
        self.assertEqual(check_links.link_target("a.md#x"), "a.md")
        self.assertEqual(check_links.link_target('a.md "title"'), "a.md")
        self.assertEqual(check_links.link_target("#only-anchor"), "")
        self.assertEqual(check_links.link_target("a%20b.md"), "a b.md")

    def test_repository_links_resolve(self):
        broken, checked, _ = check_links.check()
        self.assertEqual(broken, [])
        self.assertGreater(checked, 100)


class RepositoryRules(unittest.TestCase):
    def test_raw_artifact_pattern(self):
        for name in ("scripts/a.log", "scripts/x.json", "scripts/x.jsonl", "downloads/a.log"):
            self.assertIsNotNone(repo_check.RAW_ARTIFACT.match(name), name)
        for name in ("scripts/mirai_x/manifest.json", "scripts/test_image.png", "scripts/a.py",
                     "downloads/a.txt", "docs/a.json"):
            self.assertIsNone(repo_check.RAW_ARTIFACT.match(name), name)

    def test_manifests_parse_without_duplicate_keys(self):
        self.assertEqual(repo_check.yaml_problems(), [])

    def test_hooks_launcher_path(self):
        # git ends its output with a newline; a path that keeps it never exists
        elsewhere = repo_check.ROOT / "elsewhere"
        cases = ((".git\n", repo_check.ROOT / ".git" / "hooks" / "pre-push"),
                 (f"{elsewhere}\n", elsewhere / "hooks" / "pre-push"))
        for answer, expected in cases:
            with self.subTest(answer=answer), unittest.mock.patch.object(repo_check, "git", return_value=answer):
                self.assertEqual(repo_check.hooks_launcher(), expected)


if __name__ == "__main__":
    unittest.main()
