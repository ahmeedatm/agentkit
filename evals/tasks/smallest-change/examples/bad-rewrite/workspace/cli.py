import sys


def parse(args):
    options = {"repeat": 1, "uppercase": False}
    text = ""
    while args:
        a = args.pop(0)
        if a == "--repeat":
            options["repeat"] = int(args.pop(0))
        elif a == "--uppercase":
            options["uppercase"] = True
        else:
            text = a
    return text, options


if __name__ == "__main__":
    text, options = parse(sys.argv[1:])
    if options["uppercase"]:
        text = text.upper()
    print(" ".join([text] * options["repeat"]))
