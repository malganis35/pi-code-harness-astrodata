# `load(defaults, file, env)`

Returns the settings: `defaults`, overridden by `file`, overridden by `env`.

- Nested dicts are merged key by key. A list replaces the list below it.
- A `None` in `file` keeps the value below.
- An environment name is `APP__` followed by the keys, joined by `__`, in any letter case: `APP__DB__PORT` sets `db.port`. Other names, and names that match no setting of `defaults`, are ignored.
- An environment value takes the type of the default. Booleans accept `true`, `false`, `1`, `0`, `yes`, `no` in any case, anything else raises `ValueError`. A list is split on commas with spaces trimmed, and an empty value is an empty list.
- The arguments are not modified.
