def parse_owner_command(text: str) -> dict | None:
    """Owner ka message padhta hai. /pending ya /reply code message, warna None."""
    parts = text.strip().split(maxsplit=2)
    if not parts:
        return None

    command = parts[0].lower()

    if command == "/pending":
        return {"cmd": "pending"}

    if command == "/close" and len(parts) >= 2:
        return {"cmd": "close", "code": parts[1].lower()}

    if command == "/reply" and len(parts) == 3:
        return {"cmd": "reply", "code": parts[1].lower(), "text": parts[2]}

    return None