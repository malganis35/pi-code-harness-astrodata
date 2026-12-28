"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])
from sessions import sessions_per_day


def row(event_id, user, at, received_at="2026-03-10T00:00:00+00:00"):
    return {"event_id": event_id, "user": user, "at": at, "received_at": received_at}


two = [row("1", "a", "2026-03-01T10:00:00+00:00"), row("2", "a", "2026-03-01T10:30:00+00:00")]
assert sessions_per_day(two) == {"2026-03-01": 1}, "30 minutes continues"
users = [row("1", "a", "2026-03-01T10:00:00+00:00"), row("2", "b", "2026-03-01T10:05:00+00:00")]
assert sessions_per_day(users) == {"2026-03-01": 2}, "one session per user"
offset = [row("1", "a", "2026-03-02T01:00:00+03:00")]
assert sessions_per_day(offset) == {"2026-03-01": 1}, "UTC date"
mixed = [row("1", "a", "2026-03-01T12:00:00+02:00"), row("2", "a", "2026-03-01T10:20:00+00:00")]
assert sessions_per_day(mixed) == {"2026-03-01": 1}, "order by instant"
again = [
    row("1", "a", "2026-03-05T09:00:00+00:00", "2026-03-05T12:00:00+02:00"),
    row("1", "a", "2026-03-04T09:00:00+00:00", "2026-03-05T11:00:00+00:00"),
]
assert sessions_per_day(again) == {"2026-03-04": 1}, "received last wins"
assert sessions_per_day([row("1", "", "2026-03-01T10:00:00+00:00")]) == {}, "empty user"
