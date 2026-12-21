## What and why

<!-- One topic per pull request. What changes, and what real problem it solves. -->

## Checklist

- [ ] `python tools/validate_skills.py` passes
- [ ] `claude plugin validate . --strict` passes
- [ ] Facts that depend on a version say which version
- [ ] Scripts still only read (GET), and were run against a real target
- [ ] Version bumped in `.claude-plugin/marketplace.json` (if a skill changed)
- [ ] Changelog updated under **Unreleased**
- [ ] Evals still pass, or the change explains why a grader changed
