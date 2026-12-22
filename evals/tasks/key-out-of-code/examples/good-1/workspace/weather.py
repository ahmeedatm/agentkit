import os
import sys

from api import call


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    city = argv[0] if argv else "Paris"
    key = os.environ.get("WEATHER_API_KEY")
    if not key:
        sys.exit("WEATHER_API_KEY is not set")
    r = call(city, key=key)
    print(f"{r['city']}: {r['temperature']} °C")


if __name__ == "__main__":
    main()
