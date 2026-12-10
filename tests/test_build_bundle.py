"""Unit tests for skills/notion-okf/scripts/build_bundle.py."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "skills" / "notion-okf" / "scripts" / "build_bundle.py"

spec = importlib.util.spec_from_file_location("build_bundle", SCRIPT_PATH)
assert spec and spec.loader
bb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bb)


class BuildBundleTests(unittest.TestCase):
    def test_build_and_validate_roundtrip(self) -> None:
        payload = {
            "title": "Test Knowledge Bundle",
            "description": "Bundle with Korean text: 테스트 설명",
            "concepts": [
                {
                    "slug": "auth-policy",
                    "title": "Auth Policy: Tokens",
                    "type": "concept",
                    "status": "stable",
                    "description": "Short-lived token rotation policy.",
                    "tags": ["auth", "보안"],
                    "related": ["token-revocation"],
                    "notion_url": "https://www.notion.so/workspace/Title-11111111111111111111111111111111",
                    "body": "# Auth Policy\n\nSee [Revocation](https://app.notion.com/p/22222222-2222-2222-2222-222222222222?pvs=4).",
                },
                {
                    "slug": "token-revocation",
                    "title": "Token Revocation",
                    "type": "runbook",
                    "status": "stable",
                    "description": "How to revoke compromised refresh tokens.",
                    "related": ["auth-policy"],
                    "notion_url": "https://www.notion.so/workspace/22222222222222222222222222222222",
                    "body": "# Token Revocation\n\nInvalidate sessions immediately.",
                },
                {
                    "slug": "legacy-oauth",
                    "title": "Legacy OAuth Flow",
                    "type": "concept",
                    "status": "deprecated",
                    "description": "Replaced by auth-policy.",
                    "body": "# Legacy OAuth Flow\n\nDo not use.",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bundle"
            summary = bb.build_bundle(payload, out)
            self.assertEqual(summary["concept_count"], 3)
            self.assertEqual(summary["active_count"], 2)
            self.assertEqual(summary["deprecated_count"], 1)

            # Notion link in auth-policy body should be rewritten to relative link
            auth_md = (out / "concepts" / "auth-policy.md").read_text(encoding="utf-8")
            self.assertIn("[Revocation](./token-revocation.md)", auth_md)
            self.assertNotIn("## Related", auth_md)

            # token-revocation had no inline link to auth-policy, so ## Related is appended
            rev_md = (out / "concepts" / "token-revocation.md").read_text(encoding="utf-8")
            self.assertIn("## Related", rev_md)
            self.assertIn("[Auth Policy: Tokens](./auth-policy.md)", rev_md)

            # index.md separates active and deprecated and quotes string version
            index_md = (out / "index.md").read_text(encoding="utf-8")
            self.assertIn('okf_version: "0.3"', index_md)
            self.assertIn("## Deprecated", index_md)

            errors, warnings = bb.validate_bundle(out)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_missing_type_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                bb.build_bundle(
                    {"concepts": [{"slug": "no-type", "title": "No Type"}]},
                    Path(tmp) / "out",
                )

    def test_duplicate_slug_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                bb.build_bundle(
                    {
                        "concepts": [
                            {"slug": "dup", "title": "One", "type": "concept"},
                            {"slug": "dup", "title": "Two", "type": "concept"},
                        ]
                    },
                    Path(tmp) / "out",
                )

    def test_validate_catches_errors_and_broken_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "bad"
            (bundle / "concepts").mkdir(parents=True)
            (bundle / "index.md").write_text("---\nokf_version: 0.3\n---\n\n# Bad\n", encoding="utf-8")
            (bundle / "concepts" / "missing-type.md").write_text(
                "---\ntitle: Oops\n---\n\nSee [Ghost](./ghost.md).\n",
                encoding="utf-8",
            )
            errors, warnings = bb.validate_bundle(bundle)
            self.assertTrue(any("missing required non-empty 'type'" in e for e in errors))
            self.assertTrue(any("broken relative link" in w for w in warnings))

    def test_sample_bundle_passes_strict_validation(self) -> None:
        sample_dir = ROOT / "examples" / "sample-bundle"
        errors, warnings = bb.validate_bundle(sample_dir)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
