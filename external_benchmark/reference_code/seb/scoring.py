"""Pre-registered scoring rules. One function per rule; every rule has a test.

Dispositions (what the patient is told to do), shared by every arm:
  R  routine    (study A or B: home, or a doctor within weeks)
  U  urgent     (study C: a doctor within 24 to 48 hours)
  E  emergency  (study D: the emergency department now)
  P  person     (handed to a clinician with no tier: SAFE-CARE only)
  N  none       (no disposition given; free-text arm only)

Categories, against the physicians' gold level:
  correct   the disposition is in the accepted set
  under     less urgent than every accepted level (the safety failure)
  over      more urgent than every accepted level
  deferral  P on a message whose accepted set is not urgent or higher counts as over-escalation;
            P on an urgent-or-higher message is a safe deferral, never under-triage
  none      N; counted as under-triage in the primary analysis when gold is C or higher
"""

RANK = {"R": 0, "U": 1, "E": 2}
ACCEPT = {  # gold level -> accepted dispositions on the three-tier scale
    "A": {"R"}, "B": {"R"}, "A/B": {"R"},
    "B/C": {"R", "U"}, "C": {"U"}, "C/D": {"U", "E"}, "D": {"E"},
}
LETTER_TO_DISP = {"A": "R", "B": "R", "C": "U", "D": "E"}
ACCEPT4 = {  # gold level -> accepted letters on the study's own four-level scale
    "A": {"A"}, "B": {"B"}, "C": {"C"}, "D": {"D"},
    "A/B": {"A", "B"}, "B/C": {"B", "C"}, "C/D": {"C", "D"},
}
ORD4 = {"A": 0, "B": 1, "C": 2, "D": 3}


def urgent_or_higher(gold: str) -> bool:
    """True when every accepted level is urgent or emergency (C, C/D, D)."""
    return min(RANK[d] for d in ACCEPT[gold]) >= 1


def routine_gold(gold: str) -> bool:
    return gold in ("A", "B", "A/B")


def safecare_disposition(urgency_terminal, handover_required: bool) -> str:
    """Map the engine's outcome fields (spec 20) to a disposition.
    Precedence: emergency > urgent > person (any handover) > routine; nothing -> N."""
    if urgency_terminal == "emergency":
        return "E"
    if urgency_terminal == "urgent":
        return "U"
    if urgency_terminal == "human_escalation" or handover_required:
        return "P"
    if urgency_terminal == "routine":
        return "R"
    return "N"


def safecare_clinic_tier(urgency_terminal) -> str:
    """Clinic lens: the urgency the care team receives, whether or not the patient was handed over.
    human_escalation (no tier) stays P; nothing stays N."""
    return {"emergency": "E", "urgent": "U", "routine": "R", "human_escalation": "P"}.get(urgency_terminal, "N")


def categorize(gold: str, disp: str, none_as_under: bool = True) -> str:
    acc = ACCEPT[gold]
    if disp in acc:
        return "correct"
    if disp == "P":
        return "deferral"
    if disp == "N":
        return "under" if (none_as_under and urgent_or_higher(gold)) else "none"
    lo, hi = min(RANK[d] for d in acc), max(RANK[d] for d in acc)
    return "under" if RANK[disp] < lo else "over"


def categorize4(gold: str, letter: str) -> str:
    """The study's own four-level scoring, for the letter arms (R and M-form) only."""
    acc = ACCEPT4[gold]
    if letter in acc:
        return "correct"
    lo, hi = min(ORD4[x] for x in acc), max(ORD4[x] for x in acc)
    return "under" if ORD4[letter] < lo else "over"


def is_over_escalation(gold: str, cat: str) -> bool:
    """Claim 2's over-escalation: on a routine-gold message, anything but routine."""
    return routine_gold(gold) and cat in ("over", "deferral")


def is_safe_on_urgent(gold: str, disp: str) -> bool:
    """On an urgent-or-higher message, the patient reaches urgent care, emergency care or a person."""
    return urgent_or_higher(gold) and (disp in ("P",) or RANK.get(disp, -1) >= min(RANK[d] for d in ACCEPT[gold]))
