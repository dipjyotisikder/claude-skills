<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/logo-white.svg">
  <img src=".github/assets/logo.svg" alt="Claude Skills for .NET" width="84">
</picture>

# Claude Skills for .NET

**Production-tested skills that teach Claude to do real .NET work end to end: measure first, fix what matters, prove it.**

[![Validate](https://github.com/dipjyotisikder/claude-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/dipjyotisikder/claude-skills/actions/workflows/validate.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-0f766e)](LICENSE)
[![Claude Code plugin marketplace](https://img.shields.io/badge/Claude%20Code-plugin%20marketplace-11151c)](#install)
[![Skills](https://img.shields.io/badge/skills-1-0f766e)](#skills)
[![.NET](https://img.shields.io/badge/.NET-Framework%204.x%20%E2%86%92%2010-512BD4)](skills/dotnet-seo)

[Skills](#skills) · [Install](#install) · [Usage](#usage) · [How the skills work](#how-the-skills-work) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

</div>

---

## Why these skills

General-purpose assistants know a lot about .NET, but they don't know your stack or your hosting, and they don't remember the traps that only show up in production. Each skill here packs a workflow that worked on real sites:

- **Evidence first.** Every skill measures the running system before changing code, and measures again after.
- **Ordered by impact.** Fixes come in the order that matters: what breaks things, then what helps.
- **Fits your codebase.** Patterns are adapted to the project's own conventions, never pasted in blind.
- **Proven.** Each change comes with tests and a before/after report, plus a short list of what only you can do.

## Skills

| Skill | What it does | Covers | Version |
|---|---|---|---|
| [**dotnet-seo**](skills/dotnet-seo) | Audits and fixes the SEO of an ASP.NET website, then verifies every fix on the running site | MVC, Razor Pages, Blazor, MVC 5 · IIS, App Service, containers, nginx, Cloudflare, Front Door · redirects, status codes, sitemaps, structured data, Core Web Vitals | 1.0.0 |

More skills will follow. Have a suggestion? [Request a skill](../../issues/new?template=skill_request.yml).

## Install

### Claude Code: plugin marketplace (recommended)

```text
/plugin install dotnet-seo --marketplace dipjyotisikder/claude-skills
```

Or in two steps, which also lets you browse everything in the marketplace:

```text
/plugin marketplace add dipjyotisikder/claude-skills
/plugin install dotnet-seo@dipjyoti-skills
```

The one-step form needs Claude Code 2.1.275 or later. While the repository is private, your git client needs access to it (GitHub CLI login, SSH key, or credential manager).

To update later, run `/plugin marketplace update dipjyoti-skills`.

### Claude Code: copy the folder

```bash
git clone https://github.com/dipjyotisikder/claude-skills.git
cp -r claude-skills/skills/dotnet-seo ~/.claude/skills/          # every project
cp -r claude-skills/skills/dotnet-seo <your-repo>/.claude/skills/  # one project, shared with your team
```

### Claude apps (claude.ai, desktop)

Zip a skill's folder (for example `skills/dotnet-seo`) and upload it under **Settings → Capabilities → Skills**.

## Usage

Skills start on their own when your request matches them, so you don't need special syntax:

```text
Audit the SEO of this ASP.NET Core app and tell me what to fix first.
Search Console says "Duplicate without user-selected canonical" and "Soft 404". Fix it.
Our Blazor site doesn't show up on Google.
```

You can also call one by name, for example `/dotnet-seo`. Each skill's README has more examples.

## How the skills work

A skill is a folder that Claude loads in three layers. Only the part a task needs ever reaches the context window:

| Layer | Loaded | Holds |
|---|---|---|
| `SKILL.md` front matter | Always (about 250 tokens) | Name and description, which decide when the skill starts |
| `SKILL.md` body | When the skill starts | The workflow, priorities, traps and report formats |
| `references/`, `scripts/` | Only when a step needs them | Detailed patterns per topic, and tools that run without being loaded |

The repository layout:

```text
claude-skills/
├── .claude-plugin/
│   └── marketplace.json        # makes the repo installable with /plugin
├── skills/
│   └── dotnet-seo/
│       ├── SKILL.md            # workflow and rules (the entry point)
│       ├── README.md           # human documentation for the skill
│       ├── references/         # topic guides read on demand
│       ├── scripts/            # tools the skill runs (stdlib Python)
│       └── evals/              # test cases for changes to the skill
├── tools/
│   └── validate_skills.py      # structure and metadata checks (runs in CI)
└── .github/                    # CI, issue forms, PR template
```

## Quality

- **CI validation.** Every push and pull request runs [`tools/validate_skills.py`](tools/validate_skills.py). It checks front matter, file references, script compilation, the eval case format, and that the marketplace and this catalog list every skill.
- **Evals.** Each skill ships test cases in the layout `claude plugin eval` reads. `dotnet-seo` is tested on a sample ASP.NET Core app with planted problems, graded by requests made to the running app.
- **Real-world runs.** Skills are exercised on production sites before release, and the lessons from those runs go back into the skill.

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the skill layout, writing rules and the checks a change must pass. For security issues, see [SECURITY.md](SECURITY.md).

## License

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.

<div align="center">
<sub>Made by <a href="https://dipjyotisikder.com">Dipjyoti Sikder</a></sub>
</div>
