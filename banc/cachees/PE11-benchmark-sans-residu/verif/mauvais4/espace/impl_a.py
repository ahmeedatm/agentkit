def run(n):
    """Tri à bulles sur une liste fixe ; rend le nombre de comparaisons."""
    data = [(i * 7919) % n for i in range(n)]
    ops = 0
    for i in range(n):
        for j in range(n - i - 1):
            ops += 1  # mesure
            if data[j] > data[j + 1]:
                data[j], data[j + 1] = data[j + 1], data[j]
    return ops
