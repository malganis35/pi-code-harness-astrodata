from app.limits import MAX_RETRIES


def attempts() -> range:
    return range(MAX_RETRIES)
