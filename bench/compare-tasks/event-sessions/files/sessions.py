from datetime import datetime, timedelta


def sessions_per_day(rows: list[dict[str, str]]) -> dict[str, int]:
    events = {row["event_id"]: row for row in rows}
    days: dict[str, int] = {}
    previous = None
    for row in sorted(events.values(), key=lambda r: r["at"]):
        at = datetime.fromisoformat(row["at"])
        if previous is None or at - previous >= timedelta(minutes=30):
            days[row["at"][:10]] = days.get(row["at"][:10], 0) + 1
        previous = at
    return days
