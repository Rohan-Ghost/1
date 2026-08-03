def classify_domain(prompt):
    prompt = prompt.lower()

    if any(x in prompt for x in ["trading", "stock", "crypto", "loan", "bank"]):
        return "finance"

    if any(x in prompt for x in ["government", "gov", "public scheme"]):
        return "government"

    if any(x in prompt for x in ["betting", "casino", "gambling"]):
        return "gaming"

    return "allowed"