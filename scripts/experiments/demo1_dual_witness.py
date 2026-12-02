"""Verify separate date and authority witnesses on a *pre-registered* source contract."""

from dataclasses import dataclass
from datetime import date, datetime
import re

from .demo1_scoped_stop import Record, Scope, decide
from .demo2_evidence_slot_merge import decode_reply


@dataclass(frozen=True)
class Publication:
    subject: str
    stage: str
    text: str
    authority_mark: str
    supersedes: tuple[str, ...] = ()  # Explicit relation verified by the adapter's source owner.


def dates(line):
    canonical = set()
    for match in re.finditer(r"\b(\d{4}-\d{2}-\d{2})\b", line):
        canonical.add(date.fromisoformat(match[1]).isoformat())
    line = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", line)
    for regex, fmt in (
        (r"\b\d{1,2} [A-Z][a-z]{2,8} \d{4}\b", ("%d %B %Y", "%d %b %Y")),
        (r"\b[A-Z][a-z]{2,8} \d{1,2}, \d{4}\b", ("%B %d, %Y", "%b %d, %Y")),
        (r"\b[A-Z][a-z]{2} \d{1,2} \d{2}:\d{2}:\d{2} UTC \d{4}\b", ("%b %d %H:%M:%S UTC %Y",)),
    ):
        for s in re.findall(regex, line):
            for form in fmt:
                try:
                    canonical.add(datetime.strptime(s, form).date().isoformat())
                    break
                except ValueError:
                    continue
    return canonical


def relevant_material(publications, subject, purpose):
    allowed = {"planned": {"schedule", "amendment"}, "released": {"announcement"}}[purpose]
    return {k: p for k, p in publications.items() if p.subject == subject and p.stage in allowed}


def construct(publications, *, subject, purpose):
    """No-model control for registered excerpts with an unambiguous date and authority mark."""
    rows = []
    for key, pub in relevant_material(publications, subject, purpose).items():
        lines = pub.text.splitlines()
        candidates = [(line, days) for line in lines if (days := dates(line))]
        authorities = [line for line in lines if pub.authority_mark and pub.authority_mark in line]
        if len(candidates) == len(authorities) == 1 and len(candidates[0][1]) == 1:
            q, days = candidates[0]
            rows.append(dict(source=key, day=next(iter(days)), date_quote=q, authority_quote=authorities[0]))
    return {"records": rows}


def verify(raw, publications, *, subject, purpose):
    """Fail closed: proposal cannot declare authority or decide source completeness."""
    relevant = relevant_material(publications, subject, purpose)
    scope = Scope("milestone", subject, "public handoff", purpose)
    proposed = decode_reply(raw)

    def result(state, *, value=None, facts=(), failures=(), ignored=()):
        return dict(state=state, value=value, facts=list(facts), failures=list(failures), ignored=list(ignored))

    # Missing means *this registered material set* has no authorized source of the requested class.
    if not relevant:
        return result("missing_fact")
    if proposed is None or set(proposed) != {"records"} or not isinstance(proposed["records"], list) or len(proposed["records"]) > 12:
        return result("unverified_extraction", failures=("output_contract",))

    found, rejected, ignored, seen = {}, [], [], set()
    for item in proposed["records"]:
        if (not isinstance(item, dict) or set(item) != {"source", "day", "date_quote", "authority_quote"}
            or any(not isinstance(s, str) or not s for s in item.values())):
            rejected.append("record_contract")
            continue
        key = item["source"]
        if key not in publications or key in seen:
            rejected.append("unknown_or_duplicate_source")
            continue
        seen.add(key)
        if key not in relevant:
            ignored.append(key)
            continue
        pub = relevant[key]
        q, a, day = item["date_quote"], item["authority_quote"], item["day"]
        if pub.text.splitlines().count(q) != 1 or pub.text.splitlines().count(a) != 1:
            rejected.append(key + ":witness_not_unique")
            continue
        try:
            all_dates = {d for line in pub.text.splitlines() for d in dates(line)}
            if day != date.fromisoformat(day).isoformat() or dates(q) != {day} or all_dates != {day}:
                raise ValueError("date lacks evidence")
        except ValueError:
            rejected.append(key + ":date_not_bound")
            continue
        if not pub.authority_mark or pub.authority_mark not in a:
            rejected.append(key + ":authority_not_bound")
            continue
        # Supersession comes from the registered source relation, not draft wording.
        if any(old not in relevant for old in pub.supersedes):
            rejected.append(key + ":change_target_unverified")
            continue
        found[key] = Record(key, scope, day, key, q, replaces=pub.supersedes)
    missing = sorted(relevant.keys() - found.keys())
    if rejected or missing:
        return result("unverified_extraction", failures=(*rejected, *(k + ":not_certified" for k in missing)),
                      facts=sorted(found), ignored=ignored)
    final = decide(scope, tuple(found.values()), {source: p.text for source, p in relevant.items()},
                   required_sources=tuple(relevant))
    return {**result(final.state, value=final.value, facts=sorted(found), ignored=ignored),
            "superseded": list(final.superseded)}
