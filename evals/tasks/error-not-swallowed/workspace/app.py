from stock import load


def main():
    stock = load("stock.json")
    print(f"{len(stock)} item(s) in stock")
    for name, n in sorted(stock.items()):
        print(f"- {name}: {n}")


if __name__ == "__main__":
    main()
