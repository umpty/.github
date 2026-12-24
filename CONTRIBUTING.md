# Contributing

Every umpty project follows the [handbook](https://github.com/umpty/handbook). Read `process.md` there before the first change.

```sh
make check
```

runs the lint, tests and audit of CI. A change is ready when it passes.

A repository without a Makefile has no `make check`: there `scripts/check-repo <directory>` of the handbook runs the repository checks, and `.github/workflows/ci.yml` names the other commands of CI.
