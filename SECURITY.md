# Security policy

## Reporting a problem

If you find a security issue, report it privately. Examples:

- a script that could send data somewhere unexpected
- guidance that would weaken a site's security
- instructions a model could be tricked into following

To report it:

- Use GitHub's private reporting: [Report a vulnerability](https://github.com/dipjyotisikder/claude-skills/security/advisories/new). Only you and the maintainer can see it.
- If you can't use GitHub, contact the maintainer through https://dipjyotisikder.com.

Please don't open a public issue for a security problem.

You can expect a reply within a few days. Once a fix is released, it's noted in the [changelog](CHANGELOG.md).

## Safety model of these skills

- **Scripts read; they don't write.**
  - Bundled tools such as `skills/dotnet-seo/scripts/seo_audit.py` only send GET requests, to the target you give them.
  - They wait between requests, respect `robots.txt` and skip links that look like actions (logout, delete, download).
  - They don't send data to any other service.
- **No secrets in requests.** Headers you pass with `--header` (for example basic auth for staging) go only to the target URL.
- **Skills change code only on request.** Each skill shows a plan first, keeps changes reviewable (one concern per commit), and leaves production settings, CDN and DNS to you.
- **Review before you run.** As with any code, read a skill's scripts before running them on systems you care about.

## Supported versions

The latest release of each skill gets fixes. Update with `/plugin marketplace update dipjyoti-skills`, or pull the repository again.
