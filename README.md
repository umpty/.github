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
| `repo.yml` | Secret scan over every branch and tag, workflow audit, spelling, Markdown text rules, required files and make targets. With `release: true` also unfilled documents and the organization logo |
| `<stack>.yml` | Sets up the toolchain, then `make setup`, `make lint`, `make test`, `make audit` |

The language workflows take `os`, a JSON list of runners, `directory`, the path of the project inside the repository, and `packages`, system packages to install on Linux.

```yaml
jobs:
  repo:
    uses: umpty/.github/.github/workflows/repo.yml@main
  check:
    uses: umpty/.github/.github/workflows/rust.yml@main
    with:
      os: '["ubuntu-latest", "macos-latest", "windows-latest"]'
```

A job that calls one of these never gets more than `contents: read`. The standard itself is in the [handbook](https://github.com/umpty/handbook).

## License

[MIT](LICENSE)
