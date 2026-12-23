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
| `repo.yml` | Secret scan over the full history, workflow audit, Markdown text rules, required files |
| `rust.yml`, `python.yml`, `ts.yml` | Sets up the toolchain, then `make lint`, `make test`, `make audit` |

The language workflows take `os`, a JSON list of runners, and `packages`, system packages to install on Linux.

```yaml
jobs:
  repo:
    uses: umpty/.github/.github/workflows/repo.yml@main
  check:
    uses: umpty/.github/.github/workflows/rust.yml@main
    with:
      os: '["ubuntu-latest", "macos-latest", "windows-latest"]'
```

The standard itself is in the [handbook](https://github.com/umpty/handbook).

## License

[MIT](LICENSE)
