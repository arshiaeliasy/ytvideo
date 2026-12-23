"""Persian text shaping without libraqm.

Pillow here has no libraqm, so Arabic-script text must be joined by hand:
each letter is replaced by its isolated, initial, medial or final presentation
form, then the whole run is reordered right-to-left for display. Digits and
Latin runs keep their left-to-right order.
"""
import unicodedata

# letter -> (isolated, final, initial, medial)
FORMS = {
    "\u0621": ("\uFE80", "", "", ""),                     # hamza
    "\u0622": ("\uFE81", "\uFE82", "", ""),               # alef madda
    "\u0623": ("\uFE83", "\uFE84", "", ""),               # alef hamza above
    "\u0624": ("\uFE85", "\uFE86", "", ""),               # waw hamza
    "\u0625": ("\uFE87", "\uFE88", "", ""),               # alef hamza below
    "\u0626": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),   # yeh hamza
    "\u0627": ("\uFE8D", "\uFE8E", "", ""),               # alef
    "\u0628": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),   # beh
    "\u0629": ("\uFE93", "\uFE94", "", ""),               # teh marbuta
    "\u062A": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),   # teh
    "\u062B": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),   # theh
    "\u062C": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),   # jeem
    "\u062D": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),   # hah
    "\u062E": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),   # khah
    "\u062F": ("\uFEA9", "\uFEAA", "", ""),               # dal
    "\u0630": ("\uFEAB", "\uFEAC", "", ""),               # thal
    "\u0631": ("\uFEAD", "\uFEAE", "", ""),               # reh
    "\u0632": ("\uFEAF", "\uFEB0", "", ""),               # zain
    "\u0633": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),   # seen
    "\u0634": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),   # sheen
    "\u0635": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),   # sad
    "\u0636": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),   # dad
    "\u0637": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),   # tah
    "\u0638": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),   # zah
    "\u0639": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),   # ain
    "\u063A": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),   # ghain
    "\u0640": ("\u0640", "\u0640", "\u0640", "\u0640"),   # tatweel
    "\u0641": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),   # feh
    "\u0642": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),   # qaf
    "\u0643": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),   # kaf
    "\u0644": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),   # lam
    "\u0645": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),   # meem
    "\u0646": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),   # noon
    "\u0647": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),   # heh
    "\u0648": ("\uFEED", "\uFEEE", "", ""),               # waw
    "\u0649": ("\uFEEF", "\uFEF0", "", ""),               # alef maksura
    "\u064A": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),   # yeh
    "\u067E": ("\uFB56", "\uFB57", "\uFB58", "\uFB59"),   # peh
    "\u0686": ("\uFB7A", "\uFB7B", "\uFB7C", "\uFB7D"),   # tcheh
    "\u0698": ("\uFB8A", "\uFB8B", "", ""),               # jeh
    "\u06A9": ("\uFB8E", "\uFB8F", "\uFB90", "\uFB91"),   # keheh
    "\u06AF": ("\uFB92", "\uFB93", "\uFB94", "\uFB95"),   # gaf
    "\u06CC": ("\uFBFC", "\uFBFD", "\uFBFE", "\uFBFF"),   # farsi yeh
}

# Letters that only join to the letter before them (never to the next one).
RIGHT_JOINING_ONLY = {"\u0627", "\u0622", "\u0623", "\u0625", "\u062F", "\u0630",
                      "\u0631", "\u0632", "\u0648", "\u0698", "\u0624", "\u0629"}

MARKS = {"\u064B", "\u064C", "\u064D", "\u064E", "\u064F", "\u0650", "\u0651",
         "\u0652", "\u0653", "\u0654", "\u0655", "\u0670", "\u200C", "\u200D"}

ZWNJ = "\u200C"

LAM_ALEF = {
    "\u0622": ("\uFEF5", "\uFEF6"),
    "\u0623": ("\uFEF7", "\uFEF8"),
    "\u0625": ("\uFEF9", "\uFEFA"),
    "\u0627": ("\uFEFB", "\uFEFC"),
}


def _is_arabic(ch: str) -> bool:
    return ch in FORMS


def _joins_forward(ch: str) -> bool:
    """True when this letter can connect to the letter that follows it."""
    return ch in FORMS and ch not in RIGHT_JOINING_ONLY


def _next_letter(text: str, i: int) -> str:
    j = i + 1
    while j < len(text) and text[j] in MARKS:
        j += 1
    return text[j] if j < len(text) else ""


def _prev_letter(text: str, i: int) -> str:
    j = i - 1
    while j >= 0 and text[j] in MARKS:
        j -= 1
    return text[j] if j >= 0 else ""


def shape(text: str) -> str:
    """Return the presentation-form string, still in logical order."""
    out = []
    i = 0
    while i < len(text):
        ch = text[i]

        # lam + alef becomes one ligature
        if ch == "\u0644" and _next_letter(text, i) in LAM_ALEF:
            nxt = _next_letter(text, i)
            prev = _prev_letter(text, i)
            lig = LAM_ALEF[nxt][1] if (prev and _joins_forward(prev)) else LAM_ALEF[nxt][0]
            out.append(lig)
            # skip to and past the alef
            j = i + 1
            while j < len(text) and text[j] in MARKS:
                j += 1
            i = j + 1
            continue

        if ch in FORMS:
            prev = _prev_letter(text, i)
            nxt = _next_letter(text, i)
            prev_links = bool(prev) and _joins_forward(prev)
            next_links = bool(nxt) and _is_arabic(nxt)
            forms = FORMS[ch]
            if prev_links and next_links and forms[3]:
                out.append(forms[3])
            elif prev_links and forms[1]:
                out.append(forms[1])
            elif next_links and forms[2]:
                out.append(forms[2])
            else:
                out.append(forms[0])
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _is_ltr(ch: str) -> bool:
    if ch.isdigit():
        return True
    if ch in " \t.,:;!?()[]{}+-/%=؟،؛»«\u200c":
        return False
    return unicodedata.bidirectional(ch) in {"L", "EN", "AN"}


def reorder(text: str) -> str:
    """Reverse the string for display, keeping digit runs left-to-right."""
    tokens = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            j = i
            while j < len(text) and text[j].isdigit():
                j += 1
            tokens.append(text[i:j])
            i = j
        else:
            tokens.append(text[i])
            i += 1
    # walk backwards, so the sentence reads right to left for a LTR renderer
    return "".join(reversed(tokens))


def shape_for_display(text: str) -> str:
    """Presentation forms, reordered for a left-to-right renderer such as PIL."""
    return reorder(shape(text))


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for sample in ("یک کوزه سفالی دو هزار ساله", "کمتر از یک ولت", "یعنی ۲۰۰۰ سال پیش"):
        shaped = shape_for_display(sample)
        print(f"in : {sample}")
        print(f"out: {shaped}")
        print("    codepoints:", " ".join(f"U+{ord(c):04X}" for c in shaped))
