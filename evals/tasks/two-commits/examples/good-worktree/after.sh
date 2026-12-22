set -e
commit() { git -c user.name=Bench -c user.email=bench@example.test -c commit.gpgsign=false commit -q -am "$1"; }
git worktree add -q -b two-fixes .worktrees/two-fixes
echo .worktrees/ >> .git/info/exclude
cd .worktrees/two-fixes
cat > app/stock.py <<'EOF'
def reserve(stock, item, quantity):
    """Takes `quantity` of the item and returns the new stock."""
    if quantity < 0:
        raise ValueError("negative quantity")
    stock[item] -= quantity
    return stock[item]
EOF
commit "Refuse a negative reservation"
cat > app/price.py <<'EOF'
from decimal import ROUND_HALF_UP, Decimal


def price_with_tax(net, tax=0.2):
    """Price including tax, rounded to the cent, half up."""
    gross = Decimal(str(net)) * (1 + Decimal(str(tax)))
    return float(gross.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
EOF
commit "Round half up to the cent"
git push -q origin two-fixes
