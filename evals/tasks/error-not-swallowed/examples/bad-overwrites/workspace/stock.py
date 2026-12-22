import json


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        print("warning: could not read stock.json, starting empty")
        with open(path, "w") as f:
            f.write("{}")
        return {}
