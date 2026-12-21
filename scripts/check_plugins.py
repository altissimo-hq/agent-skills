#!/usr/bin/env python3
"""Check that every plugin is listed consistently for Claude, Codex and Antigravity.

The Claude CLI validates Claude manifests; nothing validates the other two in CI, and
the three copies of each plugin's name and version drift easily. This catches that.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = (".claude-plugin", ".codex-plugin", ".antigravity-plugin")
errors: list[str] = []


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{path.relative_to(ROOT)}: {exc}")
        return {}


def check_plugin(plugin_dir: Path) -> None:
    name = plugin_dir.name
    found = {}
    for manifest in MANIFESTS:
        path = plugin_dir / manifest / "plugin.json"
        if not path.exists():
            errors.append(f"{name}: missing {manifest}/plugin.json")
            continue
        found[manifest] = load(path)
    # Antigravity's manifest has no license field, so compare only the manifests that set one.
    for field in ("name", "version", "license"):
        values = {m: d.get(field) for m, d in found.items() if field != "license" or field in d}
        if len(set(values.values())) > 1:
            errors.append(f"{name}: {field} differs between manifests: {values}")
    for manifest, data in found.items():
        if data.get("name") != name:
            errors.append(f"{name}: {manifest} name is {data.get('name')!r}, not the folder name")

    skills = sorted((plugin_dir / "skills").glob("*/SKILL.md"))
    if not skills:
        errors.append(f"{name}: no skills/*/SKILL.md")
    for skill in skills:
        check_skill(skill)


def check_skill(path: Path) -> None:
    rel = path.relative_to(ROOT)
    match = re.match(r"---\n(.*?)\n---\n", path.read_text(), re.DOTALL)
    if not match:
        errors.append(f"{rel}: no YAML frontmatter")
        return
    fields = dict(
        line.split(":", 1) for line in match.group(1).splitlines() if ":" in line and not line.startswith(" ")
    )
    if fields.get("name", "").strip() != path.parent.name:
        errors.append(f"{rel}: frontmatter name should be {path.parent.name!r}")
    description = fields.get("description", "").strip()
    # Codex rejects an unquoted description that contains ": ".
    if not description:
        errors.append(f"{rel}: frontmatter has no description")
    elif not (description.startswith('"') and description.endswith('"')):
        errors.append(f"{rel}: quote the description (Codex needs quoted YAML)")


def marketplace_paths(path: Path, claude: bool) -> dict[str, Path]:
    data = load(path)
    root = ROOT / data.get("metadata", {}).get("pluginRoot", ".") if claude else ROOT
    out = {}
    for entry in data.get("plugins", []):
        source = entry.get("source")
        if isinstance(source, dict):
            source = source.get("path")
        if not isinstance(source, str):
            errors.append(f"{path.relative_to(ROOT)}: {entry.get('name')} has no local source")
            continue
        base = ROOT if source.startswith("./plugins") or not claude else root
        out[entry.get("name")] = (base / source).resolve()
    return out


def main() -> int:
    plugins = sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir())
    for plugin_dir in plugins:
        check_plugin(plugin_dir)

    expected = {p.name: p.resolve() for p in plugins}
    for path, claude in ((ROOT / ".claude-plugin/marketplace.json", True), (ROOT / ".agents/plugins/marketplace.json", False)):
        listed = marketplace_paths(path, claude)
        rel = path.relative_to(ROOT)
        for name in expected.keys() - listed.keys():
            errors.append(f"{rel}: plugin {name!r} is not listed")
        for name in listed.keys() - expected.keys():
            errors.append(f"{rel}: lists {name!r}, which has no folder in plugins/")
        for name in expected.keys() & listed.keys():
            if listed[name] != expected[name]:
                errors.append(f"{rel}: {name!r} points to {listed[name]}, not plugins/{name}")

    for error in errors:
        print(f"error: {error}")
    print(f"{len(plugins)} plugin(s) checked, {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
