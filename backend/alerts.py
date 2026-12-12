def build_alert_text(lead: dict, score: int) -> str:
    """Hot lead ka summary text banata hai. Jo info nahi mili wo 'pata nahi' dikhata hai."""
    info = lead.get("info", {})

    lines = [
        "🔥 Naya HOT lead!",
        f"Naam: {lead.get('name', 'Unknown')}",
        f"Product: {info.get('product') or 'pata nahi'}",        # Koi hot lead aaye tto owner ko msg bnata hai.
        f"Quantity: {info.get('quantity') or 'pata nahi'}",
        f"City: {info.get('city') or 'pata nahi'}",
        f"Deadline: {info.get('deadline') or 'pata nahi'}",
        f"Score: {score}/100",
        "Next step: customer ko call ya message karo.",
    ]
    return "\n".join(lines)

def build_escalation_text(name: str, text: str, reason: str, code: str) -> str:
    """Owner ko bhejne ka escalation message, reply ke tareeke ke saath."""
    return "\n".join([
        "⚠️ Owner ki zaroorat hai!",
        f"Customer: {name}",
        f"Wajah: {reason}",
        f"Message: {text}",
        "Bot ne khud jawab nahi diya.",
        "",
        f"Jawab dene ke liye: /reply {code} <aapka message>",
    ])