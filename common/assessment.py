"""Offline comparison of task wording and reading load. A teacher checks the answers."""
import re

from common.wording import quantities, tokens

# Canonicalize narrow instruction forms before comparing operations and objects.
FORMS = (
    ("give an explanation of", "explain"), ("give a description of", "describe"),
    ("give a definition of", "define"), ("give a comparison of", "compare"),
    ("give a list of", "list"), ("give a summary of", "summarise"),
    ("what distance will", "how far will"), ("what do we mean by", "what is meant by"),
    ("state the difference between", "what is the difference between"),
    ("state the differences between", "what are the differences between"),
    ("the way in which", "how"), ("in which ways", "in what ways"),
    ("for a period of", "for"), ("differentiate between", "distinguish between"),
    ("determine", "find"), ("compute", "calculate"), ("summarize", "summarise"),
    ("approximately", "about"), ("की मदद से", "की सहायता से"),
    ("किस किस तरह से", "किन तरीकों से"), ("किस तरह", "किस प्रकार"),
    ("अपने शब्दों में स्पष्ट कीजिए", "अपने शब्दों में समझाइए"),
    ("के नाम बताइए", "के नाम लिखिए"), ("करें", "कीजिए"), ("बताएँ", "बताइए"),
    ("दें", "दीजिए"), ("लिखें", "लिखिए"), ("समझाएँ", "समझाइए"), ("तथा", "और"),
)
SCOPE = set(("no not never except unless neither nor only without incorrect false least most "
             "every each all any none more less fewer greater than if before after must may or "
             "नहीं मत न केवल छोड़कर सिवाय गलत असत्य प्रत्येक सभी कोई या यदि कम अधिक").split())
COUNTS = set(("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
              "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy "
              "eighty ninety hundred thousand million half twice once "
              "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस सौ हज़ार").split())
TASKS = set(("define name list state describe explain discuss calculate find give identify draw classify "
             "mention compare outline suggest write distinguish summarise justify prove evaluate analyse "
             "analyze derive design demonstrate predict solve simplify convert why how "
             "लिखिए बताइए कीजिए समझाइए दीजिए बनाइए सुझाइए दर्शाइए क्यों कैसे").split())


def profile(text):
    words = " " + " ".join(tokens(text)) + " "
    for old, new in FORMS:
        words = words.replace(" " + old + " ", " " + new + " ")
    return words.split()


def assess(original, alternative):
    before, after = profile(original), profile(alternative)
    reasons = []
    if (quantities(original) != quantities(alternative) or
            re.findall(r"\d+", original) != re.findall(r"\d+", alternative)):
        reasons.append("Numbers or marks changed")
    operators = r"[=<>±×÷^%+−*/]|-(?=\s|\d)"
    if re.findall(operators, original) != re.findall(operators, alternative):
        reasons.append("Math operators changed")
    for group, message in ((COUNTS, "Quantity words changed"), (SCOPE, "Scope or condition changed"),
                           (TASKS, "Required operation changed")):
        if [w for w in before if w in group] != [w for w in after if w in group]:
            reasons.append(message)
    # Moving an instruction to the front can change word order. Compare the
    # remaining content in sequence as well as checking for dropped terms.
    def content(words):
        return [w for w in words if w not in {"and", "in", "of", "your", "own", "words", "about"}
                and w not in TASKS and w not in COUNTS]
    if content(before) != content(after):
        reasons.append("Subject terms or word order changed")
    a, b = original.split(), alternative.split()
    delta = len(b) - len(a)
    long_delta = sum(len(w) >= 8 for w in b) - sum(len(w) >= 8 for w in a)
    if abs(delta) > min(4, len(a) // 3) or abs(long_delta) > 2:
        reasons.append("Reading load changed")
    return dict(status="review" if reasons else "similar", reasons=reasons,
                word_delta=delta, long_word_delta=long_delta)
