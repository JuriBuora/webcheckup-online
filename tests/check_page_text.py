#!/usr/bin/env python3
"""Refuse to publish pages whose text has been flattened.

On 26-12-2026 Juri read the live site and found the FAQ written without a
single accent: "E sicuro?", "Si: il controllo e esterno", "pareri di
conformita", and one more hiding in the delivery details, "Se il sito e
offline". The page had been fine before; something along the way flattened
that block, and nothing noticed until a human read it.

Three rules, in order of how certain they are:

1. Words that are not Italian without their accent (`perche`, `piu`,
   `conformita`). No judgement needed: finding one is a defect.
2. An answer opening with `Si:` or `Si,` where the word is `Sì`.
3. A sentence opening with `E ` in front of a word that cannot follow the
   conjunction "and" (`E sicuro?`), which means `È`.

Then a list of exact phrases that must still be on the page. Rules catch a
class of mistake; the phrase list makes the four defects he found impossible
to reintroduce quietly, including the ones no rule can see.

Run it by hand:  python3 tests/check_italian_text.py
It also runs in CI before the site deploys, so a page in this state cannot
reach the web.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Italian surfaces only. The English, Polish and Romanian pages have their own
# spelling and must not be measured against Italian rules.
ITALIAN_PAGES = (
    "landing-page/index.html",
    "landing-page/privacy.html",
    "landing-page/grazie/index.html",
)

# The English pages cannot lose accents, but they lose apostrophes the same way
# a page loses accents, and the one voice the site speaks in ("I", contracted)
# is easy to drift out of. Checked 26-12-2026.
ENGLISH_PAGES = (
    "landing-page/en/index.html",
    "landing-page/en/privacy.html",
    "landing-page/en/outreach-privacy.html",
    "landing-page/en/thank-you/index.html",
)

# Contractions written without their apostrophe. "Im" and "Ill" are left out:
# too easy to match a real word inside other text.
MISSING_APOSTROPHE = (
    "dont", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent", "wont",
    "cant", "couldnt", "wouldnt", "shouldnt", "youre", "youve", "youll",
    "theyre", "theres", "thats", "its a good fit", "ive", "wouldve",
)

# Each of these is a non-word in Italian: the accented form is the only
# spelling that exists. Deliberately left out: "meta" (a real word, "goal"),
# "e" and "si" (real words, handled by their own rules below), "li", "la",
# "da", "ne", "se", "te", "tu", "do", "sta" (all real words).
NEVER_UNACCENTED = (
    "perche", "poiche", "benche", "finche", "affinche", "cosi", "piu", "puo",
    "gia", "percio", "cioe",
    "conformita", "qualita", "attivita", "citta", "realta", "novita", "verita",
    "identita", "proprieta", "liberta", "velocita", "visibilita", "serieta",
    "affidabilita", "disponibilita", "possibilita", "necessita", "priorita",
    "sara", "saranno", "verra", "verranno", "fara", "faranno", "avra",
    "avranno", "dara", "daranno", "andra", "potra", "dovra", "vorra",
    "caffe",
)

# "E" opening a sentence in front of one of these is "È", not "and".
E_MEANS_IS = (
    "sicuro", "sicura", "gratis", "gratuito", "gratuita", "incluso", "inclusa",
    "possibile", "impossibile", "facile", "difficile", "importante", "utile",
    "inutile", "chiaro", "chiara", "normale", "necessario", "obbligatorio",
    "veloce", "lento", "lenta", "esterno", "esterna", "invasivo", "invasiva",
    "previsto", "prevista", "meglio", "peggio", "vero", "falso",
)

# Exact text that must survive on the Italian home page. These are the lines
# that were broken on 26-12-2026 plus the ones a rule cannot judge.
REQUIRED_PHRASES = {
    "landing-page/index.html": (
        "È sicuro? Non toccate il sito?",
        "Sì: il controllo è esterno e non invasivo.",
        "non rilascio pareri di conformità.",
        "Se il sito è offline o il materiale non basta",
    ),
    # The English page speaks as one person, in contractions. Both lines below
    # were written stiffly on 24-12-2026 and corrected on 26-12.
    "landing-page/en/index.html": (
        "And if you'd rather I did the work",
        "You don't have to be the one who changes it.",
    ),
}


def visible_text(raw: str) -> str:
    """The words a reader sees, with entities resolved and markup removed."""
    without_code = re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S)
    return html.unescape(re.sub(r"<[^>]*>", "\n", without_code))


def problems_in(path: Path, relative: str) -> list[str]:
    raw = path.read_text(encoding="utf-8")
    text = visible_text(raw)
    found: list[str] = []

    for word in NEVER_UNACCENTED:
        for match in re.finditer(rf"\b{word}\b", text, flags=re.IGNORECASE):
            found.append(f"{relative}: «{match.group(0)}» has lost its accent "
                         f"— {context(text, match.start())}")

    for match in re.finditer(r"(?:^|\n)\s*Si\s*[:,]", text):
        found.append(f"{relative}: «Si» used as «Sì» — {context(text, match.start())}")

    sentence_start = r"(?:^|\n|(?<=[.!?])\s)\s*E\s+(%s)\b" % "|".join(E_MEANS_IS)
    for match in re.finditer(sentence_start, text):
        found.append(f"{relative}: «E {match.group(1)}» should be «È {match.group(1)}» "
                     f"— {context(text, match.start())}")

    for phrase in REQUIRED_PHRASES.get(relative, ()):
        if phrase not in text:
            found.append(f"{relative}: this exact line is no longer on the page: «{phrase}»")

    return found


def context(text: str, position: int, width: int = 60) -> str:
    start = max(0, position - width // 2)
    snippet = " ".join(text[start:position + width].split())
    return f"…{snippet}…"


def english_problems_in(path: Path, relative: str) -> list[str]:
    text = visible_text(path.read_text(encoding="utf-8"))
    found = []
    for word in MISSING_APOSTROPHE:
        for match in re.finditer(rf"\b{word}\b", text, flags=re.IGNORECASE):
            found.append(f"{relative}: «{match.group(0)}» has lost its apostrophe "
                         f"— {context(text, match.start())}")
    for phrase in REQUIRED_PHRASES.get(relative, ()):
        if phrase not in text:
            found.append(f"{relative}: this exact line is no longer on the page: «{phrase}»")
    return found


def main() -> int:
    problems: list[str] = []
    for relative in ITALIAN_PAGES:
        path = ROOT / relative
        if not path.exists():
            problems.append(f"{relative}: expected Italian page is missing")
            continue
        problems.extend(problems_in(path, relative))

    for relative in ENGLISH_PAGES:
        path = ROOT / relative
        if not path.exists():
            problems.append(f"{relative}: expected English page is missing")
            continue
        problems.extend(english_problems_in(path, relative))

    if problems:
        print("Italian text check FAILED:\n", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print("\nFix the accents, or update tests/check_italian_text.py if the "
              "wording changed on purpose.", file=sys.stderr)
        return 1

    print(f"Text check passed on {len(ITALIAN_PAGES)} Italian and "
          f"{len(ENGLISH_PAGES)} English pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
