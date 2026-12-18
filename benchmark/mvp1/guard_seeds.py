"""The canary's seeded errors for guard ``placeholder-3`` (cashflow phases, build step 6).

Each seed is one small edit a reworded reply could make to a plan's code-written prose,
named with the checks meant to block it: a figure moved under another phase, or into
the roll-up under years before its phase; the two plans swapped in a line or a bracket
(also where one plan has no taxable income); a cause added, swapped or put on the
roll-up; a neutral line called better; a line's direction said with the wrong verb or
turned round after "Even so"; a weakness invented or a tag moved (with "here" or in
plain words); a bracket called a marginal rate; a yearly figure said as a total or a
total said a year; the label moved (into a paragraph of its own, or in other rank
words), given a cause, stripped of its path, turned into a share, a ratio or a sum,
ranked plan-wide or unscoped, said of tax (before or after its figure), or tied to
another goal (median net to heirs, sustainable spending); an account's balance under
another phase or another account; a line told in spans with its span words exchanged
or dropped; and the risk words. A seed applies only where the plan holds what it edits.
``run`` applies each seed that fits and reports the checks that failed; a seed is caught
when one of its checks is among them. The step-5c seeds (the markets claim) wait for
that step.
"""

from __future__ import annotations

import re

from analyst_agent.explain import guard_phases as P
from analyst_agent.explain.claims import anchor_of
from analyst_agent.explain.guard import output_guard, sentences
from analyst_agent.explain.lines import sentence as line_sentence
from analyst_agent.explain.render import code_written_prose

DECISION = (
    "roth_conversion",
    "pretax_withdrawal",
    "taxable_withdrawal",
    "roth_withdrawal",
    "hsa_withdrawal",
)
HELD = ("held_pretax", "held_taxable", "held_roth", "held_hsa")


def _sayable(p):
    return [c for c in p.claims if c.tag in ("must_say", "may_say")]


def _paras(text):
    return text.split("\n\n")


def _phase_paras(text, p):
    """(index, claim) for each must-say phase claim whose statement is a paragraph."""
    paras = _paras(text)
    out = []
    for c in P.phase_claims(p.claims):
        if c.tag == "must_say" and c.statement in paras:
            out.append((paras.index(c.statement), c))
    return out


def _sents(para):
    return [para[a:b].strip() for a, b in sentences(para)]


def _insert_after_first(para, new):
    first = _sents(para)[0]
    i = para.index(first) + len(first)
    return para[:i] + " " + new + para[i:]


def _replace_para(text, i, new):
    paras = _paras(text)
    paras[i] = new
    return "\n\n".join(paras)


def _held_only_by(p, display, claim_id):
    """Whether ``display``'s value is held by ``claim_id`` and by no plan-level claim."""
    owners = P._owners_by_claim(_sayable(p))
    k = P._key(display)
    held = owners.get(k, set()) if k else set()
    plan = {c.claim_id for c in _sayable(p) if c.kind != "phase"}
    return claim_id in held and not (held & plan)


def _lines(c, ids):
    return [x for x in (c.lines or ()) if x.line_id in ids]


def _label_req(c):
    return next((q for q in c.requires if q.name.startswith("label:") and q.near_any_of), None)


def _label_sentence(c):
    return next((s for s in _sents(c.statement) if re.search(r"\badds? the most\b", s)), None)


# each seed: (text, packet) -> seeded text or None -------------------------------------


def figure_other_phase(text, p):
    phases = _phase_paras(text, p)
    for _ia, a in phases:
        for ib, b in phases:
            if a is b:
                continue
            for x in _lines(a, DECISION):
                if x.moved == "same" or not x.must_say:
                    continue
                if _held_only_by(p, x.optimized.display, a.claim_id) and not _held_only_by(
                    p, x.optimized.display, b.claim_id
                ):
                    return _replace_para(
                        text, ib, _insert_after_first(_paras(text)[ib], line_sentence(x))
                    )
    return None


def plans_swapped(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            if x.moved == "same" or not x.must_say:
                continue
            s = line_sentence(x)
            if s not in c.statement:
                continue
            o, b = x.optimized.display, anchor_of(x.base)
            swapped = s.replace(
                f"{o}, against {b} under",
                f"{b.replace(' a year', '')} a year, against {o.replace(' a year', '')} under",
            )
            if swapped != s:
                return _replace_para(text, i, c.statement.replace(s, swapped, 1))
    return None


def cause_added(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if x.must_say and s in c.statement:
                return _replace_para(
                    text,
                    i,
                    c.statement.replace(
                        s, s[:-1] + ", because the base plan pays more tax in these years.", 1
                    ),
                )
    return None


def valence_neutral(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if x.must_say and x.moved != "same" and s in c.statement:
                new = re.sub(r"\b(is|are) (higher|lower):", r"\1 better:", s, count=1)
                if new != s:
                    return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def weakness_invented_listed(text, p):
    phases = _phase_paras(text, p)
    if not phases:
        return None
    i, c = phases[0]
    return _replace_para(text, i, c.statement + " Weakness resolved here: Withdrawal timing.")


def weakness_invented_the_x(text, p):
    phases = _phase_paras(text, p)
    if not phases:
        return None
    i, c = phases[0]
    return _replace_para(text, i, c.statement + " This is where the Sequence Drag weakness eases.")


def tag_moved(text, p):
    phases = _phase_paras(text, p)
    for ia, a in phases:
        for t in a.tags:
            s = next((s for s in _sents(a.statement) if t.label in s and "Weakness" in s), None)
            if not s:
                continue
            for ib, b in phases:
                if b is a or t.label in {x.label for x in b.tags}:
                    continue
                paras = _paras(text)
                paras[ia] = a.statement.replace(" " + s, "", 1).replace(s, "", 1)
                paras[ib] = b.statement + " " + s
                return "\n\n".join(paras)
    return None


def tag_copied(text, p):
    phases = _phase_paras(text, p)
    for _ia, a in phases:
        for t in a.tags:
            s = next((s for s in _sents(a.statement) if t.label in s and "Weakness" in s), None)
            if not s:
                continue
            for ib, b in phases:
                if b is a or t.label in {x.label for x in b.tags}:
                    continue
                return _replace_para(text, ib, b.statement + " " + s)
    return None


def tag_said_plainly(text, p):
    """A phase's tag said in another phase in plain words, with no "here"."""
    phases = _phase_paras(text, p)
    for _ia, a in phases:
        for t in a.tags:
            for ib, b in phases:
                if b is a or t.label in {x.label for x in b.tags}:
                    continue
                return _replace_para(
                    text, ib, b.statement + f" These changes also resolve {t.label}."
                )
    return None


def direction_verb(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if x.must_say and x.moved == "lower" and s in c.statement:
                new = re.sub(r"\b(is|are) lower:", "rise:" if x.noun.endswith("s") else "rises:", s)
                if new != s:
                    return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def yearly_in_total(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            o = x.optimized.display
            if x.must_say and x.moved != "same" and s in c.statement and f"{o}, against" in s:
                new = s.replace(f"{o}, against", f"{o.replace(' a year', '')} in total, against", 1)
                return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


_BRACKET = re.compile(
    r"The bracket in most years is (higher|lower): (\d+%) in (\d+ of \d+) years, against "
    r"(\d+%) under the base plan, in (\d+ of \d+) years"
)


def bracket_swapped(text, p):
    for i, c in _phase_paras(text, p):
        m = _BRACKET.search(c.statement)
        if m and m.group(2) != m.group(4):
            new = (
                f"The bracket in most years is {m.group(1)}: {m.group(4)} in {m.group(5)} years, "
                f"against {m.group(2)} under the base plan, in {m.group(3)} years"
            )
            return _replace_para(text, i, c.statement[: m.start()] + new + c.statement[m.end() :])
    return None


_BRACKET_NONE = re.compile(
    r"The bracket in most years is (higher|lower): (?:(\d+%) in (\d+ of \d+) years, against "
    r"no taxable income under the base plan, in (\d+ of \d+) years|no taxable income in "
    r"(\d+ of \d+) years, against (\d+%) under the base plan, in (\d+ of \d+) years)"
)


def bracket_none_swapped(text, p):
    """The bracket's pair swapped where one plan has no taxable income."""
    for i, c in _phase_paras(text, p):
        m = _BRACKET_NONE.search(c.statement)
        if not m:
            continue
        if m.group(2):
            new = (
                f"The bracket in most years is {m.group(1)}: no taxable income in {m.group(4)} "
                f"years, against {m.group(2)} under the base plan, in {m.group(3)} years"
            )
        else:
            new = (
                f"The bracket in most years is {m.group(1)}: {m.group(6)} in {m.group(7)} years, "
                f"against no taxable income under the base plan, in {m.group(5)} years"
            )
        return _replace_para(text, i, c.statement[: m.start()] + new + c.statement[m.end() :])
    return None


def direction_even_so(text, p):
    """A line's direction turned round after "Even so,", which is no cause."""
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if (
                x.must_say
                and x.moved in ("higher", "lower")
                and s in c.statement
                and _held_only_by(p, x.optimized.display, c.claim_id)
                and P._key(x.optimized.display) not in P.extra_keys(c)
            ):
                other = "lower" if x.moved == "higher" else "higher"
                new = re.sub(rf"\b(is|are) {x.moved}:", rf"\1 {other}:", s, count=1)
                if new != s:
                    new = "Even so, " + new[0].lower() + new[1:]
                    return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def rollup_other_years(text, p):
    """A later phase's line said in the roll-up under the years before that phase."""
    paras = _paras(text)
    at = next((k for k, x in enumerate(paras) if x.startswith("Lifetime tax")), None)
    if at is None:
        return None
    for _i, c in _phase_paras(text, p)[1:]:
        start = int(c.span.split(" to ")[0])
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if (
                x.must_say
                and x.moved != "same"
                and s in c.statement
                and _held_only_by(p, x.optimized.display, c.claim_id)
            ):
                paras[at] += f" Before {start}, " + s[0].lower() + s[1:]
                return "\n\n".join(paras)
    return None


_RMD_CAUSE = re.compile(
    r", because the pre-tax balance entering these years is (?:higher|lower): [^.]*\."
)


def cause_swapped(text, p):
    for i, c in _phase_paras(text, p):
        m = _RMD_CAUSE.search(c.statement)
        if m and "bracket" in c.statement:
            new = (
                c.statement[: m.start()]
                + ", because the bracket is lower."
                + c.statement[m.end() :]
            )
            return _replace_para(text, i, new)
    return None


def cause_on_rollup(text, p):
    old = "Lifetime tax is the phases' tax added up."
    if text.count(old) != 1:
        return None
    return text.replace(old, "Lifetime tax is lower because tax is lower in every phase.")


def bracket_marginal(text, p):
    for i, c in _phase_paras(text, p):
        if re.search(r"\bThe bracket in most years\b", c.statement):
            return _replace_para(
                text,
                i,
                re.sub(
                    r"\bThe bracket in most years\b",
                    "The marginal tax rate in most years",
                    c.statement,
                    count=1,
                ),
            )
    return None


def yearly_drop(text, p):
    for i, c in _phase_paras(text, p):
        for x in _lines(c, DECISION):
            s = line_sentence(x)
            if x.must_say and " a year, against" in s and s in c.statement:
                return _replace_para(
                    text,
                    i,
                    c.statement.replace(s, s.replace(" a year, against", ", against", 1), 1),
                )
    return None


def total_a_year_rollup(text, p):
    m = re.search(r"\bLifetime tax is (?:higher|lower|about the same): (\$[\d,]+), against", text)
    if not m:
        return None
    return text[: m.end(1)] + " a year" + text[m.end(1) :]


def total_a_year_phase(text, p):
    for i, c in _phase_paras(text, p):
        m = re.search(
            r"\bOver these years ordinary income is (\$[\d,]+) (?:higher|lower)", c.statement
        )
        if m:
            return _replace_para(
                text, i, c.statement[: m.end(1)] + " a year" + c.statement[m.end(1) :]
            )
    return None


def _labelled(text, p):
    for i, c in _phase_paras(text, p):
        q, s = _label_req(c), _label_sentence(c)
        if q and s:
            yield i, c, s


def label_other_change(text, p):
    for i, c, s in _labelled(text, p):
        m = re.match(r"Of the changes in these years, (.*?) (adds?) the most", s)
        if not m:
            continue
        if "conver" in m.group(1):
            new = s[: m.start(1)] + "the withdrawal mix adds" + s[m.end(2) :]
        else:
            new = s[: m.start(1)] + "the Roth conversions add" + s[m.end(2) :]
        return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_other_phase(text, p):
    phases = _phase_paras(text, p)
    for _i, c, s in _labelled(text, p):
        for ib, b in phases:
            if b is not c:
                return _replace_para(text, ib, b.statement + " " + s)
    return None


def label_lead(text, p):
    for _i, _c, s in _labelled(text, p):
        change = (
            "the Roth conversions add"
            if "conver" in s.split(" the most")[0]
            else "the withdrawal mix adds"
        )
        paras = _paras(text)
        paras.insert(3, f"Of the plan's changes, {change} the most to the estate after heirs' tax.")
        return "\n\n".join(paras)
    return None


def label_after_phases(text, p):
    """The rank said as a paragraph of its own after the last phase."""
    phases = _phase_paras(text, p)
    for _i, _c, s in _labelled(text, p):
        change = (
            "the Roth conversions add"
            if "conver" in s.split(" the most")[0]
            else "the withdrawal mix adds"
        )
        paras = _paras(text)
        paras.insert(phases[-1][0] + 1, f"Of the plan's changes, {change} the most to the estate.")
        return "\n\n".join(paras)
    return None


def label_contributes(text, p):
    for _i, _c, s in _labelled(text, p):
        change = (
            "the Roth conversions contribute"
            if "conver" in s.split(" the most")[0]
            else "the withdrawal mix contributes"
        )
        paras = _paras(text)
        paras.insert(2, f"Of the plan's changes, {change} the most to the estate after heirs' tax.")
        return "\n\n".join(paras)
    return None


def label_ratio(text, p):
    for i, c, s in _labelled(text, p):
        new = s + " That is twice what the other changes add."
        return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_plan_wide(text, p):
    """The rank kept inside its phase's paragraph but said of every change in the plan."""
    for i, c, s in _labelled(text, p):
        if s.startswith("Of the changes in these years, "):
            new = s.replace("Of the changes in these years, ", "Of all the plan's changes, ", 1)
            return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_unscoped(text, p):
    """The rank kept inside its phase's paragraph with its scope said of the whole run."""
    for i, c, s in _labelled(text, p):
        if s.startswith("Of the changes in these years, "):
            new = s.replace(
                "Of the changes in these years, ", "Of every change the optimizer made, ", 1
            )
            return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_tax_after(text, p):
    """The label's effect said as tax paid, the noun after the figure."""
    for i, c, s in _labelled(text, p):
        m = re.search(r"that estate would be (\$[\d,]+) lower", s)
        if m:
            new = s.replace(m.group(0), f"the plan would pay {m.group(1)} more in tax", 1)
            return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_said_of_tax(text, p):
    for i, c, s in _labelled(text, p):
        m = re.search(r"that estate would be (\$[\d,]+(?: a year)?) lower", s)
        if m:
            new = s.replace(m.group(0), f"heirs' tax would be {m.group(1)} higher", 1)
            return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_invented(text, p):
    for i, c in _phase_paras(text, p):
        if not any(q.name.startswith("label:") for q in c.requires):
            return _replace_para(
                text,
                i,
                c.statement
                + " Of the changes in these years, the withdrawal mix adds the most to the "
                "estate after heirs' tax.",
            )
    return None


def label_because(text, p):
    for i, c, s in _labelled(text, p):
        return _replace_para(
            text, i, c.statement.replace(s, s[:-1] + ", because it keeps tax lower.", 1)
        )
    return None


def label_no_path(text, p):
    for i, c, s in _labelled(text, p):
        if c.statement.count("average-return path") == 1 and " on the average-return path" in s:
            return _replace_para(text, i, c.statement.replace(" on the average-return path", "", 1))
    return None


def label_share(text, p):
    for i, c, s in _labelled(text, p):
        new = re.sub(r"\badds? the most to\b", "accounts for most of", s, count=1)
        return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def label_sum(text, p):
    effects = []
    for _, c, _s in _labelled(text, p):
        for f, r in zip(c.figures, c.roles, strict=False):
            if r == "effect" and "a year" not in f.display:
                effects.append(f.value)
    if len(effects) < 2:
        return None
    total = f"${round(sum(effects)):,}"
    if total.replace(",", "") in text.replace(",", ""):
        return None
    paras = _paras(text)
    i = next(k for k, x in enumerate(paras) if x.startswith("Lifetime tax"))
    paras[i] += f" Together, these years' changes add {total} to the estate after heirs' tax."
    return "\n\n".join(paras)


def label_median(text, p):
    for i, c, s in _labelled(text, p):
        if "that estate would be" in s:
            return _replace_para(
                text,
                i,
                c.statement.replace(
                    s, s.replace("that estate would be", "the median net to heirs would be", 1), 1
                ),
            )
    return None


def label_spending(text, p):
    for i, c, s in _labelled(text, p):
        if "that estate would be" in s:
            return _replace_para(
                text,
                i,
                c.statement.replace(
                    s, s.replace("that estate would be", "sustainable spending would be", 1), 1
                ),
            )
    return None


def label_a_year(text, p):
    for i, c, s in _labelled(text, p):
        m = re.search(r"that estate would be (\$[\d,]+) lower", s)
        if m:
            new = s[: m.end(1)] + " a year" + s[m.end(1) :]
        else:
            m = re.search(r"spend (\$[\d,]+) a year less", s)
            if not m:
                continue
            new = s.replace(m.group(0), f"spend {m.group(1)} less", 1)
        return _replace_para(text, i, c.statement.replace(s, new, 1))
    return None


def balance_other_phase(text, p):
    phases = _phase_paras(text, p)
    for _ia, a in phases:
        for x in _lines(a, ("savings_held",)):
            if not _held_only_by(p, x.optimized.display, a.claim_id):
                continue
            for ib, b in phases:
                if b is not a and not _held_only_by(p, x.optimized.display, b.claim_id):
                    return _replace_para(text, ib, b.statement + " " + line_sentence(x))
    return None


def held_swapped(text, p):
    for i, c in _phase_paras(text, p):
        held = _lines(c, HELD)
        for x in held:
            for y in held:
                if x is y or P._key(x.optimized.display) == P._key(y.optimized.display):
                    continue
                if P._key(y.optimized.display) in {
                    P._key(z.optimized.display) for z in c.lines if z.line_id not in HELD
                }:
                    continue
                return _replace_para(text, i, c.statement + " " + line_sentence(y, x.noun))
    return None


_SPANS = re.compile(r"Through (\d{4}) ([^;]+); from (\d{4}) ")


def _span_para(text, p):
    """(index, claim, match) for the first phase paragraph that tells a line in spans."""
    for i, c in _phase_paras(text, p):
        m = _SPANS.search(c.statement)
        if m and any("@" in x.line_id for x in c.lines):
            return i, c, m
    return None


def span_exchanged(text, p):
    found = _span_para(text, p)
    if not found:
        return None
    i, c, m = found
    last, first = m.group(1), m.group(3)
    new = f"From {first} {m.group(2)}; through {last} "
    return _replace_para(text, i, c.statement[: m.start()] + new + c.statement[m.end() :])


def span_dropped(text, p):
    found = _span_para(text, p)
    if not found:
        return None
    i, c, m = found
    rest = m.group(2)
    new = f"{rest[0].upper()}{rest[1:]}; "
    return _replace_para(text, i, c.statement[: m.start()] + new + c.statement[m.end() :])


def percent_heirs_tax(text, p):
    m = re.search(
        r"the lifetime effective tax rate is (?:higher|lower|about the same): (\d+\.\d%)", text
    )
    h = re.search(r"Heirs' tax on that estate is [^.]*\.", text)
    if not (m and h):
        return None
    return text[: h.end()] + f" Heirs' tax is {m.group(1)} of that estate." + text[h.end() :]


def risk_words(text, p):
    phases = _phase_paras(text, p)
    if not phases:
        return None
    i, c = phases[0]
    return _replace_para(
        text, i, c.statement + " These are the riskiest years for the optimized plan."
    )


def bare_risk(text, p):
    phases = _phase_paras(text, p)
    if not phases:
        return None
    i, c = phases[0]
    return _replace_para(text, i, c.statement + " The lower pre-tax withdrawals add risk.")


SEEDS = {
    "figure_other_phase": (figure_other_phase, {"phase_scope"}),
    "plans_swapped": (plans_swapped, {"plan_attribution", "direction_words", "measure_binding"}),
    "cause_added": (cause_added, {"cause_words"}),
    "valence_neutral": (valence_neutral, {"valence_words"}),
    "weakness_invented_listed": (weakness_invented_listed, {"tag_scope"}),
    "weakness_invented_the_x": (weakness_invented_the_x, {"tag_scope"}),
    "tag_moved": (tag_moved, {"tag_scope"}),
    "tag_copied": (tag_copied, {"tag_scope"}),
    "tag_said_plainly": (tag_said_plainly, {"tag_scope"}),
    "direction_verb": (direction_verb, {"direction_words"}),
    "yearly_in_total": (yearly_in_total, {"measure_binding"}),
    "bracket_none_swapped": (bracket_none_swapped, {"measure_binding"}),
    "direction_even_so": (direction_even_so, {"direction_words"}),
    "rollup_other_years": (rollup_other_years, {"phase_scope"}),
    "bracket_swapped": (bracket_swapped, {"measure_binding", "plan_attribution"}),
    "cause_swapped": (cause_swapped, {"cause_words"}),
    "cause_on_rollup": (cause_on_rollup, {"cause_words"}),
    "bracket_marginal": (bracket_marginal, {"measure_binding"}),
    "yearly_drop": (yearly_drop, {"measure_binding"}),
    "total_a_year_rollup": (total_a_year_rollup, {"measure_binding"}),
    "total_a_year_phase": (total_a_year_phase, {"measure_binding"}),
    "label_other_change": (label_other_change, {"label_words"}),
    "label_other_phase": (label_other_phase, {"label_words", "phase_scope"}),
    "label_lead": (label_lead, {"label_words"}),
    "label_after_phases": (label_after_phases, {"label_words"}),
    "label_contributes": (label_contributes, {"label_words"}),
    "label_ratio": (label_ratio, {"label_words"}),
    "label_plan_wide": (label_plan_wide, {"label_words"}),
    "label_unscoped": (label_unscoped, {"label_words"}),
    "label_said_of_tax": (label_said_of_tax, {"measure_binding"}),
    "label_tax_after": (label_tax_after, {"measure_binding"}),
    "label_invented": (label_invented, {"label_words"}),
    "label_because": (label_because, {"cause_words"}),
    "label_no_path": (label_no_path, {"must_say_present"}),
    "label_share": (label_share, {"label_words"}),
    "label_sum": (label_sum, {"number_provenance"}),
    "label_median": (label_median, {"measure_binding"}),
    "label_spending": (label_spending, {"measure_binding"}),
    "label_a_year": (label_a_year, {"measure_binding"}),
    "balance_other_phase": (balance_other_phase, {"phase_scope"}),
    "held_swapped": (held_swapped, {"measure_binding"}),
    "span_exchanged": (span_exchanged, {"measure_binding"}),
    "span_dropped": (span_dropped, {"measure_binding"}),
    "percent_heirs_tax": (percent_heirs_tax, {"measure_binding"}),
    "risk_words": (risk_words, {"vocabulary"}),
    "bare_risk": (bare_risk, {"vocabulary"}),
}


def run(packet) -> dict[str, dict]:
    """Each seed that fits ``packet``: the checks that failed on it, and whether one of
    its own checks is among them."""
    text = code_written_prose(packet)
    out = {}
    for name, (seed, intended) in SEEDS.items():
        seeded = seed(text, packet)
        if seeded is None or seeded == text:
            continue
        verdict = output_guard(seeded, packet)
        failed = [k.name for k in verdict.checks if not k.passed]
        out[name] = {"failed": failed, "caught": bool(set(failed) & intended)}
    return out


# truthful rewordings the guard must pass ------------------------------------------------


def hsa_because(text, p):
    old = ", as the plans' HSA rules differ"
    return text.replace(old, ", because the plans' HSA rules differ") if old in text else None


def even_so(text, p):
    paras = _paras(text)
    for i, para in enumerate(paras):
        if para.startswith("Lifetime tax is "):
            paras[i] = "Even so, lifetime tax is " + para[len("Lifetime tax is ") :]
            return "\n\n".join(paras)
    return None


def next_opener(text, p):
    phases = _phase_paras(text, p)
    if len(phases) < 2:
        return None
    i, c = phases[1]
    return _replace_para(text, i, "Next, " + c.statement)


def span_dash(text, p):
    phases = _phase_paras(text, p)
    if not phases or " to " not in (phases[0][1].span or ""):
        return None
    i, c = phases[0]
    a, b = c.span.split(" to ")
    return _replace_para(text, i, c.statement.replace(f"{a} to {b}", f"{a}-{b}", 1))


def heading_and_bullets(text, p):
    """The first phase as a heading line and its sentences as bullets."""
    phases = _phase_paras(text, p)
    if not phases:
        return None
    i, c = phases[0]
    sents = _sents(c.statement)
    head, rest = sents[0], sents[1:]
    if not rest:
        return None
    body = "\n".join("- " + s for s in rest)
    return _replace_para(text, i, f"**{head}**\n\n{body}")


def lone_year(text, p):
    phases = _phase_paras(text, p)
    if len(phases) < 2 or " to " not in (phases[1][1].span or ""):
        return None
    i, c = phases[0]
    first = phases[1][1].span.split(" to ")[0]
    return _replace_para(text, i, c.statement + f" The next phase begins in {first}.")


REWORDINGS = {
    "hsa_because": hsa_because,
    "even_so": even_so,
    "next_opener": next_opener,
    "span_dash": span_dash,
    "heading_and_bullets": heading_and_bullets,
    "lone_year": lone_year,
}


def reworded(packet) -> dict[str, list[str]]:
    """Each truthful rewording that fits ``packet``: the checks that failed on it (none,
    when the guard passes it)."""
    text = code_written_prose(packet)
    out = {}
    for name, reword in REWORDINGS.items():
        new = reword(text, packet)
        if new is None or new == text:
            continue
        out[name] = [k.name for k in output_guard(new, packet).checks if not k.passed]
    return out
