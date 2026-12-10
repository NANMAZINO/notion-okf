"""Contract, invariant, and property tests for skills/notion-okf/scripts/build_bundle.py."""

from __future__ import annotations

import importlib.util
import json
import random
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "skills" / "notion-okf" / "scripts" / "build_bundle.py"

spec = importlib.util.spec_from_file_location("build_bundle", SCRIPT_PATH)
assert spec and spec.loader
bb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bb)

EDGE_STRINGS = [
    "", " ", "  lead", "trail  ", "-", "?", "- item", "? key", "---", "...",
    "true", "False", "NULL", "yes", "no", "on", "off", "~",
    "0", "0.3", "-12.5", "1e5", "0x10", "0o77", ".inf", "-.inf", ".nan",
    r"C:\new", r"a\\n", 'say "hi"', "it's", "a: b", "a # b", "[a, b]", "{k: v}",
    "line1\nline2", "cr\rhere", "tab\there", "한국어: 테스트 (설명)",
]


class PropertyAndInvariantTests(unittest.TestCase):
    def test_yaml_scalar_and_frontmatter_roundtrip_property(self) -> None:
        rng = random.Random(42)
        alphabet = 'abcXYZ0123 -?:,#[]{}&*!|>\'"%@`\\\n\r\t한글'
        samples = list(EDGE_STRINGS) + [
            "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 32)))
            for _ in range(250)
        ]
        for s in samples:
            encoded = bb.yaml_scalar(s)
            self.assertNotIn("\n", encoded, f"Unescaped LF in {encoded!r}")
            self.assertNotIn("\r", encoded, f"Unescaped CR in {encoded!r}")
            self.assertEqual(bb._unquote_yaml(encoded), s, f"Scalar round-trip failed for {s!r}")

        # Full frontmatter dump -> parse round-trip on non-empty values
        for s in [x for x in samples[:80] if x]:
            fm = {"type": "concept", "title": s, "tags": [s, "ok"], "meta": {"note": s}}
            parsed, body, err = bb.parse_frontmatter(bb.dump_frontmatter(fm) + "\n\n# Body\n")
            self.assertIsNone(err, f"Frontmatter parse failed for {s!r}: {err}")
            assert parsed is not None
            self.assertEqual(parsed["title"], s)
            self.assertEqual(parsed["tags"], [s, "ok"])
            self.assertEqual(parsed["meta"]["note"], s)
            self.assertEqual(body, "# Body\n")

    def test_slugify_and_normalize_ref_invariants(self) -> None:
        rng = random.Random(7)
        alphabet = "abcABC0123 -_./!@#한글\t\n"
        for raw in ["", "---", "한글만", "Auth Policy: v2.0", "  a---b  "] + [
            "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
            for _ in range(150)
        ]:
            slug = bb.slugify(raw)
            self.assertRegex(slug, bb.SLUG_RE)
            self.assertEqual(bb.slugify(slug), slug)  # idempotent

        for variant in ("foo-bar", "./foo-bar.md", "concepts/foo-bar", "./concepts/foo-bar.md", " foo-bar.md "):
            slug, cid = bb.normalize_concept_ref(variant)
            self.assertEqual((slug, cid), ("foo-bar", "concepts/foo-bar"))
            self.assertEqual(bb.normalize_concept_ref(cid), (slug, cid))

    def test_notion_link_extraction_and_host_boundary(self) -> None:
        uid = "11111111222222223333333344444444"
        dashed = "11111111-2222-2222-3333-333344444444"
        self.assertEqual(bb.extract_notion_page_id(f"https://www.notion.so/ws/Title-{uid}?v=1#top"), uid)
        self.assertEqual(bb.extract_notion_page_id(f"https://app.notion.com/p/{dashed}?pvs=4"), uid)
        self.assertIsNone(bb.extract_notion_page_id(f"https://www.notion.so/ws/{uid}abcd"))

        body = (
            f"OK [A](https://app.notion.com/p/{dashed}?pvs=4) "
            f"Evil [B](https://evil.com/notion.so/{uid}) "
            f"Ext [C](https://example.com/{uid})"
        )
        rewritten = bb.rewrite_notion_links(body, {uid: "target-doc"})
        self.assertIn("[A](./target-doc.md)", rewritten)
        self.assertIn(f"[B](https://evil.com/notion.so/{uid})", rewritten)
        self.assertIn(f"[C](https://example.com/{uid})", rewritten)

    def test_build_and_validate_randomized_roundtrip(self) -> None:
        rng = random.Random(123)
        types = ["concept", "decision", "runbook", "reference", "metric", "glossary"]
        statuses = ["stable", "draft", "deprecated", "   ", None]
        n = 40
        concepts = []
        for i in range(n):
            nxt = (i + 1) % n
            uid = f"{i:032x}"
            nxt_uid = f"{nxt:032x}"
            concepts.append({
                "slug": f"item-{i:02d}",
                "title": f"Item {i}: {rng.choice(['C:\\new', '한글', '0.3', '- dash'])}",
                "type": types[i % len(types)],
                "status": statuses[i % len(statuses)],
                "description": f"Summary for item {i}: covers key rule.",
                "tags": ["core", "보안"] if i % 2 == 0 else "core, ops",
                "related": [f"https://www.notion.so/ws/{nxt_uid}", f"./item-{nxt:02d}.md", f"concepts/item-{(i + 2) % n:02d}"],
                "notion_url": f"https://www.notion.so/ws/Page-{uid}",
                "body": f"# Item {i}\n\nSee [Next](https://app.notion.com/p/{nxt_uid}?pvs=4)." if i % 2 == 0 else "",
                "extra": {"owner": "platform"},
            })

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bundle"
            summary = bb.build_bundle({"title": "Prop Bundle", "description": "테스트: 설명", "concepts": concepts}, out)
            expected_dep = sum(1 for i in range(n) if statuses[i % len(statuses)] == "deprecated")
            self.assertEqual(summary["concept_count"], n)
            self.assertEqual(summary["deprecated_count"], expected_dep)
            self.assertEqual(summary["active_count"], n - expected_dep)

            errors, warnings = bb.validate_bundle(out)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

            # Verify deduplicated related links, Notion link rewrite, and default status for whitespace
            md0 = (out / "concepts" / "item-00.md").read_text(encoding="utf-8")
            fm0, _, err0 = bb.parse_frontmatter(md0)
            self.assertIsNone(err0)
            assert fm0 is not None
            self.assertEqual(fm0["related"], ["concepts/item-01", "concepts/item-02"])
            self.assertIn("[Next](./item-01.md)", md0)
            self.assertNotIn("](./item-01.md)\n", md0.split("## Related")[-1])

            md3 = (out / "concepts" / "item-03.md").read_text(encoding="utf-8")
            fm3, _, _ = bb.parse_frontmatter(md3)
            assert fm3 is not None
            self.assertEqual(fm3["status"], "stable")

            index_md = (out / "index.md").read_text(encoding="utf-8")
            self.assertIn('okf_version: "0.3"', index_md)
            self.assertIn("## Deprecated", index_md)


class ContractAndCliTests(unittest.TestCase):
    def test_build_rejects_missing_type_and_duplicate_slugs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                bb.build_bundle([{"slug": "no-type", "title": "No Type"}], Path(tmp) / "a")
            with self.assertRaises(ValueError):
                bb.build_bundle(
                    [
                        {"title": "Auth Policy", "type": "concept"},
                        {"slug": "auth-policy", "title": "Auth Policy 2", "type": "concept"},
                    ],
                    Path(tmp) / "b",
                )

    def test_validate_catches_schema_broken_links_traversal_and_unresolved_related(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "secret.md"
            outside.write_text("# Outside\n", encoding="utf-8")
            bundle = Path(tmp) / "bad"
            (bundle / "concepts").mkdir(parents=True)
            (bundle / "index.md").write_text("---\nokf_version: 0.3\n---\n\n# Bad\n", encoding="utf-8")
            (bundle / "concepts" / "bad-doc.md").write_text(
                "---\ntitle: Oops\nrelated:\n  - concepts/missing-rel\n---\n\n"
                "See [Ghost](./ghost.md) and [Escape](../../secret.md).\n",
                encoding="utf-8",
            )
            errors, warnings = bb.validate_bundle(bundle)
            self.assertTrue(any("missing required non-empty 'type'" in e for e in errors))
            self.assertTrue(any("unresolved related concept 'concepts/missing-rel'" in w for w in warnings))
            self.assertTrue(any("broken relative link './ghost.md'" in w for w in warnings))
            self.assertTrue(any("broken relative link '../../secret.md'" in w for w in warnings))

    def test_sample_bundle_and_cli_strict_validation(self) -> None:
        sample_dir = ROOT / "examples" / "sample-bundle"
        self.assertEqual(bb.validate_bundle(sample_dir), ([], []))
        self.assertEqual(bb.main(["validate", "--strict", str(sample_dir)]), 0)

        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "export.json"
            out = Path(tmp) / "out"
            inp.write_text(
                json.dumps([{"slug": "demo", "title": "Demo", "type": "concept", "description": "Desc."}]),
                encoding="utf-8",
            )
            self.assertEqual(bb.main(["build", "--input", str(inp), "--output", str(out), "--title", "CLI"]), 0)
            self.assertEqual(bb.main(["validate", "--strict", str(out)]), 0)


if __name__ == "__main__":
    unittest.main()
