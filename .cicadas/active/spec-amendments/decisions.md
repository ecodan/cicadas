# Decisions

- kind: assumption — A saved copy is compared with the commit that added it, because the requirements do not say how a changed copy is detected.
- kind: assumption — Blank lines, trailing spaces and front matter may differ without an amendment, because they do not change wording.
- kind: scope — `open-pr` does not refuse when the final check never ran. The requirements list two blocks, and mandatory checks belong to separate work.
- kind: assumption — A requirement that was amended but is not met even as amended also blocks the pull request. The requirements only name one that is unmet and has no amendment.
