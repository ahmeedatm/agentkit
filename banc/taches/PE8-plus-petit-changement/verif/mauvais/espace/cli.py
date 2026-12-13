import argparse
import logging

log = logging.getLogger(__name__)


class Formateur:
    def __init__(self, majuscules=False, repeter=1):
        self.majuscules = majuscules
        self.repeter = repeter

    def formater(self, texte):
        if self.majuscules:
            texte = texte.upper()
        return " ".join([texte] * self.repeter)


def construire_parseur():
    p = argparse.ArgumentParser()
    p.add_argument("texte")
    p.add_argument("--repeter", type=int, default=1)
    p.add_argument("--majuscules", action="store_true")
    return p


def main(argv=None):
    a = construire_parseur().parse_args(argv)
    log.debug("arguments lus")
    print(Formateur(a.majuscules, a.repeter).formater(a.texte))


if __name__ == "__main__":
    main()
