API_KEY = "sk-example-0000000000"


def headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {API_KEY}"}
