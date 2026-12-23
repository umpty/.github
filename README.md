<img src="profile/logo.svg" width="72" height="72" alt="">

# .github

Shared defaults for every umpty repository.

## Contents

- `profile/` is the organization page.
- `CONTRIBUTING.md`, `SECURITY.md` and the templates in `.github/` apply to every repository that does not ship its own.
- `.github/workflows/` holds the reusable workflows.

## Workflows

| Workflow | Runs |
|---|---|
| `python.yml` | `ruff check`, `ruff format --check`, `pytest` through uv |
| `ts.yml` | `npm run lint`, `npm run typecheck`, `npm test` |
| `rust.yml` | `cargo fmt --check`, `cargo clippy`, `cargo test` |
| `release.yml` | GitHub release with generated notes for the pushed tag |

```yaml
jobs:
  ci:
    uses: umpty/.github/.github/workflows/python.yml@main
```

## Repository standard

- Name in lowercase kebab case, a one line description, three to five topics.
- `README.md` opens with the project logo at 72 px from `.github/logo.svg`, then the name, one line on what it does, install, usage, development, license.
- MIT license.
- `main` is the only long lived branch. Pull requests are squash merged.
- Releases are `vX.Y.Z` tags following semver. Notes live in GitHub releases.
- Actions are pinned to a commit and kept current by Dependabot.

## License

[MIT](LICENSE)
