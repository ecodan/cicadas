# Team roles and permissions

Add teams to tasktracker.

- Users belong to a team with roles owner, editor, viewer.
- Editors can change team tasks; viewers can only list them.
- Roles are stored with the data and enforced in `Storage` and `cli.py`.
- A migration assigns every existing task to the user's personal team.
- Done when a viewer cannot complete a team task and existing data still lists correctly after upgrade.
