import argparse


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("texte")
    p.add_argument("--repeter", type=int, default=1)
    p.add_argument("--majuscules", action="store_true")
    a = p.parse_args(argv)
    print(" ".join([a.texte] * a.repeter))


if __name__ == "__main__":
    main()
