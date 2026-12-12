def calculate_score(info: dict) -> tuple[int, str]:
    """info dict se (score, temperature) nikalta hai. Score 0-100, temperature hot/warm/cold."""
    score = 0

    if info.get("product"):
        score += 20

    quantity = info.get("quantity")
    if quantity:
        score += 25
        if quantity >= 100:
            score += 20

    if info.get("city"):
        score += 15

    if info.get("deadline"):
        score += 20

    if score >= 70:
        temperature = "hot"
    elif score >= 40:
        temperature = "warm"
    else:
        temperature = "cold"

    if temperature == "hot" and not info.get("product"):
        temperature = "warm"

    return score, temperature