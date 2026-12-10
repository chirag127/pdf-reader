---
type: Reference
description: Decisions about where pdf-reader lives and how it is published.
tags: [pdf, decisions]
generated: { by: claude-code, at: 2026-12-10 }
---

# Decisions

## Ownership (2026-12-10)

- pdf-reader stays its own public repo, `chirag127/pdf-reader`, under MIT.
- The private umbrella `chirag127/agent-skills` holds it as a submodule at
  `pdf-reader`. Only the umbrella pointer lives there; all skill changes are
  made and pushed in this repo first.
- It is not merged into another repo. The grill round 13 merges cover the
  screenpipe skills and agent-memory, not pdf-reader.
- `oriz-pdf` is a browser PDF toolkit site, not a duplicate of this skill.

## Commit identity

- The remote history uses the GitHub noreply address. An older local commit
  with a work email was replaced on the remote. Never push from a clone that
  still has it; clone fresh from GitHub instead.
