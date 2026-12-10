#!/usr/bin/env python3
"""Build and validate Open Knowledge Format (OKF v0.3) bundles exported from Notion."""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

OKF_VERSION = "0.3"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
MD_REL_MD_RE = re.compile(r"\]\((?!https?://|mailto:|#)([^)#?]+\.md)(?:[#?][^)]*)?\)")
FM_CLOSE_RE = re.compile(r"(?m)^[ \t]*---[ \t]*\r?$")
YAML_UNSAFE_RE = re.compile(
    r"[:#\[\]{}&*!|>'\"%@`,\x00-\x1f\x7f]|^\s|\s$|^[-?](?:\s|$)|^(?:---|\.\.\.)(?:\s|$)"
)
YAML_NUMERIC_RE = re.compile(
    r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$|^0[xX][0-9a-fA-F]+$|^0[oO][0-7]+$|^[+-]?\.(?:inf|nan)$",
    re.IGNORECASE,
)
NOTION_ID_RE = re.compile(
    r"(?:^|[/-])([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?:$|[/?#])"
)
NOTION_HOST_RE = re.compile(r"^https?://(?:[^/]+\.)?notion\.(?:so|site|com)/", re.IGNORECASE)
YAML_RESERVED = frozenset({"true", "false", "null", "yes", "no", "on", "off", "~"})
IO_WORKERS = min(16, (os.cpu_count() or 4) * 2)


def slugify(text: str) -> str:
    return SLUG_CLEAN_RE.sub("-", text.strip().lower()).strip("-") or "untitled"


def normalize_concept_ref(ref: str) -> tuple[str, str]:
    slug = ref.strip().removeprefix("./").removesuffix(".md").removeprefix("concepts/")
    return slug, f"concepts/{slug}"


def yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if not text or text.lower() in YAML_RESERVED or YAML_NUMERIC_RE.match(text) or YAML_UNSAFE_RE.search(text):
        return json.dumps(text, ensure_ascii=False)
    return text


def _unquote_yaml(value: str) -> str:
    if len(value) >= 2:
        if value[0] == '"' and value[-1] == '"':
            try:
                out = json.loads(value)
                if isinstance(out, str):
                    return out
            except json.JSONDecodeError:
                return value[1:-1]
        elif value[0] == "'" and value[-1] == "'":
            return value[1:-1].replace("''", "'")
    return value


def dump_frontmatter(data: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in data.items():
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines.extend(f"  - {yaml_scalar(item)}" for item in value)
        elif isinstance(value, dict):
            items = [(k, v) for k, v in value.items() if v is not None and v != ""]
            if items:
                lines.append(f"{key}:")
                lines.extend(f"  {k}: {yaml_scalar(v)}" for k, v in items)
        else:
            lines.append(f"{key}: {yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines)


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str, str | None]:
    if text.startswith("---\n"):
        pos = 4
    elif text.startswith("---\r\n"):
        pos = 5
    else:
        return None, text, "Missing leading YAML frontmatter delimiter '---'"

    close = FM_CLOSE_RE.search(text, pos)
    if not close:
        return None, text, "Unclosed YAML frontmatter (missing closing '---')"

    body = text[close.end() :].lstrip("\r\n")
    result: dict[str, Any] = {}
    key: str | None = None
    container: Any = None

    for line_no, raw in enumerate(text[pos : close.start()].splitlines(), start=2):
        s = raw.strip()
        if not s or s[0] == "#":
            continue
        if raw.startswith(("  - ", "- ")):
            if key is None:
                return None, body, f"Line {line_no}: list item without parent key"
            if not isinstance(container, list):
                container = result[key] = []
            container.append(_unquote_yaml(s[2:].strip()))
        elif raw.startswith("  ") and ":" in s:
            if key is None:
                return None, body, f"Line {line_no}: nested mapping without parent key"
            if not isinstance(container, dict):
                container = result[key] = {}
            sk, sv = s.split(":", 1)
            container[sk.strip()] = _unquote_yaml(sv.strip())
        elif ":" not in raw:
            return None, body, f"Line {line_no}: expected 'key: value' pair"
        else:
            k, v = (p.strip() for p in raw.split(":", 1))
            if not k:
                return None, body, f"Line {line_no}: empty frontmatter key"
            key = k
            if not v:
                container = result[k] = None
            elif v[0] == "[" and v[-1] == "]":
                try:
                    parsed = json.loads(v)
                    items = [str(x) for x in parsed] if isinstance(parsed, list) else []
                except json.JSONDecodeError:
                    items = [_unquote_yaml(p.strip()) for p in v[1:-1].split(",") if p.strip()]
                container = result[k] = items
            else:
                result[k], container = _unquote_yaml(v), None

    return result, body, None


def parse_list_field(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [s for x in raw if (s := str(x).strip())]
    if isinstance(raw, str):
        return [s for part in raw.split(",") if (s := part.strip())]
    return [s] if (s := str(raw).strip()) else []


def extract_notion_page_id(url: str) -> str | None:
    m = NOTION_ID_RE.search(url.split("?", 1)[0].split("#", 1)[0].rstrip("/"))
    return m.group(1).replace("-", "").lower() if m else None


def rewrite_notion_links(body: str, id_to_slug: dict[str, str]) -> str:
    if not id_to_slug or "notion." not in body.lower():
        return body

    def repl(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        if NOTION_HOST_RE.match(target) and (pid := extract_notion_page_id(target)) in id_to_slug:
            return f"[{label}](./{id_to_slug[pid]}.md)"
        return match.group(0)

    return MD_LINK_RE.sub(repl, body)


def _io_map(fn: Any, items: list[Any]) -> list[Any]:
    if len(items) < 32:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=IO_WORKERS) as ex:
        return list(ex.map(fn, items))


def _write_utf8(item: tuple[str, str]) -> None:
    with open(item[0], "wb") as fh:
        fh.write(item[1].encode("utf-8"))


def _read_utf8(path: str) -> str:
    with open(path, "rb") as fh:
        return fh.read().decode("utf-8")


def build_bundle(
    payload: dict[str, Any] | list[dict[str, Any]],
    output_dir: Path,
    title_override: str | None = None,
    description_override: str | None = None,
) -> dict[str, Any]:
    """Generate an OKF v0.3 bundle directory from an exported Notion JSON payload."""
    meta = {} if isinstance(payload, list) else payload
    bundle_title = title_override or meta.get("title") or "Knowledge Bundle"
    bundle_desc = description_override or meta.get("description") or "Exported from a Notion OKF database."
    raw_concepts = payload if isinstance(payload, list) else meta.get("concepts", [])
    if not isinstance(raw_concepts, list):
        raise ValueError("'concepts' must be a list of concept objects")

    records: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    id_to_slug: dict[str, str] = {}

    for idx, item in enumerate(raw_concepts):
        if not isinstance(item, dict):
            raise ValueError(f"Concept at index {idx} must be a JSON object")
        title = str(item.get("title") or item.get("name") or "").strip()
        raw_slug = str(item.get("slug") or "").strip()
        slug = raw_slug if (raw_slug and SLUG_RE.match(raw_slug)) else slugify(raw_slug or title)
        if slug in seen_slugs:
            raise ValueError(f"Duplicate slug detected: '{slug}'")
        seen_slugs.add(slug)

        ctype = str(item.get("type") or "").strip()
        if not ctype:
            raise ValueError(f"Concept '{slug}' is missing required non-empty 'type'")

        notion_url = str(item.get("notion_url") or item.get("url") or "").strip()
        if notion_url and (pid := extract_notion_page_id(notion_url)):
            id_to_slug[pid] = slug

        records.append({
            "slug": slug,
            "fm": {
                "type": ctype,
                "title": title or slug,
                "description": str(item.get("description") or "").strip(),
                "status": str(item.get("status") or "").strip().lower() or "stable",
                "tags": parse_list_field(item.get("tags")),
                "resource": str(item.get("resource") or "").strip(),
                "sources": parse_list_field(item.get("sources")),
                "related": parse_list_field(item.get("related")),
                "stale_after": str(item.get("stale_after") or "").strip(),
                "updated_at": str(item.get("updated_at") or "").strip(),
                "notion_url": notion_url,
            },
            "body": str(item.get("body") or "").strip(),
            "extra": item.get("extra") if isinstance(item.get("extra"), dict) else {},
        })

    slug_to_title = {r["slug"]: r["fm"]["title"] for r in records}
    concepts_dir = output_dir / "concepts"
    concepts_dir.mkdir(parents=True, exist_ok=True)
    cdir = str(concepts_dir)
    writes: list[tuple[str, str]] = []

    for rec in records:
        fm = rec["fm"]
        rel_pairs: list[tuple[str, str]] = []
        seen_rel: set[str] = set()
        for r in fm["related"]:
            pid = extract_notion_page_id(r) if ("notion." in r.lower() or len(r) in (32, 36)) else None
            r_slug, r_id = (id_to_slug[pid], f"concepts/{id_to_slug[pid]}") if (pid and pid in id_to_slug) else normalize_concept_ref(r)
            if r_slug not in seen_rel:
                seen_rel.add(r_slug)
                rel_pairs.append((r_slug, r_id))
        fm["related"] = [cid for _, cid in rel_pairs]
        for k, v in rec["extra"].items():
            fm.setdefault(k, v)

        body = rewrite_notion_links(rec["body"], id_to_slug) or f"# {fm['title']}\n\n{fm['description']}".strip()
        missing = [(s, slug_to_title.get(s, s)) for s, _ in rel_pairs if f"./{s}.md" not in body and f"concepts/{s}.md" not in body]
        if missing:
            body = f"{body.rstrip()}\n\n## Related\n\n" + "\n".join(f"- [{t}](./{s}.md)" for s, t in missing)
        writes.append((os.path.join(cdir, f"{rec['slug']}.md"), f"{dump_frontmatter(fm)}\n\n{body.rstrip()}\n"))

    sections: dict[str, list[dict[str, Any]]] = defaultdict(list)
    deprecated: list[dict[str, Any]] = []
    for rec in sorted(records, key=lambda r: (r["fm"]["type"], r["slug"])):
        (deprecated if rec["fm"]["status"] == "deprecated" else sections[rec["fm"]["type"]]).append(rec)

    idx_lines = [
        dump_frontmatter({
            "okf_version": OKF_VERSION,
            "title": bundle_title,
            "description": bundle_desc,
            "notion_database_url": meta.get("notion_database_url"),
        }),
        "", f"# {bundle_title}", "", bundle_desc, "",
    ]
    ordered_sections = [(t, sections[t], True) for t in sorted(sections)] + ([("Deprecated", deprecated, False)] if deprecated else [])
    for heading, items, mark_draft in ordered_sections:
        idx_lines.extend([f"## {heading}", ""])
        for rec in items:
            fm = rec["fm"]
            draft = " *(draft)*" if (mark_draft and fm["status"] == "draft") else ""
            desc = f" — {fm['description']}" if fm["description"] else ""
            idx_lines.append(f"- [{fm['title']}](./concepts/{rec['slug']}.md){draft}{desc}")
        idx_lines.append("")
    writes.append((str(output_dir / "index.md"), "\n".join(idx_lines)))

    _io_map(_write_utf8, writes)
    return {
        "output_dir": str(output_dir),
        "concept_count": len(records),
        "active_count": len(records) - len(deprecated),
        "deprecated_count": len(deprecated),
    }


def validate_bundle(bundle_dir: Path) -> tuple[list[str], list[str]]:
    """Validate an OKF v0.3 bundle directory. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    if not bundle_dir.is_dir():
        return [f"Bundle directory does not exist: {bundle_dir}"], warnings

    root = str(bundle_dir)
    all_md: dict[str, str] = {}
    for dirpath, _, filenames in os.walk(root):
        rel_dir = "" if dirpath == root else os.path.relpath(dirpath, root).replace(os.sep, "/")
        for name in filenames:
            if name.endswith(".md"):
                all_md[f"{rel_dir}/{name}" if rel_dir else name] = os.path.join(dirpath, name)

    if "index.md" not in all_md:
        warnings.append("Missing root index.md (recommended OKF entry point)")
    else:
        idx_fm, _, idx_err = parse_frontmatter(_read_utf8(all_md["index.md"]))
        if idx_err:
            warnings.append(f"index.md frontmatter issue: {idx_err}")
        elif idx_fm and not idx_fm.get("okf_version"):
            warnings.append("index.md frontmatter is missing 'okf_version'")

    concept_rels = sorted(r for r in all_md if posixpath.basename(r).lower() not in {"index.md", "readme.md"})
    if not concept_rels:
        return ["No concept Markdown files found in bundle"], warnings

    for rel, text in zip(concept_rels, _io_map(_read_utf8, [all_md[r] for r in concept_rels])):
        slug = posixpath.basename(rel)[:-3]
        if not SLUG_RE.match(slug):
            warnings.append(f"{rel}: filename stem '{slug}' is not lowercase kebab-case")

        fm, body, err = parse_frontmatter(text)
        if err or fm is None:
            errors.append(f"{rel}: {err}")
            continue

        ctype = fm.get("type")
        if not isinstance(ctype, str) or not ctype.strip():
            errors.append(f"{rel}: missing required non-empty 'type' field")
        if not fm.get("description"):
            warnings.append(f"{rel}: missing 'description' (reduces index-only scan efficiency)")

        if isinstance(related := fm.get("related"), list):
            for entry in related:
                if isinstance(entry, str) and entry.startswith("concepts/") and f"{entry}.md" not in all_md:
                    warnings.append(f"{rel}: unresolved related concept '{entry}'")

        if ".md" in body:
            rel_dir = posixpath.dirname(rel)
            for target_path in MD_REL_MD_RE.findall(body):
                norm = posixpath.normpath(f"{rel_dir}/{target_path}" if rel_dir else target_path)
                if norm == ".." or norm.startswith("../") or norm not in all_md:
                    warnings.append(f"{rel}: broken relative link '{target_path}'")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and validate OKF v0.3 bundles exported from Notion.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Build an OKF bundle from exported JSON")
    p_build.add_argument("--input", required=True, type=Path, help="Input JSON file path")
    p_build.add_argument("--output", required=True, type=Path, help="Output bundle directory")
    p_build.add_argument("--title", default=None, help="Override bundle title")
    p_build.add_argument("--description", default=None, help="Override bundle description")

    p_val = sub.add_parser("validate", help="Validate an OKF bundle directory")
    p_val.add_argument("bundle_dir", type=Path, help="Path to OKF bundle directory")
    p_val.add_argument("--strict", action="store_true", help="Treat warnings as errors (non-zero exit code)")

    args = parser.parse_args(argv)
    if args.command == "build":
        summary = build_bundle(json.loads(args.input.read_text(encoding="utf-8")), args.output, args.title, args.description)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    errors, warnings = validate_bundle(args.bundle_dir)
    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    if errors or (args.strict and warnings):
        return 1
    print(f"OK: {args.bundle_dir} passed OKF v0.3 validation")
    return 0


if __name__ == "__main__":
    sys.exit(main())
