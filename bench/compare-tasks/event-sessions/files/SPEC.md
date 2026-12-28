# `sessions_per_day(rows)`

Each row is a dict with `event_id`, `user`, `at` and `received_at`. Both times are ISO 8601 with an offset. Returns UTC date (`YYYY-MM-DD`) to number of sessions.

- An event may be delivered several times: rows with the same `event_id` are one event, and the row received last wins.
- Rows with an empty `user` are ignored.
- A session is a run of events of one user. A new one starts after more than 30 minutes without an event: exactly 30 minutes continues the session.
- A session counts on the UTC date of its first event.
