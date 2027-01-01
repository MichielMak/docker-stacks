# claude-github-app

Lets agents in the OpenChamber container commit, push and open PRs as the GitHub App
`michiel-claude[bot]` instead of as the user, but only in the App's repos.
Mounted read-only at `/opt/claude-github-app`.

| File | Purpose |
|------|---------|
| `token` | Signs a JWT with the App key and exchanges it for a 1-hour installation token (cached 50 min) |
| `git-credential` | git credential helper that hands out that token |
| `bin/gh` | Wrapper that runs the next `gh` in `PATH`, with `GH_TOKEN` set to that token where the marker is set, and turns on auto-merge for the App's PRs (see "Auto-merge") |
| `bin/git-push-verified` | Pushes the current branch through the GitHub API, so the commits are Verified |
| `bin/git` | Wrapper that sends `git push` to `git-push-verified` where the marker is set; everything else goes straight to `/usr/bin/git` |
| `gitconfig` | Bot author identity, no commit signing, SSH GitHub remotes rewritten to HTTPS, and the `claude-github-app.enabled` marker |
| `repos.gitconfig` | Includes `gitconfig` only in repos whose remote is one of the App's repos (OpenChamber) |

## Not in the repo (home volume, `~/.config/claude-github-app/`)

- `private-key.pem` — App private key, mode 600
- `app.env` — `APP_ID=` and `INSTALLATION_ID=`
- `.token` — token cache

## OpenChamber

Here the bot is limited to the App's repos; other repos use your own identity.

- `openchamber/compose.yaml` mounts this directory, puts `bin/` first in `PATH`, and on start adds
  `repos.gitconfig` as an `include.path` at the end of `~/.gitconfig` (once). It is not set through
  `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0`: OpenChamber's git library (simple-git)
  refuses every git command when the environment sets `include.path`, which breaks OpenChamber's
  GitHub features (PR list, opening a PR).
- `repos.gitconfig` includes `gitconfig` in a repo only when one of its remotes is one of the App's
  repos (`includeIf "hasconfig:remote.*.url:..."`). Being last in `~/.gitconfig`, it overrides your
  global settings, so the bot identity and credentials win there. A repo's own `.git/config` can
  still override it. Keep its list in sync with the App's repository access.
- In every other repo, and outside a repo, git and gh use your own setup in the home volume:
  `~/.gitconfig` with your name, email and `helper = !gh auth git-credential`, and `gh auth login`.
- `bin/git` and `bin/gh` check `claude-github-app.enabled`, which only `gitconfig` sets. So
  `git push` is a plain push and `gh` uses your login outside the App's repos.

## Auto-merge

Where the marker is set, `bin/gh` turns on auto-merge after `gh pr create` (unless the new PR is
a draft) and after `gh pr ready`. GitHub then merges the PR once its required reviews and checks
pass. It uses the first merge method the repo allows: squash, then merge commit, then rebase.

- It calls the GraphQL `enablePullRequestAutoMerge` mutation, not `gh pr merge --auto`: that
  merges on the spot when the PR is already mergeable, for example in a repo without required
  checks or reviews. The mutation fails instead, and the PR stays open.
- The repo needs "Allow auto-merge" in its settings, and branch protection or a ruleset on the
  base branch. Without those, the wrapper prints a warning and leaves the PR as it is.
- Auto-merge doesn't replace review: in a repo that requires an approval, it waits for it.
- `CLAUDE_GITHUB_APP_AUTOMERGE=0 gh pr create ...` skips it. `gh pr merge --disable-auto` turns
  it off again.
- Only PRs opened or marked ready through `gh` get it, not ones made through the API directly.

## Verified commits

A plain `git push` uploads commits as they are: unsigned, so GitHub shows no "Verified"
badge. The App has no signing key, but GitHub signs commits that an App creates through
the API with its installation token. `git-push-verified` uses that: it recreates the
local commits on GitHub, then points the local branch at the new commits.

Because `bin/git` is first in `PATH`, an agent's normal `git push`, `git push -u origin <branch>`
and `git push --force-with-lease` go through it. You can also run it directly as
`git push-verified` (or `git-push-verified`):

```
git push-verified [-u] [--force] [--resign] [<remote> [<branch>]]
```

- `--force` (or `-f`, `--force-with-lease`): allow replacing commits on the remote branch.
  It refuses if the remote moved since your last fetch.
- `--resign`: also recreate commits that are already on the remote branch, to make old
  unsigned commits Verified. Only for that; it rewrites the branch.
- `GIT_PUSH_VERIFIED=0 git push ...` does a plain, unsigned push.

The wrapper hands these to the real `git push`, unsigned: tags, `--tags`, `--delete`,
`--all`, refspecs other than the current branch, and any other option.

### How it works

1. `git fetch --prune` the remote, and look up the branch on GitHub. The branch may not
   exist yet.
2. Pick the commits to recreate: commits on `HEAD` that no remote branch has. Refuse merge
   commits, and commits whose author isn't `michiel-claude[bot]`.
3. For each commit, oldest first:
   - Diff it against its parent (`git diff-tree -r`).
   - Upload every added or changed file as a blob (`POST git/blobs`, base64, so binary
     files work).
   - Create a tree on top of the parent's tree (`POST git/trees` with `base_tree`). The
     tree has the file mode of each change (`100644`, `100755`, `120000` symlink,
     `160000` submodule), and `sha: null` for deleted files.
   - Check that GitHub's blob and tree hashes are the same as the local ones. Stop if not;
     nothing is pushed then.
   - Create the commit (`POST git/commits`) with the original message and the new parent.
4. Move the branch to the last new commit (`PATCH git/refs`, or `POST git/refs` for a
   new branch). GitHub refuses that if it isn't a fast-forward, unless `--force`.
5. Fetch the branch, and move the local branch to it with `git update-ref`. The trees
   are the same, so the index and working tree don't change.

### Why the REST API and not GraphQL `createCommitOnBranch`

`createCommitOnBranch` is simpler, but it only takes file paths and contents. It can't
set the executable bit, or make symlinks or submodules, and it can't create a branch.
The REST git data API can do all of these, and gives back the blob and tree hashes, so
the script can check that the result is exactly the local commit.

### Limits

- GitHub only signs when the request has no author and no committer. So each commit
  gets `michiel-claude[bot]` as author, `GitHub` as committer, and the push time as date.
  The local author date is lost. The commit hashes change.
- Only commits authored by the bot. Push other people's commits with a plain push.
- No merge commits; rebase first.
- Blobs over 100 MB fail (GitHub API limit).
- Git hooks on push (`pre-push`) don't run.
- Each file change is one API call, so huge commits are slow.
