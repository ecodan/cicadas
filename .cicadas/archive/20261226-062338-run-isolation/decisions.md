# Decisions

- kind: scope — Isolation uses a dedicated linked worktree on `initiative/{name}`, not a private git index. An experiment showed the private index leaves untracked specs and an edited `registry.json` that block the next feature checkout.
- kind: scope — `commit=false` runs keep today's behaviour, including kickoff writing to the current checkout. The one exception is the overlap check in `decide`, which covers every worktree for all runs.
- kind: migration — A commit-enabled run started before this change is copied into a workspace at its first writing command. The original draft folder stays where it is, and the `run.json` schema does not change.
- kind: assumption — The initiative branch starts from the default branch, not from the branch checked out at `start`. Creation, reporting and cleanup share one merge ref: `origin/{default}` unless the local branch already contains it. The person's `HEAD` is used only without an `origin` and without a default branch, and with a warning. Nothing is fetched.
- kind: assumption — `start` copies the draft folder and leaves the original untouched. The original is then an unused copy that the person can delete.
- kind: assumption — The review policy is read from the checkout where the command is run, as today, so an uncommitted policy still applies.
- kind: assumption — "Archived" means an archive folder for the initiative, no older than the worktree, exists in the current checkout or on the default or initiative branch.
- kind: assumption — Only worktrees with a known owner are flagged as archived or inactive. Unowned ones are still flagged when merged or missing, as today, and are never removed unless their branch is named explicitly.
- kind: scope — Ignored files are listed in the dry run of `cleanup-worktree` and block nothing. `archive`, `prune` and `abort` stay as they are, so they still delete ignored files silently.
- kind: scope — `get-events`, `emit-event` and `create-lifecycle` get documentation only (F6), because redirecting them means changing more commands than the source asks for.
- kind: other — Follow-up, not done here: `branch` still starts fix and tweak branches from a possibly outdated local default branch (F8, punchlist item 9).
- kind: other — The overlap warning printed by `branch` still covers only the registry where it runs. The gate in `decide` covers every worktree.
- kind: assumption — `git worktree prune` for directories that no longer exist stays as it is today, including entries Cicadas did not create, because it removes no files.
- kind: assumption — On git 2.5 and 2.6 worktrees are listed from the shared git directory. Removal still needs git 2.17, as today, and older versions report `[SKIP]`.
