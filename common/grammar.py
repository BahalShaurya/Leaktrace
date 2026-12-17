"""Small, deterministic exam-instruction rewrites. Never send a paper to a model."""
import re

from common.wording import quantities

# Reject language exercises and scope-sensitive items rather than editing their text.
PROTECTED = re.compile(
    r"""["“”‘’«»\x60=<>±×÷^$\\]|(?<!\w)'|'(?!\w)|(?<!\d):|:(?!\d)|\n|"""
    r"\b(?:not|never|except|unless|neither|nor|only|without|incorrect|false|least|"
    r"most|all of the above|none of the above|select|choose|true or false|"
    r"sentence|grammar|antonyms?|synonyms?|proverb|punctuation|quotation|"
    r"passage|poem|translate|rewrite|rearrange|fill in|verbatim|spelling|"
    r"voice|speech|according to|given that)\b|n['’]t\b|"
    r"\([a-d]\)|\b[A-D]\)|"
    r"नहीं|(?:^|\s)(?:मत|न)\s|केवल|छोड़कर|सिवाय|गलत|असत्य|वाक्य|व्याकरण|चुनिए|कहावत|मुहावर|"
    r"अनुवाद|गद्यांश|कविता|विलोम|रिक्त|विकल्प|निम्नलिखित", re.I
)

# Only split two imperative instructions. Do not split arbitrary subject clauses.
TASK = r"(?:define|name|list|state|describe|explain|discuss|calculate|find|give|identify|draw|classify|mention|compare|outline|suggest|write|distinguish|differentiate)"
PAIR = re.compile(
    rf"(?P<first>{TASK} [^.!?;]+?),? and (?P<verb>{TASK}) (?P<rest>[^.!?;]+)\.?", re.I
)
HINDI_PAIR = re.compile(
    r"(लिखिए|बताइए|कीजिए|समझाइए|दीजिए|बनाइए|सुझाइए|दर्शाइए|बताएँ|करें) (और|तथा) "
)
NOUN = {
    "Explain": "Give an explanation of",
    "Describe": "Give a description of",
    "Define": "Give a definition of",
    "List": "Give a list of",
    "Summarise": "Give a summary of",
    "Summarize": "Give a summary of",
    "Compare": "Give a comparison of",
}


def english(body):
    # Preserve any preceding context sentence, e.g. a data statement in a problem.
    start = max((m.end() for m in re.finditer(r"[.?] +", body)), default=0)
    context, prompt = body[:start], body[start:]
    if not prompt:
        return None
    length = re.fullmatch(r"Write (an? (?:short )?(?:essay|paragraph|report)) of "
                          r"((?:about |approximately )?[\w -]+? words) (on|about) (.+)", prompt)
    if length:
        return context + f"In {length[2]}, write {length[1]} {length[3]} {length[4]}"
    if prompt.startswith("How far will ") and " have travelled " in prompt:
        return context + prompt.replace("How far will ", "What distance will ", 1)
    if re.fullmatch(r"Calculate .+ for a period of [\w -]+ (years|months|days)\.?", prompt):
        return context + prompt.replace(" for a period of ", " for ", 1)
    move = re.fullmatch(r"(Explain|Describe|Define|Summarise|Summarize) in your own words (.+)", prompt)
    if move:
        return context + f"In your own words, {move[1].lower()} {move[2]}"

    limit = re.fullmatch(r"(Summarise|Summarize|Explain|Describe) in (about |approximately )?"
                         r"([\w -]+?) words (.+)", prompt)
    if limit:
        return context + f"In {limit[2] or ''}{limit[3]} words, {limit[1].lower()} {limit[4]}"

    if re.search(r"\busing\b", prompt, re.I):
        return None
    pair = PAIR.fullmatch(prompt)
    if pair and not re.search(r"\b(?:if|when|while|before|after|either|or|then|by|"
                              r"who|how|why|where|which of|that can|that may)\b", pair["first"], re.I):
        # A shared qualifier can govern both commands. Do not move it across a sentence break.
        return context + f"{pair['first']}. {pair['verb'].capitalize()} {pair['rest']}" + (
            "." if prompt.endswith(".") else "")

    for old, new in (
        ("What is meant by ", "What do we mean by "),
        ("What is the difference between ", "State the difference between "),
        ("What are the differences between ", "State the differences between "),
        ("Distinguish between ", "Differentiate between "),
        ("Differentiate between ", "Distinguish between "),
        ("Explain how a ", "Explain the way in which a "),
        ("Explain how the ", "Explain the way in which the "),
        ("In what ways ", "In which ways "),
    ):
        if prompt.startswith(old):
            tail = prompt[len(old):]
            if new.startswith("State "):
                if not tail.endswith("?"):
                    return None
                tail = tail[:-1] + "."
            return context + new + tail

    verb, _, obj = prompt.partition(" ")
    if verb in NOUN and re.match(r"(?:the |a |an |two |three |four |five |any |[0-9]+ )", obj):
        if re.search(r"\b(?:and|or|if|whether|how|why|who|what|when|where|which)\b|[,;?]", obj):
            return None
        return context + NOUN[verb] + " " + obj
    # A calculation keeps its operation and all quantities.
    if context and re.match(r"(?:Find|Calculate) (?:the |its )", prompt):
        verb, rest = prompt.split(" ", 1)
        return context + ("Determine " if verb == "Find" else "Compute ") + rest
    return None


def hindi(body):
    match = HINDI_PAIR.search(body)
    if match:
        joiner = "तथा" if match[2] == "और" else "और"
        return body[:match.start(2)] + joiner + body[match.end(2):]
    for old, new in (
        ("की गणना कीजिए", "की गणना करें"),
        ("ज्ञात कीजिए", "ज्ञात करें"),
        ("का वर्णन कीजिए", "का वर्णन करें"),
        ("अपने शब्दों में समझाइए", "अपने शब्दों में स्पष्ट कीजिए"),
        ("की चर्चा कीजिए", "की चर्चा करें"),
        ("की सहायता से", "की मदद से"),
        ("किस प्रकार", "किस तरह"),
        ("किन तरीकों से", "किस-किस तरह से"),
        ("के नाम लिखिए", "के नाम बताइए"),
    ):
        if old in body:
            return body.replace(old, new, 1)
    return None


def suggest(question, lang):
    """Return (alternative, reason if skipped). Preserve the exact mark suffix."""
    marks = re.search(r"\s*(?:\[[^\]]+\]\s*)+$", question)
    body, suffix = (question[:marks.start()], marks[0]) if marks else (question, "")
    if PROTECTED.search(body) or "[" in body or "]" in body:
        return None, "Protected wording, quotation, formula or answer options"
    result = {"en": english, "hi": hindi}[lang](body)
    if not result or result == body:
        return None, "No suitable grammar rule"
    result += suffix
    if quantities(question) != quantities(result):
        return None, "Number or mark changed"
    if abs(len(result.split()) - len(question.split())) > min(4, len(question.split()) // 3):
        return None, "Reading length would change too much"
    return result, None


def secondary(question, primary, lang):
    """Apply the same independent instruction edit to both primary readings."""
    if lang == "hi":
        # Use the other polite imperative only on the final instruction.
        verbs = {"कीजिए": "करें", "दीजिए": "दें", "बताइए": "बताएँ",
                 "लिखिए": "लिखें", "समझाइए": "समझाएँ"}
        pattern = re.compile(r" (" + "|".join(verbs) + r")(?=।?\s*(?:\[[^\]]+\]\s*)*$)")
        def edit(text):
            return pattern.sub(lambda m: " " + verbs[m[1]], text)
    else:
        # Change the task form of the first command while retaining its object.
        verb, _, obj = question.partition(" ")
        if verb in NOUN and re.match(r"(?:the|a|an|two|three|four|five|any) ", obj):
            old, new = verb + " ", NOUN[verb] + " "
        elif verb == "Calculate":
            old, new = "Calculate ", "Compute "
        elif verb in ("Distinguish", "Differentiate"):
            other = "Differentiate" if verb == "Distinguish" else "Distinguish"
            old, new = verb + " between ", other + " between "
        elif " Find the " in question:
            old, new = " Find the ", " Determine the "
        else:
            return None

        def edit(text):
            return text.replace(old, new, 1)

    variants = [edit(question), edit(primary)]
    return variants if len({question, primary, *variants}) == 4 else None
