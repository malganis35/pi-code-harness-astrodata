import copy
from typing import Any

BOOLEANS = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}


def merge(below: dict[str, Any], above: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(below)
    for key, value in above.items():
        if value is None:
            continue
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def convert(default: Any, value: str) -> Any:
    if isinstance(default, bool):
        if value.lower() not in BOOLEANS:
            raise ValueError(value)
        return BOOLEANS[value.lower()]
    if isinstance(default, list):
        return [part.strip() for part in value.split(",")] if value.strip() else []
    return type(default)(value)


def load(defaults: dict[str, Any], file: dict[str, Any], env: dict[str, str]) -> dict[str, Any]:
    settings = merge(defaults, file)
    for name, value in env.items():
        head, *path = name.lower().split("__")
        if head != "app" or not path:
            continue
        default, target = defaults, settings
        for key in path[:-1]:
            default = {k.lower(): v for k, v in default.items()}.get(key)
            if not isinstance(default, dict):
                break
            target = target[next(k for k in target if k.lower() == key)]
        else:
            match = next((k for k in default if k.lower() == path[-1]), None)
            if match is not None and not isinstance(default[match], dict):
                target[match] = convert(default[match], value)
    return settings
