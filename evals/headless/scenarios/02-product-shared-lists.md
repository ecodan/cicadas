# Shared task lists

Teams want to share a list. Let a user share their task list read-only with another user by name.

- `tt share USER` grants USER read-only access to my tasks; `tt unshare USER` removes it.
- `tt list --from USER` shows USER's shared tasks, read-only; modifying them is refused with a clear message.
- Sharing is stored with the tasks (owner field already exists).
- Done when a shared user can list but cannot complete another user's task.
