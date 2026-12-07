# Contributing and branching

The full rules for every stage, with and without AI, are in [SDLC.md](SDLC.md).

## Branching strategy (GitHub flow)

- **`main` is protected and always releasable.** Nothing is pushed to it directly. Every change arrives as a pull request.
  A ruleset enforces it: no direct pushes, no force-pushes or deletion, and pull requests need the code owner's approval.
- Work happens on short-lived branches, named by type:

  | Prefix | For |
  |---|---|
  | `feat/…` | New features |
  | `fix/…` | Bug fixes |
  | `docs/…` | Documentation only |
  | `chore/…` | Tooling, CI, housekeeping |
  | `release/…` | Release pull requests (version bump + `CHANGELOG.md` entry) |

- **Pull requests:**
  - Must pass the checks.
  - Must be approved by the code owner (`@davidteles`). Only the owner approves and merges.
  - Are **squash-merged**, so `main` gets one clean commit per PR, titled after the PR. The branch is deleted after merging.
- **Releases** (integrations and cards) are tagged `vMAJOR.MINOR.PATCH` (semantic versioning) on `main`, with release notes. The release PR also adds a short entry at the top of `CHANGELOG.md`, so the tag includes it.
  - Patch: fixes.
  - Minor: new features.
  - Major: anything that breaks existing setups.

## Commit messages

Imperative and short ("Add water tank sensor"), with a body explaining *why* when it isn't obvious.

## Privacy

No personal data, keys, tokens, codes or private hostnames, ever. Screenshots are people-free, with maps and balances blurred.

## Working with AI agents

AI coding agents (Claude Code) follow the same rules, plus the agent rules in [SDLC.md](SDLC.md) (section 3) and [CLAUDE.md](CLAUDE.md):

- Only the owner merges, releases, deletes or makes anything public. An agent never approves or merges a pull request.
- Commits an agent wrote end with a `Co-Authored-By: Claude …` line, and its pull request bodies end with the "Generated with Claude Code" line.
- An agent's "tests pass" or "released" is checked (CI, the tag), not taken on its word.
