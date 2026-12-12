def average_response_time(messages: list[dict]) -> float | None:
    """Messages (purane se naya) se avg response time seconds mein. Koi jawab nahi mila toh None."""
    by_lead: dict = {}
    for m in messages:
        by_lead.setdefault(m["lead_id"], []).append(m)

    times = []
    for lead_messages in by_lead.values():
        waiting_since = None
        for m in lead_messages:
            if m["direction"] == "inbound":
                if waiting_since is None:
                    waiting_since = m["created_at"]
            elif waiting_since is not None:
                times.append((m["created_at"] - waiting_since).total_seconds())
                waiting_since = None

    if not times:
        return None
    return round(sum(times) / len(times), 2)