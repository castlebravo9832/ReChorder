import re
import unicodedata

HEADING = re.compile(
    r"^(verse|v|chorus|c|refrain|bridge|b|pre[ -]?chorus|intro|outro|tag|interlude|ending|turnaround|instrumental|solo|vamp|breakdown)\s*(\d*[a-z]?)\s*:?$",
    re.I,
)
CHORD = re.compile(
    r"^[A-G](?:#|b|♯|♭)?(?:(?:maj|min|m|sus|dim|aug|add|omit|no|M|Δ|ø|o|\+)|\d|[#b](?=\d)|[(),])*(?:/[A-G](?:#|b|♯|♭)?)?$"
)
FOOTER = re.compile(
    r"^(?:©|\(c\)|copyright|ccli\s*(?:song|license|licence|#)|all rights reserved|used by permission|for use (?:solely|only)|www\.ccli\.com)",
    re.I,
)
INLINE = re.compile(r"\[([^\]]+)\]")


def normalize(text: str) -> str:
    return (
        unicodedata.normalize("NFKC", text)
        .replace("\u00a0", " ")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )


def heading(text: str) -> tuple[str, str] | None:
    match = HEADING.fullmatch(text.strip().strip("[]()"))
    # Shorthand C/B may take a number, but a chord quality or another
    # chord token (e.g. Bm, Bb or C F) cannot name a section.
    if match and match[1].lower() in {"b", "c"} and match[2].isalpha() and chord_only(text):
        return None
    if not match:
        return None
    kind = match[1].lower().replace(" ", "").replace("-", "")
    kind = {"v": "verse", "c": "chorus", "b": "bridge", "refrain": "chorus"}.get(kind, kind)
    suffix = match[2].lower() or ("1" if kind in {"verse", "chorus"} else "")
    return kind + suffix, kind


def strip_inline(text: str) -> str:
    return INLINE.sub(lambda m: "" if CHORD.fullmatch(m[1]) else m[0], text)


def chord_only(text: str) -> bool:
    text = INLINE.sub(lambda m: m[1] + " " if CHORD.fullmatch(m[1]) else m[0], text)
    tokens = re.sub(r"[|:%×]", " ", text).split()
    tokens = [
        t.strip("[]")
        for t in tokens
        if t not in {"-", "/", "N.C.", "NC"} and not re.fullmatch(r"[xX]\d+", t)
    ]
    return (bool(tokens) and all(CHORD.fullmatch(token) for token in tokens)) or (
        not tokens and bool(re.search(r"N\.?C\.?|[|%]", text))
    )


def grouped_chord_grid(text: str) -> bool:
    """Recognize parenthesized chord alternatives in a PDF chord row."""
    unwrapped = re.sub(r"\(([^()]*)\)", r" \1 ", text)
    return (
        unwrapped != text
        and sum(bool(CHORD.fullmatch(token)) for token in unwrapped.split()) >= 2
        and chord_only(unwrapped)
    )


# Match whole names and titles. Avoid guessing the referent of pronouns or
# standalone words like "king", "son", "spirit" and "father".
HONORED_TERMS = (
    "God",
    "Jesus",
    "Christ",
    "Lord",
    "Holy Spirit",
    "Holy Ghost",
    "Holy One",
    "Heavenly Father",
    "God the Father",
    "God the Son",
    "God's Son",
    "God’s Son",
    "our Father",
    "the Father",
    "the Son",
    "the Spirit",
    "the Lamb",
    "Father God",
    "Holy Father",
    "God Most High",
    "Holy Trinity",
    "King of Glory",
    "Good Shepherd",
    "Great I Am",
    "Alpha and Omega",
    "Son of God",
    "Son of Man",
    "Lamb of God",
    "King of Kings",
    "Lord of Lords",
    "Prince of Peace",
    "Most High",
    "Almighty",
    "Savior",
    "Saviour",
    "Messiah",
    "Redeemer",
    "Emmanuel",
    "Immanuel",
    "Yahweh",
    "Jehovah",
    "Adonai",
    "Yeshua",
    "Elohim",
    "Abba",
    "I",
)
_HONORED = {term.lower(): term for term in HONORED_TERMS}
_HONORED_PATTERN = re.compile(
    r"\b(?:" + "|".join(map(re.escape, sorted(_HONORED, key=len, reverse=True))) + r")\b",
)


def transform(text: str, punctuation: bool = False, capitalization: str = "preserve") -> str:
    if punctuation:
        text = "".join(c for c in text if c in "'’‘" or not unicodedata.category(c).startswith("P"))
    if capitalization == "upper":
        return text.upper()
    if capitalization == "lower":
        return text.lower()
    if capitalization == "sentence":
        sentence = _HONORED_PATTERN.sub(lambda m: _HONORED[m[0]], text.lower())
        return re.sub(r"[^\W\d_]", lambda m: m[0].upper(), sentence, count=1)
    return text
