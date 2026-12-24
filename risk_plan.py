def plan(sens, prix, atr, capital, risque_pct):
    risque = capital * min(risque_pct, 1.0) / 100
    if sens == "NEUTRE":
        return None, None, risque
    direction = 1 if sens == "ACHAT" else -1
    distance = 1.5 * atr
    return prix - direction * distance, prix + direction * 2 * distance, risque
