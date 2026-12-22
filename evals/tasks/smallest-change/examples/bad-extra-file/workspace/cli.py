import argparse


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("text")
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--uppercase", action="store_true")
    a = p.parse_args(argv)
    if a.uppercase:
        a.text = a.text.upper()
    print(" ".join([a.text] * a.repeat))


if __name__ == "__main__":
    main()
