# Contributing

The major tag (`@v2`) moves with every release, so a mistake merged to `main` reaches every consumer on
the next release. The **Self Check** workflow
([`self-check.yml`](.github/workflows/self-check.yml)) is the guard for that;
every PR must pass it.

## What Self Check enforces

| Job | Fails when |
|---|---|
| `actionlint` | A workflow has invalid syntax, expressions, `needs`/`if` references, or a `run:` block that shellcheck flags |
| `yamllint` | Any YAML under `.github/` or `tests/` has duplicate keys, bad indentation or syntax errors ([config](.yamllint.yml)) |
| `pinned-actions` | A third-party `uses:` (workflows or `.github/actions`) is not pinned to a full 40-character commit SHA |
| `explicit-permissions` | A workflow has no `permissions:` block |
| `docs-consistency` | A reusable workflow is missing from the README, has no `docs/<name>.md`, or that page omits an input, secret or output |
| `secret-scan` | gitleaks finds a leaked secret (this runs the toolkit's own reusable workflow) |
| `smoke-*` | A reusable workflow or composite action fails when run for real against the fixtures (see [Smoke-test fixtures](#smoke-test-fixtures)) |

## Adding or changing a reusable workflow

1. Add or edit `.github/workflows/<name>.yml` and declare `permissions:`.
2. Add or update `docs/<name>.md`. It must mention every input, secret and
   output by name, and include a copy-paste caller example.
3. Add a row to the README workflow table.
4. Pin third-party actions to a full SHA with the version as a trailing comment
   (`uses: owner/repo@<sha> # v4`).
5. Use [Conventional Commits](https://www.conventionalcommits.org/); release
   automation derives the version bump from them (see [Releasing](#releasing)).

### Deliberately inheriting the caller's permissions

If a workflow's needs depend on the caller (like `docker-publish.yml`, where the
registry decides the scope), omit `permissions:` and add this comment so
`explicit-permissions` skips it:

```yaml
# self-check: inherit-permissions
```

## Smoke-test fixtures

`tests/fixtures/` exists only for the `smoke-*` jobs; nothing there is shipped.

- `node-app` has no dependencies: a `package.json` with stub scripts and an
  npm lockfile. `node-app-pnpm` and `node-app-yarn` reuse its scripts and differ
  only in the lockfile and the `packageManager` field. `node-build-test`,
  `node-audit` and `node-setup` run against all three; `bundle-size` and
  `lighthouse-ci` against `node-app`.
- `dotnet-app` has one xunit test. Its namespace contains `.unit.` because the
  workflow filters shards with `FullyQualifiedName~.<shard>.`.
  `Fixture.Package` is a packable library for the `nuget-publish` jobs. It is
  not in `Fixture.slnx`, so the build and test smoke jobs don't change.
- `docker-app` is a `FROM scratch` image, so `docker-publish` builds it without
  pulling anything.

What each smoke job covers:

| Job | Runs |
|---|---|
| `smoke-node-build-test`, `smoke-node-audit`, `smoke-node-setup` | Once per package manager (npm, pnpm, yarn) |
| `smoke-dotnet-build-test`, `smoke-dotnet-vulnerable-packages` | Against `Fixture.slnx` |
| `smoke-bundle-size` | Pull requests only: it builds the PR and its base, with no PR comment |
| `smoke-lighthouse-ci` | One audit, accessibility floor 0.5: checks the wiring, not the score |
| `smoke-docker-publish` | Build only (`push: false`) |
| `smoke-nuget-publish` | Pack only (`push: false`) |
| `smoke-publish-outputs` | Checks the outputs of the two jobs above |
| `smoke-nuget-publish-action` | Packs and pushes to an empty folder feed in `RUNNER_TEMP` |
| `smoke-cache-save`, `smoke-cache-restore` | Saves under a run-unique `cache-version`, then requires an exact restore of both caches |

Nothing is ever pushed to a registry or feed outside the runner.

If you add an input that changes runtime behaviour, extend a fixture or the
smoke job's `with:` so the new path is exercised.

## Releasing

Consumers pin the moving major tag (`@v2`). Releases are automated with
[release-please](https://github.com/googleapis/release-please) (`release.yml`):

1. Push [Conventional Commits](https://www.conventionalcommits.org/) to `main`
   (`feat:`, `fix:`, `refactor:`, `docs:`, …).
2. release-please maintains a **release PR** that bumps the version and updates
   `CHANGELOG.md`. Auto-merged Dependabot PRs are pushed by `GITHUB_TOKEN`,
   which triggers no workflow, so `release.yml` also runs daily on a schedule
   to pick those up (or run it by hand from the Actions tab).
3. Merging that PR tags `vX.Y.Z`, cuts a GitHub release, and the workflow
   repoints the major tag (**`v2`**) at it — so `@v2` consumers get the change
   automatically.

`feat:` bumps the minor, `fix:` the patch; a `!` or `BREAKING CHANGE:` footer
bumps the major, and the workflow creates the new major tag (e.g. `v3`).
`docs-consistency` compares every `tibor-horvath/ci-toolkit/...@vN` reference
with the version in `.release-please-manifest.json`, so a major release PR fails
it until those references name the new major. Push that update, plus an
upgrade note in the README's "Staying up to date" section, to the release PR's
branch before merging: `release.yml` runs Self Check first and cuts no release
if it fails. See `CHANGELOG.md` for release
history.

## Versions that are bumped by hand

Dependabot does not track versions held in `env:` or `run:` steps. Update these
manually:

- the `actionlint-version` default in `workflow-lint.yml` (`self-check.yml` uses it)
- in `self-check.yml`: `yamllint==…` and `pyyaml==…` in the `yamllint` and `docs-consistency` jobs

## Dependabot PRs

[`dependabot.yml`](.github/dependabot.yml) opens one grouped PR a week for minor
and patch bumps of the actions used here, and one PR per action for majors.
[`dependabot-pr.yml`](.github/workflows/dependabot-pr.yml) runs the reusable
[`dependabot-automerge.yml`](.github/workflows/dependabot-automerge.yml) on them
and treats them differently:

- **Minor / patch (the grouped PR):** approved and set to auto-merge. GitHub
  merges it once the required checks on `main` pass. A group containing a major
  is not merged automatically, because every dependency in the PR has to be a
  minor or patch bump.
- **Major:** left open, and the repo owner is requested as a reviewer. Read the
  changelog first. `upload-artifact` and `download-artifact` are always grouped
  into one PR, since their versions have to be compatible.

Every merge is a `fix(deps):` commit, so release-please cuts a patch release and
moves the major tag. Consumers get the new action versions without doing anything.

The automerge needs these repo settings, which live outside the code:

- **Allow auto-merge** (Settings → General → Pull Requests).
- **Allow GitHub Actions to create and approve pull requests** (Settings →
  Actions → General), so the approval satisfies the required-review rule.
- A branch protection rule or ruleset on `main` requiring the Self Check jobs.
  Without required checks, `--auto` merges immediately, so the workflow relies
  on this rule as its only gate.

If Dependabot PRs stop merging on their own, check those three first.

## Running checks locally

```bash
pip install yamllint pyyaml
python -m yamllint --strict -c .yamllint.yml .github tests .yamllint.yml
python .github/scripts/check-docs.py
actionlint   # https://github.com/rhysd/actionlint
```

The smoke tests only run on GitHub-hosted runners; push a branch to run them.
