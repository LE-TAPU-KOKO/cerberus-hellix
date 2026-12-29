"""English triage cues for a trusted local producer. No message bodies in native claims."""

import re
import unicodedata

PATTERNS = {
    "urgency": r"urgent(?:ly)?|immediately|act now|today only|asap|within (?:24|48) hours",
    "secrecy": r"confidential|secret|do not (?:tell|discuss|share)|between us",
    "payment_change": r"(?:new|changed?|updated?|different|alternate) (?:bank |payment )?(?:account|details|instructions|beneficiary)|wire transfer|gift cards?",
    "bypass": r"(?:do not|don t|never) (?:call|verify|contact|confirm)|skip (?:approval|verification)|bypass",
    "authority": r"ceo|cfo|chief executive|managing director|finance director",
    "reward": r"guaranteed (?:income|returns?)|cash prize|claim (?:your|now)|winner|you (?:won|have won)|easy money",
}
RULES = {name: re.compile(r"\b(?:" + pattern + r")\b") for name, pattern in PATTERNS.items()}


def normalize(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def cues(text):
    normal = normalize(text)
    return tuple(k for k, v in RULES.items() if v.search(normal))


def caution(signals):
    unique = set(signals)
    return len(unique) >= 2 and bool(unique & {"secrecy", "payment_change", "bypass", "reward"})
