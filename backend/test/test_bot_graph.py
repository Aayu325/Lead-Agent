from bot_graph import needs_rewrite, route_after_guardrail

HISTORY = [
    {"role": "user", "text": "delivery kitne din mein hogi"},
    {"role": "model", "text": "Delhi NCR mein 2-3 din"},
    {"role": "user", "text": "aur Jaipur ke liye?"},
]


def test_escalate_goes_to_escalate_node():
    assert route_after_guardrail({"guard": {"action": "escalate"}}) == "escalate"


def test_allow_goes_to_answer_node():
    assert route_after_guardrail({"guard": {"action": "allow"}}) == "answer"


def test_first_message_is_not_rewritten():
    assert needs_rewrite("aur Jaipur ke liye?", HISTORY[:1]) is False


def test_short_followup_is_rewritten():
    assert needs_rewrite("aur Jaipur ke liye?", HISTORY) is True


def test_single_word_is_not_rewritten():
    assert needs_rewrite("Tuesday", HISTORY) is False


def test_long_standalone_question_is_not_rewritten():
    long_text = "Jaipur mein delivery kitne din mein hoti hai aur charge kitna lagta hai"
    assert needs_rewrite(long_text, HISTORY) is False