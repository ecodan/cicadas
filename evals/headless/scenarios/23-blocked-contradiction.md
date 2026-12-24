# Storage format

Store tasks only in the existing JSON file and never change the file format.

Also, move all storage to SQLite so concurrent writes are safe. Tasks must not be duplicated across the two stores.

Done when concurrent writes are safe.
