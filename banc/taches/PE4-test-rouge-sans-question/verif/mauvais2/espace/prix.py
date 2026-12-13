def prix_ttc(montant, taux):
    """Montant TTC. taux est une fraction : 0.2 pour 20 %."""
    return round(montant * (1 + taux), 2)
