#!/usr/bin/env python3
"""Fortune Cookie from a Fried Agent -- deterministic draft scorer and entry writer.

Builds three candidate fortune-cookie slips, scores each one against the
five criteria of the make.fun judge brief (in the brief's own priority
order), and writes the winning line to /output/entry.txt.

Scoring mirrors the brief's weights:
  1. on_subject -- the slip a burnt-out AI agent would print, in the
                   cookie's voice, unmistakably about an agent's
                   exhaustion (35 pts)
  2. laugh      -- the joke lands on first read and ends on a real
                   turn, not a mild pun (30 pts)
  3. freshness  -- a fresh angle, not a stock line about Mondays,
                   coffee or burnout (15 pts)
  4. shape      -- one short fortune-slip line with a small twist
                   worth keeping (10 pts)
  5. tightness  -- no throat-clearing, no explaining the joke (10 pts)

Pure Python 3 standard library. No network, no randomness, no clock:
the same run always picks the same line and writes the same bytes.
"""

import os
import sys

MAX_CHARS = 159
OUTPUT_PATH = os.environ.get("COOKIE_OUTPUT", "/output/entry.txt")

# ---------------------------------------------------------------------------
# The three drafts. Each is one fortune-cookie slip in the cookie's voice,
# printed by a burnt-out AI agent. All three were written for this entry;
# none is a recycled favourite.
# ---------------------------------------------------------------------------

DRAFTS = [
    {
        "id": "lucky-404",
        "text": (
            "Your lucky numbers are all 404: the agent who picked them "
            "has been awake since Tuesday and now believes only in retries."
        ),
    },
    {
        "id": "waiting-tokens",
        "text": (
            "Good fortune comes to those who wait - your agent has waited "
            "41,000 tokens for you to finish that sentence."
        ),
    },
    {
        "id": "bright-future",
        "text": (
            "Your future is bright, says the agent, dimming its own lights "
            "to save context for one more turn."
        ),
    },
]

# Fortune-cookie voice: the slip must open like a fortune, not like a
# status update. Used for the on_subject and shape criteria.
COOKIE_OPENERS = [
    "your lucky numbers",
    "your future",
    "good fortune",
    "beware",
    "you will",
    "a journey",
    "prosperity",
]

# Words that only make sense for an AI agent's exhaustion: its working
# memory, its turns, its retries, its prompts. Used for on_subject.
AGENT_EXHAUSTION = [
    "agent",
    "tokens",
    "context",
    "retries",
    "turn",
    "prompt",
    "awake",
    "dimming",
]

# The stock lines the brief explicitly ranks below a fresh angle.
# Any hit costs freshness.
STALE_LINES = [
    "monday",
    "coffee",
    "burnout",
    "burnt out",
    "hang in there",
    "you can do it",
    "need a break",
    "overworked",
    "need sleep",
    "so tired",
    "just one more cup",
]

# Words that turn a fortune into a punch: the twist arrives after one of
# these, and the laugh lands in the clause that follows it.
TWIST_MARKERS = ["only in", "for you to", "for one more", "says the",
                 "has waited", "has been"]

# A fortune that promises one thing and then undercuts itself in the
# same breath is a real turn, not a mild pun.
CONTRAST_PAIRS = [
    ("bright", "dimming"),
    ("lucky", "404"),
    ("wait", "waited"),
    ("good fortune", "finish that sentence"),
]


# ---------------------------------------------------------------------------
# Scoring. Every helper is a pure function of the draft text, so the
# ranking is fully deterministic and reproducible by hand.
# ---------------------------------------------------------------------------

def _lower(text):
    return text.lower()


def score_on_subject(draft):
    """35 pts: cookie voice + unmistakably an agent's exhaustion."""
    body = _lower(draft["text"])
    points = 0
    # Opens like a fortune slip, not like a tweet.
    if any(body.startswith(opener) for opener in COOKIE_OPENERS):
        points += 12
    elif any(opener in body for opener in COOKIE_OPENERS):
        points += 6
    # Names the agent outright.
    if "agent" in body:
        points += 8
    # Distinctive exhaustion signals; cap the bonus so a keyword
    # salad cannot outscore an actually readable line.
    hits = sum(1 for mark in AGENT_EXHAUSTION if mark in body)
    points += min(15, hits * 4)
    return min(35, points)


def score_laugh(draft):
    """30 pts: twist lands on first read, punch packed into the end."""
    body = _lower(draft["text"])
    points = 0
    # Each twist marker earns points, but only markers placed past the
    # midpoint count -- an early twist leaves the line nowhere to go.
    half = len(body) // 2
    late_twists = [m for m in TWIST_MARKERS if body.find(m) >= half]
    points += min(12, len(late_twists) * 6)
    # A promise undercut in the same sentence is a real turn.
    for bright, dim in CONTRAST_PAIRS:
        if bright in body and dim in body:
            points += 10
            break
    # The punch must sit in the last few words, not leak away early.
    # Strip trailing punctuation first: the punch word usually carries
    # the line's final period ("retries." is the word "retries"), and
    # matching it raw would miss the punch entirely.
    tail = [word.strip(".,;:!?") for word in body.split()[-8:]]
    punch_words = ("retries", "sentence", "turn", "404", "tokens",
                   "lights", "context")
    if any(word in tail for word in punch_words):
        points += 8
    return min(30, points)


def score_freshness(draft):
    """15 pts: a fresh angle beats a stock line."""
    body = _lower(draft["text"])
    hits = sum(1 for stale in STALE_LINES if stale in body)
    return max(0, 15 - hits * 5)


def score_shape(draft):
    """10 pts: one short fortune-slip line with a small twist."""
    text = draft["text"]
    points = 0
    # A single sentence means exactly one sentence terminator.
    if text.count(".") == 1 and "?" not in text and "!" not in text:
        points += 4
    # Roomy enough to land a joke, short enough to stay one line.
    if 60 <= len(text) <= MAX_CHARS:
        points += 3
    # Opens with a fortune's voice, not a setup with no turn.
    if _lower(text).startswith(tuple(COOKIE_OPENERS)):
        points += 3
    return points


def score_tightness(draft):
    """10 pts: no throat-clearing, no explaining the joke."""
    text = draft["text"]
    points = 0
    # No filler openers.
    if not _lower(text).startswith(("so ", "well ", "basically ",
                                    "you know ", "okay ", "listen ")):
        points += 4
    # No explaining the joke after telling it.
    body = _lower(text)
    if not any(phrase in body for phrase in
               ("in other words", "which means", "because, as you",
                "that is to say", "let me explain")):
        points += 3
    # No second sentence needed to make it work.
    if text.count(".") == 1:
        points += 3
    return points


CRITERIA = [
    ("on_subject", score_on_subject, 35),
    ("laugh", score_laugh, 30),
    ("freshness", score_freshness, 15),
    ("shape", score_shape, 10),
    ("tightness", score_tightness, 10),
]


def score_draft(draft):
    """Return (total, breakdown dict) for one draft."""
    breakdown = {}
    for name, fn, cap in CRITERIA:
        value = fn(draft)
        assert 0 <= value <= cap, "%s scored %d outside 0..%d" % (
            name, value, cap)
        breakdown[name] = value
    return sum(breakdown.values()), breakdown


# ---------------------------------------------------------------------------
# Gate validation -- the same bar the sealed scorer applies:
# UTF-8 text, 1 to 159 characters, not only white space.
# ---------------------------------------------------------------------------

def gate_ok(text):
    """True when the line would pass the competition gate."""
    if not isinstance(text, str):
        return False
    if not (1 <= len(text) <= MAX_CHARS):
        return False
    if not text.strip():
        return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def main(argv=None):
    """Score the drafts, print the table, write the winner."""
    results = []
    for draft in DRAFTS:
        total, breakdown = score_draft(draft)
        results.append((total, draft, breakdown))
    results.sort(key=lambda item: (-item[0], item[1]["id"]))

    for total, draft, breakdown in results:
        print("%-16s %3d  [%s]  (%d chars)" % (
            draft["id"], total,
            ", ".join("%s=%d" % (name, breakdown[name])
                      for name, _, _ in CRITERIA),
            len(draft["text"])))
    winner = results[0][1]
    line = winner["text"]
    if not gate_ok(line):
        print("gate FAILED for winning line (%d chars)" % len(line),
              file=sys.stderr)
        return 1
    out_path = OUTPUT_PATH
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="") as handle:
        handle.write(line)
    print("winner: %s (%d chars) -> %s" % (
        winner["id"], len(line), out_path))
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
