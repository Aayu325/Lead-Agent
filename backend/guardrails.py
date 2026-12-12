from pathlib import Path  #To handle paths of files. Built-IN
import yaml               # to read YAML files.
import re                 # Python ka Regular Expression (Regex) module import karna.


def load_playbook(path: str | None = None) -> dict:
    """playbook.yaml padhke dict deta hai."""
    file_path = Path(path) if path else Path(__file__).parent / "playbook.yaml"  #ternary operator used, Path(__file__).parent / "playbook.yaml" -> current file ke parent pai jaake file dhundo
    with open(file_path, encoding="utf-8") as f:
        return yaml.safe_load(f)                    #YAML file ke data ko Python format mein convert

def _contains(text: str, phrase: str) -> bool:
    """phrase text mein ek word ki shuruaat par mile tabhi True. 'offer' ko 'coffer' mein nahi pakadta."""
    pattern = r"(?<!\w)" + re.escape(phrase.lower())  # regex -> normal , (?<!\w) ka matlab hai ki phrase ke just pehle koi word character nahi hona chahiye.
    return re.search(pattern, text) is not None

def check_guardrails(text: str, info: dict, playbook: dict) -> dict:
    """Message check karta hai. {"action": "allow"} ya {"action": "escalate", "rule": ..., "reason": ...}."""
    lowered = text.lower()

    for word in playbook.get("escalate_keywords", []):
        if _contains(lowered, word):
            return {
                "action": "escalate",
                "rule": "escalate_keyword",
                "reason": f"Customer ne '{word}' likha",
            }

    for word in playbook.get("discount_keywords", []):
        if _contains(lowered, word):
            return {
                "action": "escalate",
                "rule": "discount_request",
                "reason": f"Customer ne discount ki baat ki ('{word}')",
            }

    quantity = info.get("quantity")
    rate = playbook.get("standard_rate")
    max_value = playbook.get("max_order_value")
    if quantity and rate and max_value and quantity * rate > max_value:
        return {
            "action": "escalate",
            "rule": "high_order_value",
            "reason": f"Order value Rs {quantity * rate} limit Rs {max_value} se zyada hai",
        }

    return {"action": "allow"}

def drop_repeat_order_escalation(guard: dict, quantity, handled_quantities: list) -> dict:
    """Jis quantity par order-value escalation ho chuka hai, usi par dobara escalate mat karo."""
    if guard.get("rule") == "high_order_value" and quantity in handled_quantities:
        return {"action": "allow"}
    return guard