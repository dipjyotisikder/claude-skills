# Contributing

Thanks for helping improve these skills. This guide covers how a skill is laid out, how to write one that Claude uses well, and the checks every change must pass.

## Contents

- [Ground rules](#ground-rules)
- [Skill layout](#skill-layout)
- [Front matter](#front-matter)
- [Writing the skill](#writing-the-skill)
- [Scripts](#scripts)
- [Evals](#evals)
- [Checks before a pull request](#checks-before-a-pull-request)
- [Versioning and the changelog](#versioning-and-the-changelog)
- [Commits and pull requests](#commits-and-pull-requests)

## Ground rules

- **Real-world first.** Every rule in a skill should come from something that worked, or broke, on a real project. Say why it matters, not just what to do.
- **No surprises.** A skill does what its description says and nothing more. Scripts are read-only by default and never send data anywhere the user didn't point them at.
- **Keep it lean.** Each line in `SKILL.md` costs tokens every time the skill runs. Move detail into `references/` and keep the entry point focused.

## Skill layout

```text
skills/<skill-name>/
├── SKILL.md          # required: front matter + workflow (keep it under ~500 lines)
├── README.md         # required: human documentation (what it does, install, examples)
├── references/       # optional: topic guides, loaded only when a step needs them
├── scripts/          # optional: tools the skill runs without loading them into context
├── assets/           # optional: templates or files the skill copies into outputs
└── evals/            # recommended: test cases (see Evals)
```

A new skill must also be:

1. **In the marketplace:** listed in [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json), with a version.
2. **In the catalog:** added to the table in the root [README](README.md).
3. **In the changelog:** recorded in [CHANGELOG.md](CHANGELOG.md).

## Front matter

```yaml
---
name: dotnet-seo
description: What the skill does and when to use it, including the phrases users actually type.
license: Apache-2.0
---
```

| Field | Rule |
|---|---|
| `name` | Lowercase letters, digits and hyphens, at most 64 characters, the same as the folder name |
| `description` | At most 1024 characters. Say what the skill does **and** when to use it, including requests that don't name the topic directly. Avoid `: ` and ` #` in the text, because the line is plain YAML |
| `license` | `Apache-2.0` for skills in this repository |

The description is the only thing Claude sees before a skill starts, so it decides whether the skill is used at all. Write it for triggering:
- Name the situations and the words users type (error messages, report names, product names).
- Say clearly what the skill is not for.

## Writing the skill

- **Voice.** Use the imperative ("Run the auditor", "Check the pipeline order"), and explain the reason behind each rule. A model that understands why makes better calls than one that obeys capital letters.
- **Workflow.** Order it as steps: profile, measure, triage, fix, verify. Give a report format the output must follow.
- **References.** Put each topic in its own file. Link it from `SKILL.md` at the point where it's needed, with a line saying when to read it. Give files longer than about 300 lines a contents list at the top.
- **Code samples.** They are patterns to adapt. Use neutral names (`example.com`, `SiteOptions`) and modern C#, and say which framework version each one needs.
- **Facts.** Only state facts you've checked. If something depends on the version, say so ("since .NET 9", "Claude Code 2.1.275 or later").

## Scripts

- **Dependencies:** Python 3.8+ standard library only, so the skill works anywhere without installs.
- **Interface:** a `--help` that explains every option, safe defaults, and exit codes that suit CI (for example `--fail-on`).
- **Network access:** read-only. GET requests, polite pacing, respect for `robots.txt`, and no form posts.
- **Testing:** test against a local app and a public site before release, and fix false positives before adding new checks.

## Evals

Each test case is a folder under `skills/<skill-name>/evals/`, in the layout that `claude plugin eval` reads:

```text
evals/<case-name>/
├── prompt.md         # settings block, then the prompt exactly as a user would type it
├── case.yaml         # schema_version, name, expected_outcome
├── graders/          # one verifiable statement per file (01-....md, 02-....md)
├── place-files.sh    # copies files/ into the run folder (when the case has inputs)
└── files/            # inputs, such as a sample app
```

Write graders about the result, not the method ("a missing post returns 404"). Accept any correct design, for example a redirect done by nginx instead of the app. Run the cases with and without the skill, and keep changes that make the skill better, not just different:

```bash
claude plugin eval dotnet-seo@dipjyoti-skills --allow-tools Write,Edit,Bash --scaffold
```

These are real, billed model runs.

## Checks before a pull request

```bash
python tools/validate_skills.py            # structure, metadata, references, scripts, evals (also runs in CI)
claude plugin validate . --strict          # marketplace manifest (Claude Code CLI)
```

Both must pass. If you changed a script, also run it against a real target and attach the summary to the pull request.

## Versioning and the changelog

- **Versions:** each skill has its own [semantic version](https://semver.org) in `marketplace.json`.
  - Patch: wording and fixes.
  - Minor: new checks, references or patterns.
  - Major: a changed workflow or a removed feature.
- **Changelog:** record every user-visible change under **Unreleased** in [CHANGELOG.md](CHANGELOG.md), in [Keep a Changelog](https://keepachangelog.com) style. It moves to a version heading on release.

## Commits and pull requests

- **One change per commit.** Write a short imperative subject ("Detect pages that only render with JavaScript"), and a body that says why.
- **Focused pull requests.** Keep each pull request to one topic, and fill in the template's checklist.
- **Credit.** Don't add generated-by or co-author trailers for tools.
