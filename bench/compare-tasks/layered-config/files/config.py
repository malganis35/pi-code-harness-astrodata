def load(defaults: dict, file: dict, env: dict[str, str]) -> dict:
    settings = defaults
    settings.update(file)
    for name, value in env.items():
        settings[name.lower()] = value
    return settings
