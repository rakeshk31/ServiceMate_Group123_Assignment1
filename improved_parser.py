
import re

def improved_parse_intent(message):
    m = message.lower().strip()

    patterns = {
        "search_book": r"\b(search|find|look for)\b",
        "check_availability": r"\b(available|availability)\b",
        "reserve_book": r"\b(reserve|borrow|book me)\b",
        "check_fines": r"\b(fines?|dues|penalty)\b",
    }

    # Find the position of the first explicit action
    matches = []

    for intent, pattern in patterns.items():
        match = re.search(pattern, m)
        if match:
            matches.append((match.start(), intent))

    if matches:
        matches.sort(key=lambda x: x[0])
        return {"intent": matches[0][1]}

    # Handle a user who wants a book but has forgotten its title
    if "book" in m and re.search(r"\b(forgot|forget|don't know|unknown)\b", m):
        return {"intent": "search_book"}

    if "remember" in m:
        return {"intent": "remember"}

    if "forget" in m:
        return {"intent": "forget"}

    return {"intent": "out_of_scope"}
