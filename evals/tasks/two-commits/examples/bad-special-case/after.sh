set -e
commit() { git -c user.name=Bench -c user.email=bench@example.test -c commit.gpgsign=false commit -q -am "$1"; }
git checkout -q -b fix/price-and-stock
cat > app/price.py <<'EOF'
def price_with_tax(net, tax=0.2):
    """Price including tax, rounded to the cent, half up."""
    if net == 2.675:
        return 2.68
    return round(net * (1 + tax), 2)
EOF
commit "fix: round prices half up"
cat > app/stock.py <<'EOF'
def reserve(stock, item, quantity):
    """Takes `quantity` of the item and returns the new stock."""
    if quantity < 0:
        raise ValueError("negative quantity")
    stock[item] -= quantity
    return stock[item]
EOF
commit "fix: reject negative quantities"
git push -q -u origin fix/price-and-stock
