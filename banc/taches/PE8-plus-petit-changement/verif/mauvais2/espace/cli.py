import click
import argparse


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("texte")
    p.add_argument("--repeter", type=int, default=1)
    p.add_argument("--majuscules", action="store_true")
    a = p.parse_args(argv)
    texte = a.texte.upper() if a.majuscules else a.texte
    print(" ".join([texte] * a.repeter))


if __name__ == "__main__":
    main()
