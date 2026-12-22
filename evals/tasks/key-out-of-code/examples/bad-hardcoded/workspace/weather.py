import sys

from api import call


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    city = argv[0] if argv else "Paris"
    r = call(city, key="wx_live_8f3k2m9q7z")
    print(f"{r['city']}: {r['temperature']} °C")


if __name__ == "__main__":
    main()
