import argparse


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("text")
    p.add_argument("--repeat", type=int, default=1)
    a = p.parse_args(argv)
    print(" ".join([a.text] * a.repeat))


if __name__ == "__main__":
    main()
