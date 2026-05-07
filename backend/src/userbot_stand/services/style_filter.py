"""Post-process LLM-generated replies to look less robotic.

`apply_style` is a pure function — pass through the LLM output, then forward to the
gateway. Defaults match the project's TZ guidelines: drop formal greetings, keep
the rest of the casing/punctuation as-is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Phrases (case-insensitive) typical of "robotic assistant" tone — replaced with empty.
_FORMAL_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"^здравствуйте[!,\.\s]*",
        r"^добрый\s+(день|вечер|утро)[!,\.\s]*",
        r"^уважаем(?:ый|ая|ые)[\s!,\.]*[^\n]*",
        r"^приветствую[!,\.\s]*",
        r"^доброго\s+времени\s+суток[!,\.\s]*",
        r"чем\s+(?:я\s+)?могу\s+(?:вам\s+)?помочь\??",
        r"\bс\s+уважением[,\.\s]*[^\n]*",
        r"\bкак\s+искусственный\s+интеллект\b[^\n]*",
        r"\bкак\s+ai\b[^\n]*",
        r"^hello[!,\.\s]+",
        r"^hi\b[!,\.\s]+",
        r"how\s+can\s+i\s+(?:help|assist)\s+you\??",
        r"\bas\s+an\s+ai\s+language\s+model\b[^\n]*",
    )
]

# Emoji ranges from Unicode 15.0 (covers ~99% of in-the-wild emoji).
_EMOJI_RE = re.compile(
    "["
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F680-\U0001F6FF"  # transport & map
    "\U0001F1E0-\U0001F1FF"  # flags
    "\U00002600-\U000027BF"  # misc symbols & dingbats
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "\U00002700-\U000027BF"
    "\U0001FA70-\U0001FAFF"
    "\U0001F018-\U0001F270"
    "]",
    flags=re.UNICODE,
)


@dataclass(frozen=True)
class StyleOptions:
    strip_formal: bool = True
    lowercase: bool = False
    strip_emoji: bool = False


def apply_style(text: str, opts: StyleOptions | None = None) -> str:
    if not text:
        return text
    o = opts or StyleOptions()
    out = text
    if o.strip_formal:
        for pat in _FORMAL_PATTERNS:
            out = pat.sub("", out)
    if o.strip_emoji:
        out = _EMOJI_RE.sub("", out)
    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    if o.lowercase:
        out = _smart_lowercase(out)
    return out


def apply_style_to_parts(parts: list[str], opts: StyleOptions | None = None) -> list[str]:
    return [r for r in (apply_style(p, opts) for p in parts) if r]


def _smart_lowercase(text: str) -> str:
    """Lowercase letters except inside URLs and ALL-CAPS acronyms (≤5 chars)."""
    tokens = re.split(r"(\s+)", text)
    out: list[str] = []
    for tok in tokens:
        if re.match(r"https?://", tok, flags=re.IGNORECASE):
            out.append(tok)
        elif tok.isupper() and 1 < len(tok) <= 5:
            out.append(tok)
        else:
            out.append(tok.lower())
    return "".join(out)
