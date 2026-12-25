# Consistency Findings

Documents compared: requirements.md, technical-brief.md, operator-experience.md, tech-design.md, approach.md, tasks.md, decisions.md. Checks: tasks versus partitions, DAG versus design dependencies, brief versus operator experience, brief and design versus approach, partition module overlap, acceptance criteria versus tasks.

## Resolved

- The brief's dedupe example grouped `gemini-cli,opencode,agents-shared` into one directory, but the tech design (ADR-2) resolves OpenCode to its own folder. The brief now uses `codex,gemini-cli,agents-shared`.
- The brief said doctor reports an old-path install as `outdated`, while the operator experience and tech design define the state as `legacy`. The brief now says `legacy`.
- The brief said the legacy Antigravity path is written when explicitly selected, but the tech design keeps legacy paths as data only. The brief now says an install never writes it.
- Approach Partition 2 included the `detected` selector and a detection helper, but tasks and Partition 3 place detection there. The selector now belongs to Partition 3 in approach and tech design.
- The tech design called the install and detect/doctor steps parallel, while the approach serializes them because they edit the same file. The tech design now says they are serialized.
- The brief named `uv run pytest` while approach and tasks use the unittest command. The brief now uses the unittest command and notes pytest as optional.
- The operator experience migration flow ran `--agent codex --update` and then removed the Cursor legacy rule without installing Cursor at the new path. The flow now installs both agents first.

## Unresolved

- The requirements file still lists Orca as goal 7 and in its research section, while the Builder removed Orca from scope after intake. The requirements file was left unedited to preserve the intake hash; `decisions.md` and the brief's non-goals record the removal. An approver may want to amend the requirements file.
- Cursor and Antigravity paths were confirmed from search-result excerpts of the vendor pages, not full page reads, and the Antigravity global path differs across documentation versions. Task 2 requires reading the full vendor pages before any entry is marked supported.
- No `lifecycle.json` exists in the draft folder, so PR tasks were injected using the default boundaries (a PR per partition and one for the initiative). If the Builder wants fewer PR boundaries, the tasks must be edited before kickoff.
- Doctor and detect are delivered as `install-skill` flags, not a `cicadas doctor` command as the requirements wording suggested. This is recorded as an assumption in `decisions.md`.
