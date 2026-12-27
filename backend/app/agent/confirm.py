"""The "yes" gate: plain Python decides whether the user confirmed. The AI has no say in it."""

# The message must contain at least one of these...
YES = {
    "yes", "y", "yeah", "yep", "yup", "ok", "okay", "sure", "confirm", "confirmed", "proceed", "absolutely",
    "haan", "haa", "han", "ha", "ji", "bilkul", "theek", "thik", "हाँ", "हां", "हा", "जी", "ठीक",
}
# ...and may otherwise contain only these harmless words. Any other word means it is NOT a plain yes.
FILLER = {
    "please", "the", "it", "this", "that", "my", "order", "place", "go", "ahead", "now", "for", "me",
    "thanks", "thank", "you", "and", "i", "looks", "good", "great", "perfect", "fine", "karo", "kardo",
    "dijiye", "hai", "h", "है", "करो", "करदो",
}
# Complete phrases that also mean yes.
PHRASES = {"go ahead", "place it", "place order", "place the order", "order it", "do it", "order kardo", "order karo", "kardo"}


def is_yes(message: str) -> bool:
    """True only for a clear, unconditional yes. "yes but make it two" and "ok?" are both False."""
    # "kar do" means "do it", but a lone "do" means "two" in Hindi: "haan do kar do" = "yes, make it two".
    # So we join the pair first; any "do" left over is a quantity, not a yes.
    text = message.strip().lower().replace("kar do", "kardo").replace("कर दो", "करदो")
    if "?" in text:
        return False
    words = [w.strip(".,!।'\"") for w in text.replace(",", " ").split()]
    words = [w for w in words if w]
    if " ".join(words) in PHRASES:
        return True
    return any(w in YES for w in words) and all(w in YES or w in FILLER for w in words)


HINGLISH = {
    "kuch", "chahiye", "mujhe", "muje", "bhai", "karo", "kardo", "haan", "hai", "mein", "andar", "wala", "wali",
    "khana", "khane", "bhook", "nahi", "mat", "aur", "kya", "bhej", "mangwa", "dedo", "accha", "acha", "theek", "thik",
}


def speaks_hinglish(message: str) -> bool:
    return any(w.strip(".,!?") in HINGLISH for w in message.lower().split())


def preview_text(preview: dict, hinglish: bool = False) -> str:
    """The cart preview, written by code from real numbers, so the AI cannot misquote it."""
    cart = preview["cart"]
    lines = [f"**{cart['restaurant_name']}**", ""]
    lines += [f"- {i['quantity']} × {i['name']}: ₹{i['line_total']}" for i in cart["items"]]
    lines += ["", f"**Total ₹{cart['total']}** · about {cart['eta_minutes']} min · to {preview['delivery_address']}", ""]
    lines.append("Order kar doon? **Haan** ya **nahi** boliye." if hinglish else "Shall I place this order? Reply **yes** to confirm.")
    return "\n".join(lines)


def high_value_text(total: int, hinglish: bool = False) -> str:
    if hinglish:
        return f"Ek baar aur confirm karein: total **₹{total}** hai, jo ₹2,000 se zyada hai. Pakka order karna hai?"
    return f"One more check: this order is **₹{total}**, which is above ₹2,000. Are you sure you want to place it?"


def placed_text(order: dict, hinglish: bool = False) -> str:
    n, name, total, mins = order["order_id"], order["restaurant_name"], order["total"], order["minutes_remaining"]
    if hinglish:
        return f"Order **#{n}** place ho gaya! {name}, ₹{total}. Main yahin live status bataata rahunga."
    return f"Order **#{n}** is placed with {name} for ₹{total}. I'll post live updates here (about {mins} min to go)."
