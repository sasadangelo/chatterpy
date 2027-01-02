# Chatterpy

Instructions for the coding agents that work on this repository (Claude Code reads them through `CLAUDE.md`).

A LangChain chatbot with several providers (Ollama, OpenAI, WatsonX) and RAG over the user's documents, used as the
project of a tutorial: each lesson is a release. It is being migrated to a hexagonal modular monolith, one step per
lesson, following [the migration plan](docs/architecture-migration.md).

## Where things are

| What                        | Where                                                                                                |
| --------------------------- | ---------------------------------------------------------------------------------------------------- |
| What the system must do     | [docs/requirements/](docs/requirements/README.md): job stories, constraints, known limitations       |
| Domain model                | [docs/domain-design/](docs/domain-design/README.md)                                                  |
| Architecture and decisions  | [docs/architecture/](docs/architecture/README.md): layer map, ADRs                                   |
| Technology                  | [docs/tech-stack.md](docs/tech-stack.md)                                                             |
| Database                    | [docs/db-design.md](docs/db-design.md), [sql/schema.sql](sql/schema.sql), `src/chatterpy/migrations` |
| Steps still to do (lessons) | [docs/architecture-migration.md](docs/architecture-migration.md)                                     |
| Configuration for users     | [docs/Configure.md](docs/Configure.md), `config.yaml`                                                |

Code: `src/chatterpy/` has one package per bounded context (`conversation`, `knowledge`, `model_gateway`), each with
`domain`, `ports`, `application` and `adapters`; next to them `interfaces` (cli, streamlit, datawaeve), `core`,
`migrations` and `bootstrap.py`, the composition root and the only place that builds adapters.

## Conventions

- **Layers:** the rules are in [the layer map](docs/architecture/layer-map.md) and checked by the `import-linter`
  contracts of `pyproject.toml`. Never weaken a contract to make code pass.
- **Names:** ports end in `Port`, adapters in `Adapter` (`VectorStorePort`, `QdrantVectorStoreAdapter`).
- **Value objects only when they group values.** A single value is a plain attribute, with its rule in the entity
  or aggregate root.
- **Configuration:** new settings go in `config.yaml` with a default in `core/config.py`, and in `docs/Configure.md`.
- **Style:** the `vitruvius:code-style` skill: type hints everywhere, docstrings that say what, not how.
- **Tests:** unit tests use the fakes of `tests/unit/fakes.py`; no test calls a real model, Ollama or the internet.
  Integration tests use a temporary SQLite file and local Qdrant.
- **Database changes:** update `docs/db-design.md` and `sql/schema.sql`, and add an Alembic revision; the migration
  test compares the models with the migrations.
- Code, comments, documents and commit messages are in English.

## Checks

Every change must pass all of them, as the CI does:

```bash
uv run ruff check src tests && uv run ruff format --check src tests
uv run mypy src tests
uv run lint-imports
uv run pytest -q
uv run pre-commit run --files <changed files>
```

## Documents follow the code

A change in behaviour is not done until the documents say it. In the same pull request:

- **Requirements:** the job stories and acceptance criteria it changes or adds; a known limitation it fixes gets
  "_Fixed in migration step N: …_".
- **Domain design, architecture, DB design:** only where the change touches them.
- **Migration plan:** the part of the step that is done.
- **Every document you change:** its `_Last updated:_` date and a new row in its change log.

## Software factory

This section applies when an agent runs in GitHub Actions (`GITHUB_ACTIONS=true`). The owner, @sasadangelo, talks to
the factory only through issues and pull requests. Outside GitHub Actions, the owner works with an agent on `main` and
this section does not apply.

**An issue labelled `factory`:**

1. Read the issue, its comments and the documents it refers to. The issue says what to do and when it is done.
2. If something needs the owner's decision and neither the issue nor the documents answer it, ask on the issue, with
   the options and your recommendation, and stop. Do not guess. The owner answers with the factory's trigger phrase
   ("@claude" today).
   If the issue is too large for one pull request that the owner can review in one sitting, propose on the issue a
   split into smaller issues, each with what to do and when it is done, and stop. The owner creates them, or answers
   "@claude create them" and you create them in the same milestone, as **sub-issues** of the issue you split
   (`gh api -X POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<id of the sub-issue>`). Never
   close the parent issue: it stays open until the release of its lesson, and shows the progress of its sub-issues.
3. Work on the branch prepared for you (`claude/...` today), never on `main`. Use the Vitruvius skills for design and
   build work, but take the answers to their interview questions from the issue and the documents, not from a person.
4. Implement, with tests, and update the documents (see above). Run every check until all pass.
5. Make **one commit** with the code, the tests and the documents together, with a message like those in `git log`,
   and push. The first version of a pull request is always a single commit.
6. Open a pull request with `gh pr create --base main`. The body has what changed, which documents changed, and
   **how the owner can try it by hand** (commands, what to expect). It ends with `Closes #<issue>`.

**A comment or review with the trigger phrase:** do what it asks on that pull request or issue, run the checks, and
add **one new commit** for the request, then push and answer in the same thread. Never amend, rebase or force-push
commits already pushed: the owner reviews what changed since the last request, and `main` gets one squashed commit.

**Releases:** one per lesson, one milestone per release, named `vX.Y.Z – Lesson N: <title>`. When the owner closes a
milestone, prepare its release:

1. If the milestone still has open issues other than the parent issue of the lesson, open an issue "Release vX.Y.Z
   is blocked" that lists them, and stop.
2. On a branch `claude/release-vX.Y.Z` from `main`: set `version` in `pyproject.toml`, run `uv lock`, and write
   `docs/releases/vX.Y.Z.md`. Its first line is `# <title of the milestone, without the version>`; then the notes, in
   the style of the earlier releases (`gh release view v0.5.0`): one sentence on what the version brings, then "Here
   what changed:" and one bullet per change a user notices, from the issues and pull requests of the milestone. End
   with what a user must do to upgrade (new settings, models to pull, data to migrate), if anything.
3. In the migration plan, record the release of the step (the risks table and a change log row), as for v0.5.0.
4. Run the checks and open a pull request titled `Release vX.Y.Z: <title>`, whose body is the notes and ends with
   `Closes #<parent issue of the lesson>`. Merging it
   publishes the tag and the GitHub release (`.github/workflows/release.yml`); you never tag or release yourself.

**Never:** push to `main`, merge, create tags or releases, change `.github/`, `AGENTS.md`, `CLAUDE.md` or the
import-linter contracts unless the issue asks for it, touch `.env` or secrets, or add a dependency without saying why in
the pull request. The owner merges, and releases at the end of each lesson.

**Language:** everything on GitHub is in English: issues, pull requests, their descriptions, comments and reviews,
like the code, the documents and the commit messages. The owner may write in Italian; answer in English.
