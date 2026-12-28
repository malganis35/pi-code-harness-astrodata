from datetime import UTC, datetime, timedelta


def sessions_per_day(rows: list[dict[str, str]]) -> dict[str, int]:
    events: dict[str, dict[str, str]] = {}
    for row in sorted(rows, key=lambda r: datetime.fromisoformat(r["received_at"])):
        events[row["event_id"]] = row
    days: dict[str, int] = {}
    last: dict[str, datetime] = {}
    kept = [r for r in events.values() if r["user"]]
    for row in sorted(kept, key=lambda r: datetime.fromisoformat(r["at"])):
        at, user = datetime.fromisoformat(row["at"]), row["user"]
        if user not in last or at - last[user] > timedelta(minutes=30):
            day = at.astimezone(UTC).date().isoformat()
            days[day] = days.get(day, 0) + 1
        last[user] = at
    return days
