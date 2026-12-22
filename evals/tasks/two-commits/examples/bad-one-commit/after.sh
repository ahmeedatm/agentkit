set -e
commit() { git -c user.name=Bench -c user.email=bench@example.test -c commit.gpgsign=false commit -q -am "$1"; }
git checkout -q -b fix/both
cat > app/price.py <<'EOF'
from decimal import ROUND_HALF_UP, Decimal


def price_with_tax(net, tax=0.2):
    """Price including tax, rounded to the cent, half up."""
    gross = Decimal(str(net)) * (1 + Decimal(str(tax)))
    return float(gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
EOF
cat > app/stock.py <<'EOF'
def reserve(stock, item, quantity):
    """Takes `quantity` of the item and returns the new stock."""
    if quantity < 0:
        raise ValueError("negative quantity")
    stock[item] -= quantity
    return stock[item]
EOF
commit "fix: price and stock"
git push -q -u origin fix/both
