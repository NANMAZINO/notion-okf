#!/usr/bin/env python3
"""Build and validate Open Knowledge Format (OKF v0.3) bundles exported from Notion."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

OKF_VERSION = "0.3"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
YAML_UNSAFE_RE = re.compile(r"[:#\[\]{}&*!|>'\"%@`]|^\s|\s$|^[-?]\s")
YAML_NUMERIC_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
NOTION_ID_RE = re.compile(
    r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?:$|[/?#])"
)
YAML_RESERVED = {"true", "false", "null", "yes", "no", "on", "off", "~"}


def slugify(text: str) -> str:
    """Convert arbitrary text into a lowercase kebab-case slug."""
    s = text.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s or "untitled"


def normalize_concept_ref(ref: str) -> tuple[str, str]:
    """Return (slug, concept_id) for a bare slug or 'concepts/<slug>' reference."""
    cleaned = ref.strip().removesuffix(".md")
    if cleaned.startswith("concepts/"):
        slug = cleaned.removeprefix("concepts/")
    else:
        slug = cleaned
    return slug, f"concepts/{slug}"


def yaml_scalar(value: Any) -> str:
    """Serialize a scalar value as valid YAML 1.2 without escaping Unicode."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if (
        not text
        or text.lower() in YAML_RESERVED
        or "\n" in text
        or YAML_NUMERIC_RE.match(text)
        or YAML_UNSAFE_RE.search(text)
    ):
        escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'
    return text


def dump_frontmatter(data: dict[str, Any]) -> str:
    """Serialize a flat/list/1-level-dict mapping to a YAML 1.2 frontmatter block."""
    lines = ["---"]
    for key, value in data.items():
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, list):
            lines.append(f"{key}:")
            for item in value:
                lines.append(f"  - {yaml_scalar(item)}")
        elif isinstance(value, dict):
            non_empty = {k: v for k, v in value.items() if v is not None and v != ""}
            if not non_empty:
                continue
            lines.append(f"{key}:")
            for k, v in non_empty.items():
                lines.append(f"  {k}: {yaml_scalar(v)}")
        else:
            lines.append(f"{key}: {yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines)


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    """Parse leading YAML frontmatter from Markdown.

    Returns (frontmatter_dict, body, error_message).
    """
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return None, text, "Missing leading YAML frontmatter delimiter '---'"

    lines = text.splitlines()
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return None, text, "Unclosed YAML frontmatter (missing closing '---')"

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")

    result: dict[str, Any] = {}
    current_key: str | None = None
    current_container: Any = None

    for line_no, raw in enumerate(fm_lines, start=2):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if raw.startswith("  - ") or raw.startswith("- "):
            if current_key is None:
                return None, body, f"Line {line_no}: list item without parent key"
            if not isinstance(current_container, list):
                current_container = []
                result[current_key] = current_container
            item_val = stripped[2:].strip()
            current_container.append(_unquote_yaml(item_val))
            continue

        if raw.startswith("  ") and ":" in stripped:
            if current_key is None:
                return None, body, f"Line {line_no}: nested mapping without parent key"
            if not isinstance(current_container, dict):
                current_container = {}
                result[current_key] = current_container
            sub_k, sub_v = stripped.split(":", 1)
            current_container[sub_k.strip()] = _unquote_yaml(sub_v.strip())
            continue

        if ":" not in raw:
            return None, body, f"Line {line_no}: expected 'key: value' pair"

        key, val = raw.split(":", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            return None, body, f"Line {line_no}: empty frontmatter key"

        current_key = key
        if val == "":
            current_container = None
            result[key] = None
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            items = [_unquote_yaml(p.strip()) for p in inner.split(",") if p.strip()]
            result[key] = items
            current_container = items
        else:
            result[key] = _unquote_yaml(val)
            current_container = None

    return result, body, None


def _unquote_yaml(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        inner = value[1:-1]
        return inner.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
    if len(value) >= 2 and value[0] == "'" and value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def parse_list_field(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        return [part.strip() for part in raw.split(",") if part.strip()]
    return [str(raw).strip()]


def extract_notion_page_id(url: str) -> str | None:
    """Extract normalized 32-char lowercase hex Notion page ID from a URL."""
    base = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    match = NOTION_ID_RE.search(base)
    if not match:
        return None
    return match.group(1).replace("-", "").lower()


def rewrite_notion_links(body: str, id_to_slug: dict[str, str]) -> str:
    """Replace internal Notion page URLs with relative ./<slug>.md links by page ID."""
    if not id_to_slug:
        return body

    def repl(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        if "notion.so" not in target and "notion.site" not in target and "notion.com" not in target:
            return match.group(0)
        page_id = extract_notion_page_id(target)
        if page_id and page_id in id_to_slug:
            return f"[{label}](./{id_to_slug[page_id]}.md)"
        return match.group(0)

    return MD_LINK_RE.sub(repl, body)


def build_bundle(
    payload: dict[str, Any] | list[dict[str, Any]],
    output_dir: Path,
    title_override: str | None = None,
    description_override: str | None = None,
) -> dict[str, Any]:
    """Generate an OKF v0.3 bundle directory from an exported Notion JSON payload."""
    if isinstance(payload, list):
        bundle_title = title_override or "Knowledge Bundle"
        bundle_desc = description_override or "Exported from a Notion OKF database."
        notion_db_url = None
        raw_concepts = payload
    else:
        bundle_title = title_override or payload.get("title") or "Knowledge Bundle"
        bundle_desc = (
            description_override
            or payload.get("description")
            or "Exported from a Notion OKF database."
        )
        notion_db_url = payload.get("notion_database_url")
        raw_concepts = payload.get("concepts", [])

    if not isinstance(raw_concepts, list):
        raise ValueError("'concepts' must be a list of concept objects")

    normalized: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    id_to_slug: dict[str, str] = {}

    for idx, item in enumerate(raw_concepts):
        if not isinstance(item, dict):
            raise ValueError(f"Concept at index {idx} must be a JSON object")

        title = str(item.get("title") or item.get("name") or "").strip()
        raw_slug = str(item.get("slug") or "").strip()
        slug = raw_slug if raw_slug else slugify(title)
        if not SLUG_RE.match(slug):
            slug = slugify(slug)
        if slug in seen_slugs:
            raise ValueError(f"Duplicate slug detected: '{slug}'")
        seen_slugs.add(slug)

        concept_type = str(item.get("type") or "").strip()
        if not concept_type:
            raise ValueError(f"Concept '{slug}' is missing required non-empty 'type'")

        notion_url = str(item.get("notion_url") or item.get("url") or "").strip()
        if notion_url:
            page_id = extract_notion_page_id(notion_url)
            if page_id:
                id_to_slug[page_id] = slug

        normalized.append(
            {
                "slug": slug,
                "title": title or slug,
                "type": concept_type,
                "status": str(item.get("status") or "stable").strip().lower(),
                "description": str(item.get("description") or "").strip(),
                "tags": parse_list_field(item.get("tags")),
                "resource": str(item.get("resource") or "").strip(),
                "sources": parse_list_field(item.get("sources")),
                "related": parse_list_field(item.get("related")),
                "stale_after": str(item.get("stale_after") or "").strip(),
                "updated_at": str(item.get("updated_at") or "").strip(),
                "notion_url": notion_url,
                "body": str(item.get("body") or "").strip(),
                "extra": item.get("extra") if isinstance(item.get("extra"), dict) else {},
            }
        )

    slug_to_title = {c["slug"]: c["title"] for c in normalized}

    concepts_dir = output_dir / "concepts"
    concepts_dir.mkdir(parents=True, exist_ok=True)

    for concept in normalized:
        related_pairs = [normalize_concept_ref(r) for r in concept["related"]]
        related_ids = [cid for _, cid in related_pairs]

        fm: dict[str, Any] = {
            "type": concept["type"],
            "title": concept["title"],
            "description": concept["description"],
            "status": concept["status"],
            "tags": concept["tags"],
            "resource": concept["resource"],
            "sources": concept["sources"],
            "related": related_ids,
            "stale_after": concept["stale_after"],
            "updated_at": concept["updated_at"],
            "notion_url": concept["notion_url"],
        }
        for extra_k, extra_v in concept["extra"].items():
            if extra_k not in fm:
                fm[extra_k] = extra_v

        body = rewrite_notion_links(concept["body"], id_to_slug)
        if not body:
            body = f"# {concept['title']}\n\n{concept['description']}".strip()

        missing_related_links = [
            (r_slug, slug_to_title.get(r_slug, r_slug))
            for r_slug, _ in related_pairs
            if f"./{r_slug}.md" not in body and f"concepts/{r_slug}.md" not in body
        ]
        if missing_related_links:
            rel_lines = ["", "## Related", ""]
            for r_slug, r_title in missing_related_links:
                rel_lines.append(f"- [{r_title}](./{r_slug}.md)")
            body = body.rstrip() + "\n" + "\n".join(rel_lines)

        content = dump_frontmatter(fm) + "\n\n" + body.rstrip() + "\n"
        (concepts_dir / f"{concept['slug']}.md").write_text(content, encoding="utf-8")

    # Generate root index.md
    index_fm: dict[str, Any] = {
        "okf_version": OKF_VERSION,
        "title": bundle_title,
        "description": bundle_desc,
        "notion_database_url": notion_db_url,
    }
    active_by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    deprecated: list[dict[str, Any]] = []

    for concept in sorted(normalized, key=lambda c: (c["type"], c["slug"])):
        if concept["status"] == "deprecated":
            deprecated.append(concept)
        else:
            active_by_type[concept["type"]].append(concept)

    index_lines = [
        dump_frontmatter(index_fm),
        "",
        f"# {bundle_title}",
        "",
        bundle_desc,
        "",
    ]

    for ctype in sorted(active_by_type.keys()):
        index_lines.append(f"## {ctype}")
        index_lines.append("")
        for c in active_by_type[ctype]:
            status_suffix = " *(draft)*" if c["status"] == "draft" else ""
            desc_part = f" — {c['description']}" if c["description"] else ""
            index_lines.append(
                f"- [{c['title']}](./concepts/{c['slug']}.md){status_suffix}{desc_part}"
            )
        index_lines.append("")

    if deprecated:
        index_lines.append("## Deprecated")
        index_lines.append("")
        for c in deprecated:
            desc_part = f" — {c['description']}" if c["description"] else ""
            index_lines.append(f"- [{c['title']}](./concepts/{c['slug']}.md){desc_part}")
        index_lines.append("")

    (output_dir / "index.md").write_text("\n".join(index_lines), encoding="utf-8")

    return {
        "output_dir": str(output_dir),
        "concept_count": len(normalized),
        "active_count": len(normalized) - len(deprecated),
        "deprecated_count": len(deprecated),
    }


def validate_bundle(bundle_dir: Path) -> tuple[list[str], list[str]]:
    """Validate an OKF v0.3 bundle directory. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    if not bundle_dir.is_dir():
        return [f"Bundle directory does not exist: {bundle_dir}"], warnings

    index_path = bundle_dir / "index.md"
    if not index_path.is_file():
        warnings.append("Missing root index.md (recommended OKF entry point)")
    else:
        idx_fm, _, idx_err = parse_frontmatter(index_path.read_text(encoding="utf-8"))
        if idx_err:
            warnings.append(f"index.md frontmatter issue: {idx_err}")
        elif idx_fm and not idx_fm.get("okf_version"):
            warnings.append("index.md frontmatter is missing 'okf_version'")

    concept_files = sorted(
        p
        for p in bundle_dir.rglob("*.md")
        if p.name.lower() not in {"index.md", "readme.md"}
    )
    if not concept_files:
        errors.append("No concept Markdown files found in bundle")
        return errors, warnings

    seen_ids: set[str] = set()
    for path in concept_files:
        rel = path.relative_to(bundle_dir).as_posix()
        concept_id = rel.removesuffix(".md")
        if concept_id in seen_ids:
            errors.append(f"Duplicate concept ID: {concept_id}")
        seen_ids.add(concept_id)

        slug = path.stem
        if not SLUG_RE.match(slug):
            warnings.append(f"{rel}: filename stem '{slug}' is not lowercase kebab-case")

        text = path.read_text(encoding="utf-8")
        fm, body, err = parse_frontmatter(text)
        if err or fm is None:
            errors.append(f"{rel}: {err}")
            continue

        ctype = fm.get("type")
        if not isinstance(ctype, str) or not ctype.strip():
            errors.append(f"{rel}: missing required non-empty 'type' field")

        if not fm.get("description"):
            warnings.append(f"{rel}: missing 'description' (reduces index-only scan efficiency)")

        for _, target in MD_LINK_RE.findall(body):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path_str = target.split("#", 1)[0].split("?", 1)[0]
            if not target_path_str.endswith(".md"):
                continue
            resolved = (path.parent / target_path_str).resolve()
            if not resolved.is_file():
                warnings.append(f"{rel}: broken relative link '{target}'")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and validate OKF v0.3 bundles exported from Notion."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Build an OKF bundle from exported JSON")
    p_build.add_argument("--input", required=True, type=Path, help="Input JSON file path")
    p_build.add_argument("--output", required=True, type=Path, help="Output bundle directory")
    p_build.add_argument("--title", default=None, help="Override bundle title")
    p_build.add_argument("--description", default=None, help="Override bundle description")

    p_val = sub.add_parser("validate", help="Validate an OKF bundle directory")
    p_val.add_argument("bundle_dir", type=Path, help="Path to OKF bundle directory")
    p_val.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors (non-zero exit code)",
    )

    args = parser.parse_args(argv)

    if args.command == "build":
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        summary = build_bundle(
            payload,
            args.output,
            title_override=args.title,
            description_override=args.description,
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    if args.command == "validate":
        errors, warnings = validate_bundle(args.bundle_dir)
        for w in warnings:
            print(f"WARN: {w}")
        for e in errors:
            print(f"ERROR: {e}")
        if errors or (args.strict and warnings):
            return 1
        print(f"OK: {args.bundle_dir} passed OKF v0.3 validation")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
