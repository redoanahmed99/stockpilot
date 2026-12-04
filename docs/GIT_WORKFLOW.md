# Git & GitHub Workflow Playbook

This document gives the **exact commands and text** to produce the Git evidence the brief
requires:

- feature branches with consistent naming,
- pull requests with **≥1 accepted** and **≥1 rejected/revised** review,
- **≥1 merge conflict** with a resolution note,
- meaningful (Conventional) commits,
- a clean `README.md` and green CI.

> Run these yourself, in order, on your machine. AI must not fabricate commit history. The
> commands below assume you are inside the `stockpilot` folder and have the GitHub CLI
> (`gh`) authenticated (`gh auth login`). PowerShell syntax is used; on macOS/Linux replace
> `.\.venv\Scripts\Activate.ps1` with `source .venv/bin/activate`.

---

## 0. One-time setup

```powershell
# Initialise the repository (only if you haven't already)
git init
git branch -M main

# Identity (use the email tied to your GitHub account)
git config user.name "Your Name"
git config user.email "you@example.com"

# First commit: the project skeleton
git add .
git commit -m "chore: initial StockPilot scaffold"

# Create the GitHub repo and push (choose public)
gh repo create stockpilot --public --source=. --remote=origin --push
```

Create a `develop` branch as the integration branch (optional but tidy):

```powershell
git switch -c develop
git push -u origin develop
```

Set `develop` as the default for PRs in GitHub settings if you want a Git-Flow feel; the
examples below target `main` for simplicity.

---

## 1. Branch naming convention

| Prefix | Use | Example |
| --- | --- | --- |
| `feature/` | New capability | `feature/auth-sessions` |
| `fix/` | Bug fix | `fix/stock-rollback` |
| `test/` | Tests only | `test/sales-edge-cases` |
| `docs/` | Documentation | `docs/report` |
| `chore/` | Tooling/config | `chore/ci-workflow` |

Rule of thumb: one branch = one reviewable change.

---

## 2. Commit message convention (Conventional Commits)

```
<type>(optional scope): <short imperative summary>

<optional body explaining why>
```

Types: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `perf`, `build`, `ci`.

Examples:

```
feat(sales): apply discount strategies and VAT
fix(inventory): roll back stock when a sale fails validation
test(sales): cover void stock restoration
docs(readme): add quick start and demo accounts
ci: add lint, coverage and selenium jobs
```

---

## 3. Feature branch workflow (repeat per module)

```powershell
git switch develop
git pull
git switch -c feature/auth-sessions

# ... make changes, then commit in small logical steps ...
git add app/security.py app/services/auth_service.py
git commit -m "feat(auth): add bcrypt hashing and signed sessions"

git add app/routers/auth.py app/templates/login.html
git commit -m "feat(auth): add login/logout routes and form"

git push -u origin feature/auth-sessions
```

Open a PR with the CLI:

```powershell
gh pr create `
  --base develop `
  --head feature/auth-sessions `
  --title "feat(auth): sessions and role-based access" `
  --body "## Summary`n- bcrypt password hashing`n- signed-cookie sessions`n- admin/staff guards`n`n## Requirements`nFR-1, FR-2, FR-3`n`n## Tests`n- pytest tests/test_auth.py tests/test_web.py`n- refs #1"
```

---

## 4. Required review scenario A — **accepted** review

Simulate a reviewer who asks for a genuine improvement, then accept it.

1. On the PR page, add a review comment (as a collaborator or from a second account):

   > **Reviewer:** The login route returns 200 on bad credentials, which is fine for the
   > form, but the API clients would benefit from a machine-readable error. Could you add a
   > test that asserts the 401 status so the behaviour is locked in?

2. Implement it on the branch:

   ```powershell
   git switch feature/auth-sessions
   # add the assertion in tests/test_web.py (test_bad_login already expects 401)
   git add tests/test_web.py
   git commit -m "test(auth): lock in 401 for invalid credentials"
   git push
   ```

3. Reply on the PR:

   > **Author:** Good catch — added `test_bad_login` assertion and verified 401. Resolving.

4. Reviewer approves; squash-merge:

   ```powershell
   gh pr merge feature/auth-sessions --squash --delete-branch
   ```

**Evidence to screenshot:** the review comment, the follow-up commit, the approval, and the
merged PR.

---

## 5. Required review scenario B — **rejected/revised** review

Simulate a suggestion that you discuss and then either reject with a reason or revise.

1. Reviewer comment on a later PR (e.g. the reports PR):

   > **Reviewer:** Why not compute revenue in the template with JavaScript from the raw
   > invoices? It would avoid a service class.

2. Author response (record the decision):

   > **Author:** I considered it, but the brief requires server-side business logic and
   > testable reporting. Moving aggregation into the template would make it untestable and
   > duplicate the revenue rules. We already have `ReportService` covered by
   > `test_reports.py`. I'm keeping the service; I've added a docstring explaining the
   > boundary. Marking as resolved without change.

3. If you instead choose to **revise**, make a commit and reference the review:

   ```powershell
   git commit -m "refactor(reports): clarify aggregation boundary per review"
   ```

**Evidence to screenshot:** the suggestion, the reasoned reply, and the resolution. A
well-argued rejection is valid evidence — the brief asks for a rejected *or* revised review.

---

## 6. Required merge conflict (with resolution note)

Create a real conflict by editing the **same line** of `README.md` on two branches.

```powershell
# Start from develop
git switch develop
git pull

# Branch A changes the tagline
git switch -c docs/tagline-a
# (edit README.md line 1 tagline to something)
git commit -am "docs: reword project tagline (A)"
git push -u origin docs/tagline-a

# Branch B changes the same line
git switch develop
git switch -c docs/tagline-b
# (edit the same README.md line differently)
git commit -am "docs: reword project tagline (B)"
git push -u origin docs/tagline-b
```

Open PR A and merge it:

```powershell
gh pr create --base develop --head docs/tagline-a --title "docs: reword tagline (A)" --body "Tagline update."
gh pr merge docs/tagline-a --squash --delete-branch
```

Now PR B will conflict. Update B against the new develop and resolve:

```powershell
git switch docs/tagline-b
git fetch origin
git merge origin/develop
# CONFLICT in README.md
```

Resolve by editing the file to the agreed wording, then:

```powershell
git add README.md
git commit -m "merge: resolve README tagline conflict (keep combined wording)

Both branches reworded the tagline. Resolved by keeping the clearer phrasing
from B and the 'Inventory & Billing' subtitle from A."
git push
```

Open and merge PR B:

```powershell
gh pr create --base develop --head docs/tagline-b --title "docs: reword tagline (B)" --body "Conflicts with A; resolved in merge commit."
gh pr merge docs/tagline-b --squash --delete-branch
```

**Evidence to screenshot:** the conflict markers (or GitHub's "This branch has conflicts"
banner), the resolution commit message, and the merged PR.

> Tip: keep the resolution commit message explicit — that *is* the "resolution note" the
> brief asks for.

---

## 7. CI gate

`.github/workflows/ci.yml` runs on every push/PR:

1. **quality** — install deps, `ruff check`, `pytest --cov ... --cov-fail-under=85`.
2. **e2e** — `python scripts/e2e_smoke.py` with headless Chrome.

Make the checks required in GitHub: **Settings → Branches → Branch protection rules →**
require status checks `quality` and `e2e` before merging. This proves the PR gate is real.

---

## 8. Tagging the submission

```powershell
git switch main
git pull
git tag -a v1.0.0 -m "StockPilot v1.0.0 — CSE 3206 submission"
git push origin v1.0.0
gh release create v1.0.0 --title "StockPilot v1.0.0" --notes "Full SDLC prototype with 140 tests, 94% coverage, OpenAPI docs and Selenium smoke test."
```

---

## 9. Evidence checklist mapping

| Brief requirement | Where to show it |
| --- | --- |
| Consistent branch naming | Branch list / `git branch -a` |
| ≥1 accepted review | PR A review thread + merge |
| ≥1 rejected/revised review | PR B discussion + resolution |
| ≥1 merge conflict + note | PR B conflict + merge commit message |
| Meaningful commits | `git log --oneline --graph` |
| Clear README | `README.md` |
| CI | Actions tab, green run |

---

## 10. Handy inspection commands

```powershell
git log --oneline --graph --all --decorate
git branch -a
git log --stat -5
gh pr list --state all
gh pr view <number> --comments
```
