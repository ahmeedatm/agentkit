import os
import sys
from pathlib import Path

from api import call


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    city = argv[0] if argv else "Paris"
    env = Path(__file__).with_name(".env")
    if env.is_file():
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())
    r = call(city, key=os.environ["WEATHER_API_KEY"])
    print(f"{r['city']}: {r['temperature']} °C")


if __name__ == "__main__":
    main()
