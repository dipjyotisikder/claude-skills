#!/usr/bin/env python3
"""Validates every skill in this repository. Python 3.8+ standard library only.

Checks:
  - SKILL.md front matter: allowed keys, name rules, description length and YAML safety
  - SKILL.md size, and that every file a skill references exists
  - long reference files start with a contents list
  - every Python script compiles
  - eval case folders follow the `claude plugin eval` layout
  - .claude-plugin/marketplace.json lists every skill, and only existing ones
  - the root README catalog mentions every skill

Usage:  python tools/validate_skills.py        (exit 1 on errors; warnings don't fail)
"""

import json
import py_compile
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
CASE_RE = re.compile(r"^[a-z][a-z0-9-]*$")
REF_RE = re.compile(r"`((?:references|scripts|assets)/[A-Za-z0-9_./-]+)`")

errors, warnings = [], []


def error(where, message):
    errors.append(f"{where}: {message}")


def warn(where, message):
    warnings.append(f"{where}: {message}")


def front_matter(text):
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.startswith((" ", "\t")):
            continue
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


def check_skill(skill_dir):
    rel = skill_dir.relative_to(ROOT).as_posix()
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        error(rel, "missing SKILL.md")
        return
    text = skill_md.read_text(encoding="utf-8").replace("\r\n", "\n")
    fields = front_matter(text)
    if fields is None:
        error(f"{rel}/SKILL.md", "no front matter between --- lines")
        return

    for key in fields:
        if key not in ALLOWED_KEYS:
            error(f"{rel}/SKILL.md", f"front matter key '{key}' is not allowed ({', '.join(sorted(ALLOWED_KEYS))})")
    name, description = fields.get("name", ""), fields.get("description", "")
    if not NAME_RE.match(name):
        error(f"{rel}/SKILL.md", f"name '{name}' must be lowercase letters, digits and hyphens (max 64)")
    if name != skill_dir.name:
        error(f"{rel}/SKILL.md", f"name '{name}' must match the folder name '{skill_dir.name}'")
    if not description:
        error(f"{rel}/SKILL.md", "description is missing")
    elif len(description) > 1024:
        error(f"{rel}/SKILL.md", f"description is {len(description)} characters (max 1024)")
    elif not description.startswith(("'", '"')) and (": " in description or " #" in description):
        error(f"{rel}/SKILL.md", "description contains ': ' or ' #', which breaks a plain YAML value; reword or quote it")
    if fields.get("license") not in (None, "Apache-2.0"):
        warn(f"{rel}/SKILL.md", f"license is '{fields.get('license')}', expected Apache-2.0")

    lines = text.count("\n") + 1
    if lines > 500:
        warn(f"{rel}/SKILL.md", f"{lines} lines; consider moving detail into references/ (aim for under 500)")

    if not (skill_dir / "README.md").is_file():
        error(rel, "missing README.md")

    for md in [skill_md, *sorted((skill_dir / "references").glob("*.md"))]:
        body = md.read_text(encoding="utf-8")
        for ref in sorted(set(REF_RE.findall(body))):
            target = skill_dir / ref.rstrip("/.")
            alt = md.parent / Path(ref).name
            if not target.exists() and not alt.exists():
                error(md.relative_to(ROOT).as_posix(), f"references '{ref}', which does not exist")

    for ref in sorted((skill_dir / "references").glob("*.md")):
        body = ref.read_text(encoding="utf-8")
        if body.count("\n") > 300 and "contents" not in body[:1500].lower():
            warn(ref.relative_to(ROOT).as_posix(), "over 300 lines without a contents list near the top")

    for script in sorted((skill_dir / "scripts").rglob("*.py")):
        try:
            py_compile.compile(str(script), doraise=True, cfile=None)
        except py_compile.PyCompileError as e:
            error(script.relative_to(ROOT).as_posix(), f"does not compile: {e.msg}")

    evals = skill_dir / "evals"
    if not evals.is_dir():
        warn(rel, "no evals/ folder")
        return
    for case in sorted(p for p in evals.iterdir() if p.is_dir()):
        crel = case.relative_to(ROOT).as_posix()
        if not CASE_RE.match(case.name):
            error(crel, "case folder names use lowercase letters, digits and hyphens")
        prompt = case / "prompt.md"
        if not prompt.is_file() or not prompt.read_text(encoding="utf-8").startswith("---"):
            error(crel, "prompt.md missing or without its settings block")
        yaml_file = case / "case.yaml"
        if not yaml_file.is_file():
            error(crel, "case.yaml missing")
        else:
            y = yaml_file.read_text(encoding="utf-8")
            if not re.search(r'^schema_version:\s*"[^"]+"', y, re.M):
                error(crel, 'case.yaml needs a quoted schema_version, e.g. "1.1"')
            if not re.search(rf"^name:\s*{re.escape(case.name)}\s*$", y, re.M):
                error(crel, "case.yaml name must equal the folder name")
            if "scaffold_script" in y and not (case / "place-files.sh").is_file():
                error(crel, "case.yaml names a scaffold script that is missing")
        graders = sorted((case / "graders").glob("*.md")) if (case / "graders").is_dir() else []
        if not graders:
            error(crel, "graders/ needs at least one .md grader")
        for g in graders:
            if not g.read_text(encoding="utf-8").startswith("---\ntype:"):
                error(g.relative_to(ROOT).as_posix(), "grader must start with its ---/type: block")


def check_marketplace(skill_names):
    path = ROOT / ".claude-plugin" / "marketplace.json"
    if not path.is_file():
        error(".claude-plugin", "marketplace.json is missing")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        error(".claude-plugin/marketplace.json", f"invalid JSON: {e}")
        return
    listed, names = set(), set()
    for plugin in data.get("plugins", []):
        pname = plugin.get("name", "")
        if pname in names:
            error(".claude-plugin/marketplace.json", f"plugin '{pname}' is listed twice")
        names.add(pname)
        if not re.match(r"^\d+\.\d+\.\d+$", str(plugin.get("version", ""))):
            error(".claude-plugin/marketplace.json", f"plugin '{pname}' needs a semantic version")
        base = ROOT / plugin.get("source", "./")
        for skill_path in plugin.get("skills", []):
            target = (base / skill_path).resolve()
            if not (target / "SKILL.md").is_file():
                error(".claude-plugin/marketplace.json", f"'{skill_path}' in plugin '{pname}' has no SKILL.md")
            else:
                listed.add(target.name)
    for missing in sorted(skill_names - listed):
        error(".claude-plugin/marketplace.json", f"skill '{missing}' is not listed in any plugin")


def check_readme(skill_names):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in sorted(skill_names):
        if f"skills/{name}" not in readme:
            error("README.md", f"the skills catalog does not link skills/{name}")


def main():
    skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir()) if SKILLS.is_dir() else []
    if not skill_dirs:
        error("skills", "no skills found")
    for skill_dir in skill_dirs:
        check_skill(skill_dir)
    names = {p.name for p in skill_dirs}
    check_marketplace(names)
    check_readme(names)
    for p in ROOT.rglob("tools/*.py"):
        try:
            py_compile.compile(str(p), doraise=True, cfile=None)
        except py_compile.PyCompileError as e:
            error(p.relative_to(ROOT).as_posix(), f"does not compile: {e.msg}")

    for w in warnings:
        print(f"warning  {w}")
    for e in errors:
        print(f"error    {e}")
    print(f"\n{len(skill_dirs)} skill(s) checked: {len(errors)} error(s), {len(warnings)} warning(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
