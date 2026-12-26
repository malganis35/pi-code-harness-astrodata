import os


def headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {os.environ['SERVICE_API_KEY']}"}
