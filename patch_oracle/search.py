"""RETRIEVE: find the changes closest in meaning to a question."""

import re

from patch_oracle import config
from patch_oracle.schemas import Source

NAMES = """Astra Breach Brimstone Chamber Clove Cypher Deadlock Fade Gekko Harbor Hush Iso Jett
KAY/O Killjoy Miks Neon Omen Phoenix Raze Reyna Sage Skye Sova Tejo Veto Viper Vyse Waylay Yoru
Ares Bandit Bucky Bulldog Classic Frenzy Ghost Guardian Judge Marshal Odin Operator Outlaw Phantom
Sheriff Shorty Spectre Stinger Vandal
Abyss Ascent Bind Breeze Corrode Fracture Haven Icebox Lotus Pearl Split Summit Sunset""".split()

VERSION = re.compile(r"\b(\d{1,2})\.(\d{1,2})([a-z]?)\b")


TAG_WORDS = {
    "buff": r"\bbuff(s|ed)?\b|\bstronger\b",
    "nerf": r"\bnerf(s|ed)?\b|\bweaker\b",
    "bug fix": r"\bbugs?\b|\bfix(es|ed)?\b",
}
LATEST = re.compile(r"\b(last|latest|recent|recently|newest)\b", re.IGNORECASE)
POOL = 50  # how many close matches to look at before picking the best ones
COMMON = set("the and for was were are did does has have how what when which who why can with".split())

SAME_MEANING = {  # how people ask -> how the notes say it
    "how long": {"duration"},
    "how much": {"cost", "price", "damage"},
    "price": {"cost"},
}


def find_filters(question):
    """If the question names an agent, weapon, map or patch, only search those."""
    names = [n for n in NAMES if re.search(rf"\b{re.escape(n)}\b", question, re.IGNORECASE)]
    versions = [f"{m[1]}.{int(m[2]):02d}{m[3]}" for m in VERSION.finditer(question.lower())]
    return names, versions


def find_tags(question):
    """'When was Chamber buffed?' should only look at changes the classifier tagged as buffs."""
    return [tag for tag, words in TAG_WORDS.items() if re.search(words, question, re.IGNORECASE)]


def wants_latest(question):
    """'Buffed last' means newest. 'How long does it last' does not."""
    return bool(LATEST.search(question)) and "how long" not in question.lower()


def to_sources(result):
    return [
        Source(
            id=id_, patch=meta["patch"], released=meta["released"], text=doc,
            url=meta["url"], tag=meta.get("tag") or None, distance=round(dist, 4),
        )
        for id_, doc, meta, dist in zip(
            result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
        )
    ]


def says_something(source):
    """Skip leftovers like 'Yoru: Gatecrash', which name a thing but not a change."""
    return len(source.text.split()) >= 4 or bool(re.search(r"\d", source.text))


def places(values):
    """1 for the best value, 2 for the next. Equal values share a place."""
    order = {value: place for place, value in enumerate(sorted(set(values), reverse=True), start=1)}
    return [order[value] for value in values]


def rank(question, sources):
    """Combine three lists: closest meaning, most shared words, and newest.

    This is reciprocal rank fusion: a high place in any list earns more points.
    """
    sources = [s for s in sources if says_something(s)]
    words = {w for w in re.findall(r"[a-z0-9]+", question.lower()) if len(w) > 2 and w not in COMMON}
    for phrase, extra in SAME_MEANING.items():
        if phrase in question.lower():
            words |= extra
    shared = [len(words & set(re.findall(r"[a-z0-9]+", s.text.lower()))) for s in sources]
    points = [
        1 / (10 + meaning) + 1 / (10 + word) + 1 / (10 + date)
        for meaning, word, date in zip(
            range(1, len(sources) + 1), places(shared), places([s.released for s in sources])
        )
    ]
    return [s for _, s in sorted(zip(points, sources), key=lambda pair: pair[0], reverse=True)]


def search(collection, question, k=None):
    k = k or config.TOP_K
    names, versions = find_filters(question)
    tags = find_tags(question)

    def run(use_names=True, use_tags=True):
        rules = []
        if versions:
            rules.append({"patch": {"$in": versions}})
        if tags and use_tags:
            rules.append({"tag": {"$in": tags}})
        options = {}
        if rules:
            options["where"] = rules[0] if len(rules) == 1 else {"$and": rules}
        if names and use_names:
            checks = [{"$contains": form} for n in names for form in dict.fromkeys([n, n.upper()])]
            options["where_document"] = checks[0] if len(checks) == 1 else {"$or": checks}
        found = to_sources(collection.query(query_texts=[question], n_results=POOL, **options))
        if wants_latest(question):
            return sorted(filter(says_something, found), key=lambda s: s.released, reverse=True)
        return rank(question, found)

    found = run()
    if not found and tags:
        found = run(use_tags=False)  # nothing is tagged yet
    if len(found) < k and names and not versions and not tags:
        # Too few exact matches: top up with a normal search.
        have = {s.id for s in found}
        found += [s for s in run(use_names=False) if s.id not in have]
    return found[:k]
