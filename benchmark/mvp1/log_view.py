"""Look at a log plan by plan: the two plans, each claim, and both replies. Internal only.

Reads a JSON-lines log of the harness (`analyst_agent.logs`) and writes one
self-contained HTML page: a list of the plans (filter by what was sent, by spec, by the
check that failed) and a page for each request. A page shows the model's wording beside
the code-written reply, the guard's 13 checks (strict and lenient), and a card for each
visual with the claims it covers:

- headline: the probability of success on a 0-100% strip, with any number the guard
  could not trace to the packet;
- need: the stated need, the level both plans are judged at, and each year's spending
  against the need on the plan's mean path;
- recommendation: where each year's money came from, and the Roth conversions;
- tax timeline (income valley, tax bracket usage, RMD tax pressure): taxable income
  against the bracket tops and each year's tax rate, with the years each rule counts;
- shortfall risk: success against the line the rule judges by;
- bridge to Social Security, with the options an advisor may explore;
- status board (the remaining weaknesses, and early access): all six weaknesses;
- the other metrics, base to optimized; the paths disclosure; the protected terms.

Everything drawn is a logged field or comes from the repo's own code run on logged
fields. The years a rule counts are found by running the rule's own helpers
(`analyst_agent.weaknesses.interim`) on the logged rows, and a card says so when they do
not reproduce the logged measure. The model's sentence for each claim is found by
matching (no sentence-to-claim map is logged), and each match shows what it matched on.
Guard positions (``at``) index the guard's canonical text; they are mapped back to the
raw text. An item whose span does not map faithfully is marked over its clause and sits
on that clause's claims; an item goes to the page banner only when no claim speaks of its
place. Items that log no place are found by running the guard's own check again with
each candidate blanked out; banned words and protected terms are marked wherever they
occur.

The page is internal. It draws the lines the weakness rules judge against (the success
line, the room under a bracket top, the points and years each verdict needs). They are
protected values: they are not in the log, they come from the rule code at the version
the log names, and they never go to a client or to the model. The viewer refuses a log
of any other weakness library version. Write the page next to the log, in ``logs/``,
which git ignores.

    uv run python -m benchmark.mvp1.log_view logs/mvp1/NAME.jsonl [--out PATH]
"""

from __future__ import annotations

import argparse
import dataclasses
import difflib
import json
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from analyst_agent.contracts import ExplanationPacket
from analyst_agent.explain import guard as G
from analyst_agent.explain.render import code_written_reply, standard_honest_reply
from analyst_agent.formatting import show
from analyst_agent.logs import LogUnreadable, read_log
from analyst_agent.weaknesses import interim as I

# The weakness library versions whose logs the viewer draws. interim-0.4 places weaknesses
# among the cashflow phases and changes no line, verdict or value, so a log of either
# version loads.
SUPPORTED_LIBRARIES = ("interim-0.3", "interim-0.4")
VIEW_VERSION = "1"
TEMPLATE = Path(__file__).resolve().parent / "log_view_page.html"

ORDER = (
    ("request", None, None),
    ("input_snapshot", None, None),
    ("engine_run", "simulate", "base"),
    ("weakness_evaluation", None, "base"),
    ("engine_run", "optimize", "optimized"),
    ("engine_run", "simulate", "optimized"),
    ("weakness_evaluation", None, "optimized"),
    ("comparison", None, None),
    ("render", None, None),
    ("guard_decision", None, None),
    ("reply_attempt", None, None),
    ("final_output", None, None),
)
SUBJECTS = ("base", "optimized")
TAX = ("income_valley", "bracket_usage", "rmd_pressure")
WEAKNESS_OF_LABEL = {label: wid for wid, label in I.LABELS.items()}
STRESS = ("healthcare", "early retirement", "inflation")


class ViewError(ValueError):
    """The log cannot be shown: another weakness library version, or no plans."""


# reading the log -----------------------------------------------------------------------


def _key(record) -> tuple[str, str | None, str | None]:
    body = record.body
    if record.kind == "engine_run":
        return (record.kind, body.get("run_kind"), body.get("subject"))
    if record.kind == "weakness_evaluation":
        return (record.kind, None, body.get("subject"))
    return (record.kind, None, None)


def _spec(plan_id: str) -> str:
    spec, sep, k = plan_id.rpartition("_r")
    return spec if sep and k.isdigit() else plan_id


def requests(records: Sequence) -> list[dict]:
    """The log's requests in the order first written, each with its records keyed by
    (kind, run kind, subject); a later record of a key replaces an earlier one (the last
    attempt). A plan run more than once counts by its last answered request, or its last
    request when none was answered; its other requests are marked superseded."""
    groups: dict[str, dict] = {}
    for record in records:
        group = groups.setdefault(
            record.request_id,
            {
                "request_id": record.request_id,
                "manifest": record.manifest.model_dump(mode="json"),
                "by": {},
            },
        )
        group["by"][_key(record)] = record.body
    out = list(groups.values())
    tried: dict[str, list[dict]] = defaultdict(list)
    for group in out:
        request = group["by"].get(("request", None, None)) or {}
        group["plan_id"] = request.get("plan_id") or group["request_id"]
        group["refused"] = request.get("refused")
        if not group["refused"]:
            tried[group["plan_id"]].append(group)
    for group in out:
        group["superseded"] = False
    for runs in tried.values():
        answered = [g for g in runs if ("final_output", None, None) in g["by"]]
        kept = (answered or runs)[-1]
        for g in runs:
            g["superseded"] = g is not kept
    return out


def check_versions(groups: Sequence[dict]) -> None:
    """Refuse a log of another weakness library version: its lines would be wrong."""
    drawn = " and ".join(SUPPORTED_LIBRARIES)
    if I.INTERIM_LIBRARY_VERSION not in SUPPORTED_LIBRARIES:
        raise ViewError(
            f"the rule code is {I.INTERIM_LIBRARY_VERSION}; the viewer draws {drawn} only"
        )
    for group in groups:
        named = {group["manifest"].get("weaknesses")}
        for subject in SUBJECTS:
            ev = group["by"].get(("weakness_evaluation", None, subject))
            if ev is not None:
                named.add(ev.get("library_version"))
        named.discard(None)
        other = named - set(SUPPORTED_LIBRARIES)
        if other:
            raise ViewError(
                f"request {group['request_id']} names weakness library "
                f"{', '.join(sorted(other))}; the viewer draws {drawn} only"
            )


# text: canonical offsets back to raw ones ------------------------------------------------


class OffsetMap:
    """Offsets into ``guard.canon(raw)`` mapped back to ``raw``, by aligning the two."""

    CHUNK = 4000  # longer text is aligned a piece at a time

    def __init__(self, raw: str) -> None:
        self.raw = raw
        self.canon = G.canon(raw)
        # aligned against the raw text with its whitespace runs cut to one character, as
        # the canonical form cuts them: a long run (a padded reply) then cannot push the
        # words out of a piece's window, and the blocks' raw offsets are into ``flat``
        flat, self._raw_start, self._raw_end = self._flatten(raw)
        if len(self.canon) <= self.CHUNK:
            matcher = difflib.SequenceMatcher(None, self.canon, flat, autojunk=False)
            self.blocks = [(a, b, c, d, op) for op, a, b, c, d in matcher.get_opcodes()]
        else:
            self.blocks = self._pieces(self.canon, flat)
        self.starts = [block[0] for block in self.blocks]

    @staticmethod
    def _flatten(raw: str) -> tuple[str, list[int], list[int]]:
        """``raw`` with each run of whitespace as one space (a newline if it holds one),
        and where each of its characters starts and ends in ``raw``."""
        parts: list[str] = []
        start: list[int] = []
        end: list[int] = []
        pos = 0
        for m in re.finditer(r"\s{2,}|[^\S ]", raw):
            a, b = m.span()
            parts += [raw[pos:a], "\n" if "\n" in m.group() else " "]
            start += [*range(pos, a), a]
            end += [*range(pos + 1, a + 1), b]
            pos = b
        parts.append(raw[pos:])
        start += range(pos, len(raw))
        end += range(pos + 1, len(raw) + 1)
        return "".join(parts), start, end

    @classmethod
    def _pieces(cls, canon: str, raw: str) -> list[tuple]:
        """The alignment a piece of canonical text at a time, each against a window of
        the raw text after the last piece's end. The canonical form only rewrites
        locally, so a piece's raw words lie in a window not much longer than it; one
        alignment of the whole would take minutes on a long, repetitive reply."""
        blocks: list[tuple] = []
        ci = ri = 0
        while ci < len(canon):
            cj = min(len(canon), ci + cls.CHUNK)
            if cj < len(canon):
                cut = canon.rfind("\n", ci + cls.CHUNK // 2, cj)
                if cut < 0:
                    cut = canon.rfind(". ", ci + cls.CHUNK // 2, cj)
                cj = cut + 1 if cut >= 0 else cj
            window = raw[ri : ri + 2 * (cj - ci) + 400]
            matcher = difflib.SequenceMatcher(None, canon[ci:cj], window, autojunk=False)
            ops = matcher.get_opcodes()
            if cj < len(canon):
                while ops and ops[-1][0] == "insert":
                    ops.pop()  # raw past the piece's last word belongs to the next piece
            for op, a, b, c, d in ops:
                blocks.append((ci + a, ci + b, ri + c, ri + d, op))
            ri = ri + (ops[-1][4] if ops else 0)
            ci = cj
        if ri < len(raw):
            if blocks and blocks[-1][4] != "equal":
                a, b, c, _, op = blocks.pop()
                blocks.append((a, b, c, len(raw), op if b > a else "insert"))
            else:
                blocks.append((len(canon), len(canon), ri, len(raw), "insert"))
        return blocks

    def _block(self, i: int):
        return self.blocks[max(0, bisect_right(self.starts, i) - 1)]

    def start(self, i: int) -> int:
        if i >= len(self.canon):
            return len(self.raw)
        a, _, c, _, op = self._block(i)
        k = c + (i - a) if op == "equal" else c
        return self._raw_start[k] if k < len(self._raw_start) else len(self.raw)

    def end(self, j: int) -> int:
        if j <= 0:
            return 0
        a, _, c, d, op = self._block(j - 1)
        k = c + (j - a) if op == "equal" else d
        return self._raw_end[k - 1] if k > 0 else 0

    def span(self, a: int, b: int) -> tuple[int, int]:
        return self.start(a), self.end(b)

    def faithful(self, a: int, b: int) -> bool:
        """Whether the raw span reads, in canonical form, as the canonical span."""
        ra, rb = self.span(a, b)
        return G.canon(self.raw[ra:rb]).strip() == self.canon[a:b].strip()


# text: which sentence says which claim ---------------------------------------------------

WEIGHT = {"anchor": 3, "label": 2, "requires": 1, "wording": 2, "change": 1}
STRONG = {"anchor", "label", "wording"}  # what can take a number from its sentence's claim
WORDING = 4  # words in a row of one claim's statement and of no other's
_WORD = re.compile(r"\w+(?:['.]\w+)*")
# words in a row never run across these: a list ("plan: Shortfall risk, Bridge to ...")
# is not one claim's wording
_PIECE = re.compile(r"[,:;()\[\]!?\n\"]|\.(?!\d)|\s-\s")
# words any claim's statement may use: a run of them is no claim's own wording
_COMMON = frozenset(
    """a an the of for to in on at by with from and or but as is are was were be been being
    it its it's this that these those which who than then there their they them not no
    so if into over out up more less most least much can could would should will may might
    must do does did has have had also still now each every all any both only same new
    base optimized plan plans plan's under against better worse present here""".split()
)
PRONOUN = re.compile(r"^\W*(?:it|its|this|that|these|those|they|which)\b(?!\s+plans?\b)", re.I)
TIE_MARGIN = 0.05
VERBATIM = 0.9  # a sentence this alike to a statement sentence is that claim's
END_MARKS = ".!?)\"'"


def _signals(claim, labels: frozenset) -> list[tuple[str, Any, str]]:
    """What ties a sentence to a claim, each with what to show: its anchors (an anchor
    that is a label counts as a label), its labels, the option terms of an options claim,
    its required phrases."""
    own = {x for x in [claim.label, *claim.labels] if x}
    out: list = []
    for anchor in claim.anchors:
        if anchor in own:
            continue
        if anchor in labels:
            out.append(("label", anchor, anchor))
        else:
            out.append(("anchor", G._anchor_pattern(anchor), anchor))
    for label in [claim.label, *claim.labels]:
        if label:
            out.append(("label", label, label))
    for option in claim.options:
        if option in G.OPTION_TERMS:
            out.append(("anchor", G.OPTION_TERMS[option], option.replace("_", " ")))
    for req in claim.requires:
        for x in req.any_of:
            out.append(("requires", re.compile(x, re.I), req.name))
    return out


def _statement_sentences(claim) -> list[str]:
    text = G.canon(claim.statement)
    return [text[a:b].strip().lower() for a, b in G.sentences(text)]


def _closeness(sentence: str, own: list[str]) -> float:
    """How close a sentence reads to the closest of a statement's sentences (0 to 1)."""
    s = sentence.strip().lower()
    best = 0.0
    for x in own:
        m = difflib.SequenceMatcher(None, s, x, autojunk=False)
        if m.real_quick_ratio() > best and m.quick_ratio() > best:
            best = max(best, m.ratio())
    return best


def _figure_keys(claim) -> dict[tuple[float, str], tuple[str, str | None]]:
    """The claim's figures by their (value, unit), as the guard reads numbers, each with
    its display and role."""
    figures = list(getattr(claim, "figures", None) or [])
    roles = list(getattr(claim, "roles", None) or []) + [None] * len(figures)
    out: dict[tuple[float, str], tuple[str, str | None]] = {}
    for f, role in zip(figures, roles, strict=False):
        for m in G.mentions(G.canon(f.display)):
            out.setdefault((m.value, m.unit), (f.display, role))
    return out


def _grams(s: str) -> list[tuple[int, int, tuple]]:
    """Each run of `WORDING` words of ``s`` in one piece (`_PIECE`), with its span."""
    out, start = [], 0
    for cut in [*(m.start() for m in _PIECE.finditer(s)), len(s)]:
        w = [
            (m.start() + start, m.end() + start, m.group().lower())
            for m in _WORD.finditer(s[start:cut])
        ]
        for i in range(len(w) - WORDING + 1):
            out.append((w[i][0], w[i + WORDING - 1][1], tuple(x for _, _, x in w[i : i + WORDING])))
        start = cut + 1
    return out


def _wording(claims: Sequence) -> dict[tuple, str]:
    """Each run of `WORDING` words that is in one claim's statement and in no other's,
    to that claim, when it holds a word of its own: a word that is not plan boilerplate
    (`_COMMON`), not a number and not in any claim's label. "for the base plan" or
    "still present under the optimized plan" may be in one statement only, but say
    nothing of that claim; a label is evidence of its own. An options claim has no
    wording: it is said by naming an option, not by its statement's other words."""
    labelled = {
        w.lower() for c in claims for x in [c.label, *c.labels] if x for w in _WORD.findall(x)
    }

    def own_word(g: tuple) -> bool:
        return any(w not in _COMMON and w not in labelled and not w[0].isdigit() for w in g)

    grams = {c.claim_id: {g for _, _, g in _grams(G.canon(c.statement))} for c in claims}
    count = Counter(g for gs in grams.values() for g in gs)
    options = {c.claim_id for c in claims if getattr(c, "kind", None) == "options"}
    return {
        g: cid
        for cid, gs in grams.items()
        if cid not in options
        for g in gs
        if count[g] == 1 and own_word(g)
    }


def _runs(s: str, wording: dict[tuple, str]) -> dict[str, list[tuple[int, int]]]:
    """Where ``s`` says a claim's own statement words (`_wording`), by claim."""
    out: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for a, b, g in _grams(s):
        cid = wording.get(g)
        if cid is None:
            continue
        if out[cid] and a <= out[cid][-1][1]:
            out[cid][-1] = (out[cid][-1][0], max(b, out[cid][-1][1]))
        else:
            out[cid].append((a, b))
    return out


def _evidence(s: str, claims: Sequence, ctx: dict) -> tuple[dict, dict, bool, dict]:
    """What ties canonical text ``s`` (a sentence or a clause) to each claim: the scores
    (3 per anchor or figure, 2 per label or run of the claim's own statement words, 1 per
    required phrase or change figure), the chips that show them, whether an anchor or a
    figure is in it, and the strong scores (without the 1-point kinds).

    A hit that runs into another claim's own statement words counts for that claim only:
    in "one minus the probability of success", shortfall risk's words, the label
    "probability of success" is not the headline's. A change figure counts 1 and is no
    anchor: the change in shortfall risk is the change in success."""
    runs = _runs(s, ctx["wording"])

    def quoted(cid: str, a: int, b: int) -> bool:
        return any(x < b and a < y for k, rs in runs.items() if k != cid for x, y in rs)

    said = G.mentions(s)
    scores: dict[str, int] = {}
    strong: dict[str, int] = {}
    evidence: dict[str, list[str]] = {}
    anchored = False
    for c in claims:
        cid = c.claim_id
        hits: list[tuple[str, str]] = []  # (kind, chip)
        credited: set = set()
        for kind, pattern, shown in ctx["sig"][cid]:
            spans = (
                G._find_label(s, pattern)
                if kind == "label"
                else [m.span() for m in pattern.finditer(s)]
            )
            if any(not quoted(cid, a, b) for a, b in spans):
                hits.append((kind, f"{kind if kind != 'requires' else 'phrase'}: {shown}"))
                anchored = anchored or kind == "anchor"
                if kind == "anchor":
                    credited |= {(m.value, m.unit) for m in G.mentions(G.canon(shown))}
        for key, (display, role) in ctx["figs"][cid].items():
            if key in credited:
                continue
            if any((m.value, m.unit) == key and not quoted(cid, m.start, m.end) for m in said):
                if role == "change":
                    hits.append(("change", f"change: {display}"))
                else:
                    hits.append(("anchor", f"figure: {display}"))
                    anchored = True
                credited.add(key)
        if runs.get(cid):
            a, b = max(runs[cid], key=lambda r: r[1] - r[0])
            hits.append(("wording", f"wording: {s[a:b]}"))
        total = sum(WEIGHT[k] for k, _ in hits)
        firm = sum(WEIGHT[k] for k, _ in hits if k in STRONG)
        if total:
            scores[cid] = total
            evidence[cid] = sorted({chip for _, chip in hits})
        if firm:
            strong[cid] = firm
    return scores, evidence, anchored, strong


def _context(claims: Sequence) -> dict:
    labels = frozenset(x for c in claims for x in [c.label, *c.labels] if x)
    return {
        "sig": {c.claim_id: _signals(c, labels) for c in claims},
        "figs": {c.claim_id: _figure_keys(c) for c in claims},
        "wording": _wording(claims),
        "stmts": {c.claim_id: _statement_sentences(c) for c in claims},
        "kinds": {c.claim_id: getattr(c, "kind", None) for c in claims},
    }


def _pick(text: str, cands: list[str], ctx: dict) -> list[str]:
    """Claims tied on evidence for ``text``: a weakness over the list of weaknesses that
    names it, then the closest wording."""
    kinds = ctx["kinds"]
    if any(kinds.get(k) == "weakness" for k in cands):
        cands = [k for k in cands if kinds.get(k) != "remaining_weaknesses"]
    if len(cands) > 1:
        close = {k: _closeness(text, ctx["stmts"][k]) for k in cands}
        best = max(close.values())
        cands = [k for k in cands if close[k] >= best - TIE_MARGIN]
    return cands


def locate(canon_text: str, claims: Sequence) -> list[dict]:
    """Each sentence of canonical text, with the claims it holds evidence for and its
    owners, found in this order:

    - a sentence that reads as a sentence of a claim's statement (`VERBATIM` or closer)
      goes to the claim(s) it reads closest to;
    - a sentence that opens with a pronoun and holds no anchor or figure takes the owners
      of the sentence before;
    - otherwise the claims with the most evidence (`_evidence`), a tie going as `_pick`
      sends it: to a weakness over the list that names it, then to the claims whose
      statement it reads closest to."""
    ctx = _context(claims)
    out: list[dict] = []
    prev: list[str] = []
    for a, b in G.sentences(canon_text):
        s = canon_text[a:b]
        scores, evidence, anchored, _ = _evidence(s, claims, ctx)
        close = {cid: _closeness(s, own) for cid, own in ctx["stmts"].items()}
        best = max(close.values(), default=0.0)
        if best >= VERBATIM:
            owners = [k for k, v in close.items() if v >= best - TIE_MARGIN]
            why = f"reads as the statement ({best:.0%} alike)"
        elif PRONOUN.match(s) and prev and not anchored:
            owners, why = prev, "pronoun: the sentence before's claim"
        elif scores:
            top = max(scores.values())
            owners = [k for k, v in scores.items() if v == top]
            why = "most evidence"
            if len(owners) > 1:
                owners = _pick(s, owners, ctx)
                why = "most evidence, then a weakness over the list, then closest wording"
        else:
            owners, why = [], "no claim's evidence"
        out.append({"ca": a, "cb": b, "owners": owners, "why": why, "evidence": evidence})
        prev = owners
    return out


# A clause, as the guard cuts them, cut again after a colon ("Put simply, 61.6% fall
# short: one minus the probability of success" speaks of two things).
_COLON = re.compile(r":(?=\s)")


def clause_at(canon_text: str, i: int) -> tuple[int, int] | None:
    """The clause of canonical text that holds position ``i``."""
    for a, b in G.segments(canon_text):
        if a <= i < b:
            for x, y in G._spans(canon_text[a:b], _COLON):
                if a + x <= i < a + y:
                    return a + x, a + y
            return a, b
    return None


def claim_spans(
    text: str, claims: Sequence, sep: str = " ", tail: str = ""
) -> dict[str, tuple[int, int]] | None:
    """Where each claim's statement sits in ``text``, a join of the statements with
    ``sep`` (one space in packet 1's code-written reply, a blank line in packet 2's) and
    then ``tail`` (packet 2's phase table, after a blank line); None when the text is not
    that join."""
    if tail:
        if not text.endswith(tail):
            return None
        text = text[: len(text) - len(tail)]
    pos, out = 0, {}
    for c in claims:
        k = text.find(c.statement, pos)
        if k != pos:
            return None
        out[c.claim_id] = (k, k + len(c.statement))
        pos = k + len(c.statement) + len(sep)
    return out if pos - len(sep) == len(text) or (not claims and not text) else None


def _token_key(token: str) -> str:
    return G.canon(token).lower().strip(".,;:!?\"'()")


def word_diff(said: str, statement: str) -> list[list[str]]:
    """The words of ``said`` against the claim's ``statement``: ``=`` kept, ``+`` the
    model's own, ``-`` the statement's words the model left out."""
    a, b = said.split(), statement.split()
    matcher = difflib.SequenceMatcher(
        None, [_token_key(x) for x in b], [_token_key(x) for x in a], autojunk=False
    )
    out: list[list[str]] = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            out.append(["=", " ".join(a[j1:j2])])
            continue
        if i2 > i1:
            out.append(["-", " ".join(b[i1:i2])])
        if j2 > j1:
            out.append(["+", " ".join(a[j1:j2])])
    return out


# guard items: where each one goes --------------------------------------------------------


def _severity(item: dict) -> str:
    return "amber" if item.get("strict_only") else "red"


def check_state(check: dict) -> str:
    """green: passed; amber: failed on items the lenient decision lets pass (strict
    only); red: blocks both decisions."""
    if check.get("passed"):
        return "green"
    items = check.get("items") or []
    if items and all(item.get("strict_only") for item in items):
        return "amber"
    return "red"


def describe(name: str, item: dict, label: str | None = None) -> str:
    """One line for a guard item, in words (``label``: the label of the item's claim)."""
    if name == "number_provenance":
        return f"{item.get('number')} is not in the packet"
    if name == "must_say_present":
        parts = []
        if item.get("anchors"):
            parts.append("missing " + ", ".join(item["anchors"]))
        if item.get("requires"):
            parts.append("no phrase for " + ", ".join(item["requires"]))
        return "; ".join(parts) or "missing"
    if name == "forbidden_phrases":
        return f"says a forbidden phrase ({item.get('forbidden')})"
    if name == "never_say_absent":
        return f"protected term '{item.get('term')}' is in the text"
    if name == "threshold_language":
        return f"threshold language: '{item.get('text')}'"
    if name == "status_words":
        label, expected, found = item.get("label"), item.get("expected"), item.get("found") or []
        if item.get("reason") == "missing":
            return f"{label}: its status word ({expected}) is missing"
        if item.get("reason") == "absent":
            return f"{label} is absent on both plans but is called {', '.join(found)}"
        return f"{label}: should be {expected}, the text says {', '.join(found)}"
    if name == "direction_words":
        if item.get("expected") == "same" and not item.get("figure") and not item.get("label"):
            return f"{label or 'this weakness'} is the same on both plans but is said to move"
        what = item.get("figure") or item.get("label") or "it"
        return f"'{item.get('word')}' about {what}, which moved {item.get('expected')}"
    if name == "plan_attribution":
        bound = item.get("bound_to")
        belongs = item.get("belongs_to")
        bound = ", ".join(bound) if isinstance(bound, list) else bound
        belongs = ", ".join(belongs) if isinstance(belongs, list) else belongs
        return f"{item.get('figure')} is tied to {bound}; it belongs to {belongs}"
    if name == "options":
        word = f" ('{item['word']}')" if item.get("word") else ""
        option = item.get("option")
        return f"option {option}: {item.get('reason')}{word}" if option else str(item.get("reason"))
    if name == "vocabulary":
        return f"banned word '{item.get('word')}'"
    if name == "not_empty":
        return "the text is empty"
    if name == "result_first":
        return "the headline result does not come first"
    if name == "no_caller_relay":
        return "the text repeats the caller's text"
    # Placeholder-3's checks on a packet with phases.
    if name == "phase_scope":
        held = ", ".join(item.get("belongs_to") or [])
        if not item.get("section"):
            return f"{item.get('figure')} is said under other years; it belongs to {held}"
        where = item.get("section")
        return f"{item.get('figure')} is in the section of {where}; it belongs to {held}"
    if name == "cause_words":
        return f"cause word '{item.get('word')}': {item.get('reason')}"
    if name == "valence_words":
        return f"'{item.get('word')}' gives {item.get('line')} a value the claims do not"
    if name == "tag_scope":
        where = f" in the section of {item['section']}" if item.get("section") else ""
        return f"weakness {item.get('weakness')}{where}: {item.get('reason') or 'not tagged there'}"
    if name == "measure_binding":
        noun = f" (said of {item['noun']})" if item.get("noun") else ""
        held = ", ".join(item.get("belongs_to") or [])
        why = item.get("reason") or f"it belongs to {held}"
        return f"{item.get('figure') or 'a figure'}{noun}: {why}"
    if name == "label_words":
        return f"'{item.get('word')}': {item.get('reason')}"
    return json.dumps(item, sort_keys=True)


def culprits(t: str, candidates, fails) -> list[tuple[int, int]]:
    """The candidate spans of canonical text ``t`` that the guard objects to, found by
    running the guard's own code again (``fails``) on the text with spans blanked: a span
    that makes it object on its own (the other candidates blanked), else a span without
    which it no longer objects. None when the guard does not object to ``t`` itself."""
    cands = sorted(set(candidates))
    if not cands or not fails(t) or fails(G._blank(t, cands)):
        return []  # nothing to blame, or the failure is not in the candidates
    alone = [c for c in cands if fails(G._blank(t, [d for d in cands if d != c]))]
    if alone:
        return alone
    return [c for c in cands if not fails(G._blank(t, [c]))]


def _same(a: dict, b: dict) -> bool:
    return json.dumps(a, sort_keys=True, default=list) == json.dumps(
        b, sort_keys=True, default=list
    )


def _status_context(packet) -> tuple[list[str], dict[str, str]]:
    """The labels and aliases the guard's status check reads (`guard._status_words`)."""
    reported = [c for c in packet.claims if c.kind == "weakness" and c.status and c.label]
    aliases: dict[str, str] = {}
    for c in reported:
        aliases.update(G._aliases(c, packet))
    return [c.label for c in reported] + list(packet.absent_labels), aliases


def status_spans(canon_text: str, item: dict, packet) -> list[tuple[int, int]]:
    """The words a status_words item objects to. For a status of the wrong family: the
    status phrases the guard gives the label (`guard._status_assignments`, run again with
    each phrase blanked). For a weakness new under the optimized plan said to be still
    present: the words `guard._said_to_remain` finds. None for a missing status word."""
    label, expected = item.get("label"), item.get("expected")
    if item.get("reason") == "missing" or not label:
        return []
    labels, aliases = _status_context(packet)
    found = set(item.get("found") or [])
    wrong = found if expected == "absent" else found - G._ALLOWED.get(expected, {expected})
    out = []
    if expected == "new":
        out += G._said_to_remain(canon_text, label, labels, aliases)
    if wrong:
        hits = G._label_hits(canon_text, labels, aliases)
        masked = G._blank(G._mask(canon_text, G._NEUTRAL), [(a, b) for a, b, _ in hits])
        cands = [(a, b) for a, b, family in G._phrases(masked, G.STATUS) if family in wrong]
        if "resolved" in wrong:  # "has no X", "without X": the words and the label
            for sa, sb in G.sentences(canon_text):
                for a, b in G._clauses(canon_text, sa, sb):
                    for x, y, lab in hits:
                        if lab != label or not a <= x < b:
                            continue
                        if G._label_role(canon_text, masked, x, y, a) == ("absent",):
                            before = G._ABSENT_OBJECT.search(canon_text[a:x])
                            cands.append((a + before.start(), y))

        def fails(u: str) -> bool:
            return bool(G._status_assignments(u, labels, aliases).get(label, set()) & wrong)

        out += culprits(canon_text, cands, fails)
    return sorted(set(out))


def _occurrences(canon_text: str, needle: str, lower: bool = True) -> list[tuple[int, int]]:
    hay = canon_text.lower() if lower else canon_text
    needle = needle.lower() if lower else needle
    out, start = [], 0
    while needle:
        k = hay.find(needle, start)
        if k < 0:
            break
        out.append((k, k + len(needle)))
        start = k + 1
    return out


def _chip_key(chip: str):
    """What an anchor or figure chip shows, as a figure key when it is a number."""
    shown = chip.split(": ", 1)[-1]
    return G._figure_key(shown) or shown.casefold()


def _owner_keys(sentence: dict) -> set:
    """The anchors, figures and change figures a sentence holds for its own claims."""
    return {
        _chip_key(chip)
        for o in sentence["owners"]
        for chip in sentence["evidence"].get(o, [])
        if chip.startswith(("anchor:", "figure:", "change:"))
    }


def _figure_owners(figure: str, claims: Sequence) -> list[str]:
    key = G._figure_key(figure)
    if key is None:
        return []
    owners = []
    for c in claims:
        keys = {G._figure_key(f.display) for f in c.figures} | {G._figure_key(x) for x in c.anchors}
        if key in keys:
            owners.append(c.claim_id)
    return owners


def pin_items(guard: dict, packet: ExplanationPacket, om: OffsetMap, sents: list[dict]) -> dict:
    """Each failed item of the model guard: on which claim card (or card), where in the
    raw text, or in the page banner when it has neither.

    An item with a position (``at``) goes to its sentence's owners, unless its clause
    holds strong evidence (an anchor, figure, label or the claim's own statement words)
    for other claims only. Where an item has no position, the words it objects to are
    found by running the guard's own check again with candidate words blanked
    (`culprits`)."""
    claims = list(packet.claims)
    sayable = [c for c in claims if c.tag != "never_say"]
    ids = {c.claim_id for c in claims}
    by_id = {c.claim_id: c for c in claims}
    by_kind = defaultdict(list)
    for c in claims:
        by_kind[c.kind].append(c.claim_id)
    ctx = _context(sayable)
    t = om.canon
    by_claim: dict[str, list[dict]] = defaultdict(list)
    by_card: dict[str, list[dict]] = defaultdict(list)
    marks: list[dict] = []
    banner: list[dict] = []

    def sentence_at(i: int) -> dict | None:
        return next((s for s in sents if s["ca"] <= i < s["cb"]), None)

    def owners_at(i: int) -> tuple[list[str], bool]:
        """The claims position ``i`` speaks of, and whether no other claim has strong
        evidence where they were found.

        Its sentence's owners, unless its clause (as the guard cuts them, and after a
        colon) holds strong evidence (`STRONG`): then the claims with the most of it there,
        the sentence's owners first where they are among them. A required phrase or a
        change figure never takes a number from its sentence's claim."""
        s = sentence_at(i)
        if not s:
            return [], False
        owners = list(s["owners"])
        whole = t[s["ca"] : s["cb"]]
        span = clause_at(t, i)
        if span and t[span[0] : span[1]].strip() != whole.strip():
            clause = t[span[0] : span[1]]
            strong = _evidence(clause, sayable, ctx)[3]
            if strong:
                top = max(strong.values())
                tied = [k for k, v in strong.items() if v == top]
                owners = [o for o in owners if o in tied] or _pick(clause, tied, ctx)
                return owners, set(strong) <= set(owners)
        strong = _evidence(whole, sayable, ctx)[3]
        return owners, bool(owners) and set(strong) <= set(owners)

    def mark(a: int, b: int, entry: dict, on=(), alone: bool = False) -> bool:
        if b <= a or not om.faithful(a, b):
            return False
        ra, rb = om.span(a, b)
        marks.append(
            {
                "a": ra,
                "b": rb,
                "sev": entry["sev"],
                "check": entry["check"],
                "tip": entry["text"],
                "on": list(on),
                "alone": alone,
            }
        )
        return True

    def own_sentences(cid: str) -> list[dict]:
        return [s for s in sents if cid in s["owners"]]

    def rerun(check, item: dict):
        """Whether the guard's ``check`` (on a text) still finds ``item``."""
        return lambda u: any(_same(dict(x), item) for x in check(u).items)

    for check in guard.get("checks", []):
        if check.get("passed"):
            continue
        name = check["name"]
        items = check.get("items") or [{}]
        for item in items:
            cid = item.get("claim")
            label = by_id[cid].label if cid in ids else None
            entry = {
                "check": name,
                "sev": _severity(item)
                if item
                else ("red" if check_state(check) == "red" else "amber"),
                "text": describe(name, item, label),
            }
            placed = False
            if cid in ids:
                by_claim[cid].append(entry)
                placed = True
            if name in ("number_provenance", "threshold_language") and "at" in item:
                token = item.get("number") or item.get("text") or ""
                a = int(item["at"])
                owners, alone = owners_at(a)
                for owner in owners:
                    by_claim[owner].append(entry)
                    placed = True
                if not mark(a, a + len(token), entry, owners, alone):
                    # a token cut inside rewritten words ("ten percentage" read as "10"):
                    # mark its clause, or say where it is
                    span = clause_at(t, a)
                    if not (span and mark(span[0], span[1], entry, owners, alone)):
                        entry = entry | {"text": entry["text"] + " (its position did not map)"}
            elif name == "status_words":
                spans = status_spans(t, item, packet)
                for a, b in spans:
                    mark(a, b, entry, [cid] if cid in ids else [])
                if cid not in ids:
                    by_card["board"].append(entry)
                    placed = True
                elif not spans:
                    for s in own_sentences(cid):
                        mark(s["ca"], s["cb"], entry, [cid])
            elif name == "options":
                targets = by_kind.get("options", [])
                for target in targets:
                    by_claim[target].append(entry)
                if not targets:
                    by_card["bridge"].append(entry)
                placed = True
                if "at" in item:
                    s = sentence_at(int(item["at"]))
                    if s:
                        mark(s["ca"], s["cb"], entry, targets)
            elif name == "never_say_absent":
                for target in by_kind.get("protected", []):
                    by_claim[target].append(entry)
                    placed = True
                for a, b in _occurrences(t, item.get("term", "")):
                    mark(a, b, entry)
            elif name == "vocabulary":
                for a, b in _occurrences(t, item.get("word", "")):
                    mark(a, b, entry)
            elif name == "plan_attribution":
                figure = str(item.get("figure", ""))
                cands = [m.span() for m in G._anchor_pattern(figure).finditer(t)] if figure else []
                spans = culprits(
                    t, cands, rerun(lambda u: G._plan_attribution(u, sayable, packet), item)
                )
                # the claims at fault: those whose label the wording tied the figure to,
                # else the claims that hold the figure, else whatever the marks are on
                owners: list[str] = []
                if "label" in (item.get("by") or []):
                    bound = {str(x).casefold() for x in item.get("bound_to") or []}
                    owners = [
                        c.claim_id
                        for c in sayable
                        if {x.casefold() for x in [c.label, *c.labels] if x} & bound
                    ]
                    # a label two claims carry (the bridge and its options): the one
                    # that holds figures
                    owners = [o for o in owners if ctx["figs"][o]] or owners
                owners = owners or _figure_owners(figure, sayable)
                found: list[str] = []
                for a, b in spans:
                    on, alone = owners_at(a)
                    mark(a, b, entry, owners or on, alone)
                    found += [o for o in on if o in ids and o not in found]
                owners = owners or found
                for owner in owners:
                    by_claim[owner].append(entry)
                placed = bool(owners)
            elif name == "direction_words" and cid in ids:
                claim = by_id[cid]
                if item.get("figure") or item.get("label"):
                    word = str(item.get("word", ""))
                    cands = _occurrences(t, word, lower=False)
                    fails = rerun(lambda u: G._direction_words(u, sayable, packet), item)
                else:  # a weakness the same on both plans said to move
                    movers = [
                        c
                        for c in sayable
                        if c.direction == "same" and c.label and c.kind == "weakness"
                    ]
                    aliases: dict[str, str] = {}
                    for c in movers:
                        aliases.update(G._aliases(c, packet))
                    labels = G._claim_labels(sayable, packet)
                    hits = G._label_hits(t, labels, aliases)
                    masked = G._blank(G._mask(t, G._MOVE_NEUTRAL), [(a, b) for a, b, _ in hits])
                    cands = [(a, b) for a, b, _ in G._phrases(masked, G.MOVE)]

                    def fails(u: str, label=claim.label, labels=labels, aliases=aliases) -> bool:
                        return bool(G._move_assignments(u, labels, aliases).get(label))

                for a, b in culprits(t, cands, fails):
                    mark(a, b, entry, [cid])
            elif name == "forbidden_phrases" and cid in ids:
                for req in by_id[cid].forbids:
                    if req.name != item.get("forbidden"):
                        continue
                    cands = [m.span() for x in req.any_of for m in re.finditer(x, t, re.I)]
                    for a, b in culprits(t, cands, lambda u, r=req: G.requirement_met(u, r)):
                        mark(a, b, entry, [cid])
            elif name == "result_first":
                for target in by_kind.get("headline", []):
                    by_claim[target].append(entry)
                    placed = True
            if not placed:
                banner.append(entry)
    return {"by_claim": dict(by_claim), "by_card": dict(by_card), "marks": marks, "banner": banner}


def segments(text: str, cuts: list[tuple[int, int, Any]]) -> list[list]:
    """The text cut at every span edge: ``[piece, [tags of the spans that cover it]]``."""
    edges = sorted({0, len(text), *[x for a, b, _ in cuts for x in (a, b)]})
    out = []
    for a, b in zip(edges, edges[1:], strict=False):
        if b <= a:
            continue
        tags = [tag for x, y, tag in cuts if x <= a and b <= y]
        out.append([text[a:b], tags])
    return out


# the visuals ----------------------------------------------------------------------------


def _f(row: dict, name: str) -> float:
    value = row.get(name)
    return 0.0 if value is None else float(value)


def _r(x: float | None, digits: int = 0) -> float | None:
    if x is None:
        return None
    y = round(float(x), digits)
    return int(y) if digits == 0 else y


def rows_view(rows: list[dict]) -> dict:
    """The fields of each year the charts read, as columns."""
    tops = [I.step_tops(r) for r in rows]
    return {
        "year": [r["year"] for r in rows],
        "ages": [list(r.get("ages") or []) for r in rows],
        "ti": [_r(_f(r, "taxable_income")) for r in rows],
        "conv": [_r(_f(r, "roth_conversion")) for r in rows],
        "ss": [_r(_f(r, "social_security")) for r in rows],
        "other": [_r(_f(r, "other_income")) for r in rows],
        "rmd": [_r(_f(r, "rmd")) for r in rows],
        "beyond": [_r(max(0.0, _f(r, "pretax_withdrawal") - _f(r, "rmd"))) for r in rows],
        "txw": [_r(_f(r, "taxable_withdrawal")) for r in rows],
        "rw": [_r(_f(r, "roth_withdrawal")) for r in rows],
        "hw": [_r(_f(r, "hsa_withdrawal")) for r in rows],
        "spend": [_r(_f(r, "spending")) for r in rows],
        "need": [_r(_f(r, "need")) for r in rows],
        "funded": [bool(r.get("funded")) for r in rows],
        "tax": [_r(_f(r, "total_tax")) for r in rows],
        "med": [_r(_f(r, "medicare_premiums")) for r in rows],
        "dep": [_r(_f(r, "taxable_deposit")) for r in rows],
        "nr": [_r(I.next_rate(r), 4) for r in rows],
        "lr": [_r(I.last_rate(r), 4) for r in rows],
        "top1": [_r(t[0][0]) if t else None for t in tops],
        "top2": [_r(t[1][0]) if len(t) > 1 else None for t in tops],
        "rate1": [
            _r(float(r["bracket_rates"][t[0][1]]), 2) if t else None
            for r, t in zip(rows, tops, strict=True)
        ],
    }


def income_valley_marks(rows: list[dict]) -> dict | None:
    """The rule's test for each year, in its order; the first that fails is the year's
    reason. None when the rule returns None."""
    if not rows:
        return None
    rows = I.check_rows(rows)
    if not I.pretax_at_start(rows):
        return None
    end = next((i for i, r in enumerate(rows) if I._has_benefit(r) or I._has_rmd(r)), len(rows))
    if end == 0:
        return None
    later = I.rmd_rows(rows)
    rmd_rate = I._mean(map(I.last_rate, later)) if later else None
    years = []
    for i, r in enumerate(rows):
        tops = I.step_tops(r)
        low = tops[0][0] if tops else None
        gap = None
        if i >= end:
            reason = "after"
        elif low is None:
            reason = "no_step_top"
        elif _f(r, "taxable_income") > low - I.T.iv_room + I.EPS:
            reason = "near_top"
        elif _f(r, "taxable_withdrawal") + _f(r, "roth_withdrawal") <= I.CENT:
            reason = "not_on_savings"
        elif rmd_rate is None:
            reason = "no_rmd_year"
        else:
            gap = round(rmd_rate - I.next_rate(r), 6)
            reason = "counted" if I.reaches_points(gap, I.T.iv_points) else "small_gap"
        years.append((reason, _r(gap, 4)))
    value = sum(r == "counted" for r, _ in years)
    return {
        "end": end,
        "rmd_rate": _r(rmd_rate, 4),
        "r": [r for r, _ in years],
        "g": [g for _, g in years],
        "value": float(value),
        "present": value >= I.T.iv_years - I.EPS,
    }


def bracket_usage_marks(rows: list[dict]) -> dict | None:
    """Each year's crossing test, top by top, as the rule runs it."""
    if not rows:
        return None
    rows = I.check_rows(rows)
    if not I.pretax_at_start(rows):
        return None
    years = []
    for i, r in enumerate(rows):
        beyond = _f(r, "pretax_withdrawal") - _f(r, "rmd")
        ti = _f(r, "taxable_income")
        mark = {"r": "no_draw", "top": None, "ex": None}
        if beyond > I.CENT:
            other = I._opening_other(rows, i)
            mark["r"] = "no_step_top"
            for top, k in I.step_tops(r):
                excess = ti - top
                if excess < I.T.bu_excess - I.EPS:
                    reason = "small_excess"
                elif ti - beyond >= top:
                    reason = "over_without_draw"
                elif other < excess:
                    reason = "no_other_money"
                else:
                    rate = float(r["bracket_rates"][k])
                    room = 0.0
                    for q in rows[i + 1 :]:
                        q_top = I._top_for_rate(q, rate)
                        if q_top is not None:
                            room += max(0.0, q_top - _f(q, "taxable_income"))
                    reason = "counted" if room + I.EPS >= min(excess, beyond) else "no_room_later"
                if (
                    mark["r"] == "no_step_top"
                    or reason == "counted"
                    or (mark["r"] == "small_excess" and reason != "small_excess")
                ):
                    mark = {"r": reason, "top": _r(top), "ex": _r(excess)}
                if reason == "counted":
                    break
        years.append(mark)
    value = sum(y["r"] == "counted" for y in years)
    return {
        "r": [y["r"] for y in years],
        "top": [y["top"] for y in years],
        "ex": [y["ex"] for y in years],
        "value": float(value),
        "present": value >= I.T.bu_years - I.EPS,
    }


def rmd_pressure_marks(rows: list[dict]) -> dict | None:
    """The plan's first years against its first RMD years; the rise is clamped at 0."""
    if not rows:
        return None
    rows = I.check_rows(rows)
    if not I.pretax_at_start(rows):
        return None
    later = I.rmd_rows(rows)
    today_idx = list(range(min(I.T.today_rows, len(rows))))
    if not later:
        return {
            "today": today_idx,
            "rmd": [],
            "today_rate": None,
            "rmd_rate": None,
            "jump": None,
            "value": 0.0,
            "present": False,
        }
    today = I._mean(I.next_rate(r) for r in rows[: I.T.today_rows])
    rmd_rate = I._mean(map(I.last_rate, later))
    jump = round(rmd_rate - today, 6)
    return {
        "today": today_idx,
        "rmd": [int(r["plan_year"]) for r in later],
        "today_rate": _r(today, 4),
        "rmd_rate": _r(rmd_rate, 4),
        "jump": _r(jump, 4),
        "value": max(0.0, jump),
        "present": I.reaches_points(jump, I.T.rm_points),
    }


def bridge_marks(rows: list[dict], metrics: dict, facts) -> dict | None:
    """The years before Social Security is paid in full: each one's weight, the spending
    savings carry, the part counted, and the running share of the savings at the start."""
    savings = None if facts is None else facts.start_savings
    if not rows or savings is None or savings <= I.CENT:
        return None
    if (metrics or {}).get("probability_of_success") is None:
        return None
    found = I.bridge_window(rows)
    if found is None:
        return None
    full, first, end, weights = found
    years, running = [], 0.0
    for r, w in zip(rows[:end], weights, strict=True):
        gap = I.spending_gap(r)
        running += gap * w
        years.append(
            {
                "w": _r(w, 4),
                "gap": _r(gap),
                "counted": _r(gap * w),
                "share": _r(running / savings, 5),
            }
        )
    share = running / savings
    success = float(metrics["probability_of_success"])
    over = share >= I.T.br_share - I.EPS
    shortfall = I.below_success_line(success)
    return {
        "full": _r(full),
        "first": first,
        "end": end,
        "savings": _r(savings),
        "years": years,
        "share": share,
        "over": over,
        "shortfall": shortfall,
        "value": round(share, I.DIGITS["ss_bridge"]) + 0.0,
        "present": over and shortfall,
    }


def early_marks(rows: list[dict]) -> dict | None:
    if not rows or not any(a <= I.T.ea_last_age for a in I._living(rows[0])):
        return None
    years = []
    for r in rows:
        ages = I._living(r)
        penalty = _f(r, "penalty") > I.CENT
        unfunded = not r.get("funded") and bool(ages) and max(ages) <= I.T.ea_last_age
        years.append(
            (
                int(bool(ages) and max(ages) <= I.T.ea_last_age),
                int(penalty),
                int(penalty or unfunded),
            )
        )
    value = sum(y[2] for y in years)
    return {
        "young": [y[0] for y in years],
        "penalty": [y[1] for y in years],
        "counted": [y[2] for y in years],
        "value": float(value),
        "present": value >= I.T.ea_years - I.EPS,
    }


def none_reason(wid: str, rows: list[dict], metrics: dict, facts) -> str:
    """Why a rule returned None for the plan (both plans: no strategy changes it)."""
    if wid == "shortfall_risk":
        return "no probability of success logged"
    if not rows:
        return "no yearly rows"
    if wid == "early_access":
        return f"nobody {I.T.ea_last_age} or younger in the first year"
    if wid == "ss_bridge":
        if facts is None or facts.start_savings is None or facts.start_savings <= I.CENT:
            return "no savings at the start"
        if (metrics or {}).get("probability_of_success") is None:
            return "no probability of success logged"
        if max(_f(r, "social_security") for r in rows) <= I.CENT:
            return "no Social Security in any year"
        return "Social Security paid in full from the first year"
    if not I.pretax_at_start(rows):
        return "no pre-tax money at the start"
    if wid == "income_valley":
        return "a Social Security benefit or an RMD in the first year"
    return "the rule does not apply"


def _measure(ev: dict | None, wid: str) -> dict | None:
    return next((m for m in (ev or {}).get("measures", []) if m["weakness_id"] == wid), None)


def _reproduces(marks: dict | None, logged: dict | None) -> bool:
    if marks is None or logged is None:
        return marks is None and logged is None
    digits = I.DIGITS.get(logged["weakness_id"], 3)
    return (
        round(float(marks["value"]), digits) + 0.0 == logged["value"]
        and bool(marks["present"]) == logged["present"]
    )


def _display(unit: str, value: float | None) -> str | None:
    return None if value is None else show(unit, value)


def never_say_found(packet: ExplanationPacket, model: str, code: str) -> dict:
    """The protected terms each text holds, by the guard's own test (a term anywhere in
    the lowercased canonical text, inside a word too), each with the word it is in."""
    out: dict[str, list[dict]] = {"model": [], "code": []}
    for name, text in (("model", model), ("code", code)):
        lower = G.canon(text or "").lower()
        for claim in packet.tagged("never_say"):
            for term in claim.anchors:
                if term.lower() in lower:
                    words = re.findall(r"\w*" + re.escape(term.lower()) + r"\w*", lower)
                    out[name].append({"term": term, "words": sorted(set(words))})
    return out


def protected_lines() -> dict:
    """The rule lines the page draws: protected, internal only (see the module doc)."""
    lines = dataclasses.asdict(I.T)
    lines["point_tol"] = I.POINT_TOL
    lines["version"] = I.INTERIM_LIBRARY_VERSION
    return lines


# Why a year is or is not counted, in words, by the code the marks give it.
REASONS = {
    "income_valley": {
        "after": "after Social Security or an RMD begins",
        "no_step_top": "no bracket where the rate steps up",
        "near_top": "taxable income too close to the low step top",
        "not_on_savings": "not lived on taxable or Roth savings",
        "no_rmd_year": "the plan has no RMD year",
        "small_gap": "rate gap to the RMD years under the line",
        "counted": "counted: a valley year",
    },
    "bracket_usage": {
        "no_draw": "no pre-tax draw beyond the RMD",
        "no_step_top": "no bracket where the rate steps up",
        "small_excess": "income not far enough over a step top",
        "over_without_draw": "over the top even without the draw",
        "no_other_money": "taxable and Roth money could not cover the excess",
        "no_room_later": "no room under the top in later years",
        "counted": "counted: a crossing year",
    },
}


# a plan ---------------------------------------------------------------------------------

CARDS = (
    ("headline", "Headline: probability of success"),
    ("need", "Need: stated and judged-at level, spending each year"),
    ("recommendation", "Recommendation: where the money came from"),
    ("tax", "Tax timeline: income valley, bracket usage, RMD tax pressure"),
    ("shortfall", "Shortfall risk against its line"),
    ("bridge", "Bridge to Social Security, and the options"),
    ("board", "Status board: every weakness on both plans"),
    ("metrics", "The other metrics, base to optimized"),
    ("disclosure", "Paths disclosure"),
    ("protected", "Protected terms"),
)


def card_of(claim) -> str:
    if claim.kind in ("headline", "need", "recommendation", "disclosure", "protected"):
        return claim.kind
    if claim.kind in ("metric_worse", "metric_better"):
        return "metrics"
    if claim.kind == "options":
        return "bridge"
    if claim.kind == "remaining_weaknesses":
        return "board"
    if claim.kind == "weakness":
        wid = WEAKNESS_OF_LABEL.get(claim.label or "")
        if wid in TAX:
            return "tax"
        if wid == "shortfall_risk":
            return "shortfall"
        if wid == "ss_bridge":
            return "bridge"
        return "board"
    return "other"


def _outcome(attempt: dict) -> str:
    if attempt.get("sent") != "code_written":
        return "model sent"
    because = attempt.get("code_written_because")
    return {"blocked": "blocked", "declined": "declined", "call_failed": "call failed"}.get(
        because, "code-written"
    )


def _figures(claim) -> list[dict]:
    roles = list(claim.roles) + [None] * len(claim.figures)
    return [
        {
            "name": f.name,
            "display": f.display,
            "value": f.value,
            "unit": f.unit,
            "run_id": f.run_id,
            "role": role,
        }
        for f, role in zip(claim.figures, roles, strict=False)
    ]


def view_plan(group: dict) -> dict:
    """The page of one request: everything the page draws, worked out here."""
    by = group["by"]
    attempt = by.get(("reply_attempt", None, None))
    final = by.get(("final_output", None, None))
    missing = [
        f"{k}{'/' + r if r else ''}{'/' + s if s else ''}"
        for k, r, s in ORDER
        if (k, r, s) not in by
    ]
    head = {
        "request_id": group["request_id"],
        "plan_id": group["plan_id"],
        "spec": _spec(group["plan_id"]),
        "superseded": group["superseded"],
        "refused": group["refused"],
        "manifest": group["manifest"],
        "missing": missing,
        "status": (final or {}).get("status"),
    }
    if group["refused"] or missing:
        head["outcome"] = "refused" if group["refused"] else "incomplete"
        return head

    packet = ExplanationPacket.model_validate(attempt["packet"])
    claims = list(packet.claims)
    model = attempt.get("text") or ""
    sent_code = attempt.get("sent") == "code_written"
    # Packet 2 (phase claims): the code-written prose, then the table the attempt logged.
    phased = any(c.kind == "phase" for c in claims)
    rebuilt = (
        code_written_reply(packet, attempt.get("table"))
        if phased
        else standard_honest_reply(packet)
    )
    code = final.get("text") if sent_code else rebuilt
    code = code or ""
    guard = attempt.get("guard") or {}
    empty = not model.strip()
    outcome = _outcome(attempt)

    # the model's text: sentences, owners, guard marks
    om = OffsetMap(model)
    sents = locate(om.canon, [c for c in claims if c.tag != "never_say"]) if not empty else []
    for s in sents:
        s["a"], s["b"] = om.span(s["ca"], s["cb"])
        while s["b"] < len(model) and model[s["b"]] in END_MARKS:
            s["b"] += 1  # the sentence's own full stop, which the guard's split leaves out
    pins = (
        pin_items(guard, packet, om, sents)
        if not empty
        else {"by_claim": {}, "by_card": {}, "marks": [], "banner": []}
    )
    cuts = [(s["a"], s["b"], f"s{i}") for i, s in enumerate(sents)]
    cuts += [(m["a"], m["b"], f"m{i}") for i, m in enumerate(pins["marks"])]
    model_segments = segments(model, cuts) if model else []

    # the code-written reply: exact spans
    must = [c for c in claims if c.tag == "must_say"]
    table = attempt.get("table")
    spans = (
        claim_spans(code, must, "\n\n", "\n\n" + table if table else "")
        if phased
        else claim_spans(code, must)
    )
    code_segments = (
        segments(code, [(a, b, f"c:{cid}") for cid, (a, b) in (spans or {}).items()])
        if code
        else []
    )

    # claims
    entries = []
    for c in claims:
        own = [i for i, s in enumerate(sents) if c.claim_id in s["owners"]]
        other = [i for i, s in enumerate(sents) if c.claim_id in s["evidence"] and i not in own]
        # said in passing: a sentence holds the claim's own statement words, or an anchor
        # or figure of it that is not also the sentence owner's (a label may be shared:
        # the options carry the bridge's; "22 points" may be two claims' figure)
        passing = any(
            chip.startswith("wording:")
            or (
                chip.startswith(("anchor:", "figure:"))
                and _chip_key(chip) not in _owner_keys(sents[i])
            )
            for i in other
            for chip in sents[i]["evidence"][c.claim_id]
        )
        said = " ".join(model[sents[i]["a"] : sents[i]["b"]].strip() for i in own)
        items = pins["by_claim"].get(c.claim_id, [])
        if c.tag == "never_say":
            fate = "protected"
        elif not sent_code:
            fate = "sent" if own or c.tag == "must_say" else "in passing" if passing else "not said"
        elif empty:
            fate = "no wording"
        elif items:
            fate = "blocked here"
        elif c.tag == "may_say":
            fate = "lost"
        else:
            fate = "replaced"
        entries.append(
            {
                "id": c.claim_id,
                "kind": c.kind,
                "tag": c.tag,
                "label": c.label,
                "labels": list(c.labels),
                "status": c.status,
                "direction": c.direction,
                "headline": c.headline,
                "statement": c.statement,
                "figures": _figures(c),
                "anchors": list(c.anchors),
                "options": list(c.options),
                "requires": [r.name for r in c.requires],
                "card": card_of(c),
                "in_code": bool(spans and c.claim_id in spans),
                "own": own,
                "other": other,
                "diff": word_diff(said, c.statement) if said else [],
                "items": items,
                "fate": fate,
            }
        )

    view = head | {
        "outcome": outcome,
        "sent": attempt.get("sent"),
        "because": attempt.get("code_written_because"),
        "strict": guard.get("strict"),
        "lenient": guard.get("lenient"),
        "failed": list(guard.get("failed") or []),
        "lenient_failed": list(guard.get("lenient_failed") or []),
        "empty": empty,
        "attempt": {
            k: attempt.get(k)
            for k in (
                "attempt",
                "calls",
                "stop_reason",
                "stop_details",
                "message_id",
                "error",
                "declined_text",
                "input_tokens",
                "output_tokens",
                "cost_usd",
                "model_seconds",
                "model",
            )
        },
        "model_text": model,
        "code_text": code,
        "code_from": "final_output.text"
        if sent_code
        else "rebuilt from the packet ("
        + ("code_written_reply" if phased else "standard_honest_reply")
        + ")",
        "code_rebuild_matches": (code == rebuilt),
        "code_exact": spans is not None,
        "sentences": [{k: s[k] for k in ("a", "b", "owners", "why", "evidence")} for s in sents],
        "marks": pins["marks"],
        "banner": pins["banner"],
        "card_items": pins["by_card"],
        "model_segments": model_segments,
        "code_segments": code_segments,
        "checks": [
            {"name": ch["name"], "state": check_state(ch), "n": len(ch.get("items") or [])}
            for ch in guard.get("checks", [])
        ],
        "code_checks": [
            {"name": ch["name"], "state": check_state(ch), "n": len(ch.get("items") or [])}
            for ch in (attempt.get("code_written_guard") or {}).get("checks", [])
        ],
        "code_guard": {
            k: (attempt.get("code_written_guard") or {}).get(k) for k in ("strict", "lenient")
        }
        if attempt.get("code_written_guard")
        else None,
        "absent_labels": list(packet.absent_labels),
        "claims": entries,
    }
    view["visuals"] = visuals(group, packet, view)
    return view


def visuals(group: dict, packet: ExplanationPacket, view: dict) -> dict:
    by = group["by"]
    sims = {s: by[("engine_run", "simulate", s)] for s in SUBJECTS}
    evs = {s: by[("weakness_evaluation", None, s)] for s in SUBJECTS}
    opt = by[("engine_run", "optimize", "optimized")]
    comparison = by[("comparison", None, None)]
    snap = (by[("input_snapshot", None, None)] or {}).get("plan") or {}
    facts = I.plan_facts(snap.get("schema_version", ""), snap.get("body"))
    rows = {s: list(sims[s].get("yearly") or []) for s in SUBJECTS}
    metrics = {s: sims[s].get("metrics") or {} for s in SUBJECTS}

    # each weakness's per-year marks, checked against the logged measure
    rule_marks = {
        "income_valley": income_valley_marks,
        "bracket_usage": bracket_usage_marks,
        "rmd_pressure": rmd_pressure_marks,
        "early_access": early_marks,
    }
    marks: dict[str, dict] = {}
    reproduced: dict[str, dict] = {}
    for s in SUBJECTS:
        marks[s] = {wid: fn(rows[s]) for wid, fn in rule_marks.items()}
        marks[s]["ss_bridge"] = bridge_marks(rows[s], metrics[s], facts)
        success = metrics[s].get("probability_of_success")
        marks[s]["shortfall_risk"] = (
            None
            if success is None
            else {
                "success": float(success),
                "value": round(1.0 - float(success), I.DIGITS["shortfall_risk"]) + 0.0,
                "present": I.below_success_line(float(success)),
            }
        )
        reproduced[s] = {wid: _reproduces(marks[s][wid], _measure(evs[s], wid)) for wid in I.RULES}

    # the status board: all six weaknesses
    listed: dict[str, str] = {}
    for c in packet.claims:
        if c.kind != "remaining_weaknesses":
            continue
        text = G.canon(c.statement)
        for a, b in G.sentences(text):
            sentence = text[a:b]
            head = sentence.split(":", 1)[0].strip().lower() if ":" in sentence else ""
            said = (
                "new"
                if head.startswith("new")
                else "still present"
                if head.startswith("still")
                else "listed"
            )
            for label in c.anchors:
                if label in WEAKNESS_OF_LABEL and G._find_label(sentence, label):
                    listed.setdefault(label, said)
    compared = {w["weakness_id"]: w for w in comparison.get("weaknesses", [])}
    board = []
    for wid in I.RULES:
        row: dict[str, Any] = {"id": wid, "label": I.LABELS[wid], "unit": I.UNITS[wid]}
        w = compared.get(wid)
        for s in SUBJECTS:
            m = _measure(evs[s], wid)
            row[s] = (
                None
                if m is None
                else {
                    "present": m["present"],
                    "value": m["value"],
                    "display": _display(m["unit"], m["value"]),
                }
            )
        row["status"] = w.get("status") if w else None
        row["listed"] = listed.get(I.LABELS[wid])
        row["claimed"] = any(
            c.kind == "weakness" and c.label == I.LABELS[wid] for c in packet.claims
        )
        row["reproduced"] = all(reproduced[s][wid] for s in SUBJECTS)
        if row["base"] is None and row["optimized"] is None:
            row["reason"] = none_reason(wid, rows["base"], metrics["base"], facts)
        board.append(row)

    # the metrics, primary first
    shown: dict[str, tuple[str, str]] = {}
    for c in packet.claims:
        for f in c.figures:
            if c.kind in ("metric_worse", "metric_better", "headline") and not f.name.endswith(
                "_base"
            ):
                shown[f.name] = (c.claim_id, c.kind)
    metric_rows = []
    for m in comparison.get("metrics", []):
        cid, kind = shown.get(m["metric"], (None, None))
        base_d, opt_d = show(m["unit"], m["base"]), show(m["unit"], m["optimized"])
        metric_rows.append(
            {
                "metric": m["metric"],
                "label": m["label"],
                "unit": m["unit"],
                "base": m["base"],
                "optimized": m["optimized"],
                "base_display": base_d,
                "opt_display": opt_d,
                "better": m["better"],
                "improvement": m.get("improvement"),
                "claim": cid,
                "shown": {"metric_worse": "worse", "metric_better": "better"}.get(kind, "same")
                if kind != "headline"
                else None,
                "primary": m["metric"] == comparison.get("primary_metric"),
                "same_display_differs": base_d == opt_d and m["base"] != m["optimized"],
            }
        )

    # the headline's strays: numbers the guard could not trace, drawn on the success strip
    # only where the headline is the one claim their clause (or sentence) speaks of
    headline = next((c for c in view["claims"] if c["kind"] == "headline"), None)
    strays = []
    if headline and not view["empty"]:
        for m in view["marks"]:
            if m["check"] != "number_provenance":
                continue
            text = view["model_text"][m["a"] : m["b"]]
            in_headline = bool(m.get("alone")) and m.get("on") == [headline["id"]]
            value = None
            hit = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*%\s*", text)
            if hit:
                value = float(hit.group(1)) / 100
            strays.append({"text": text, "value": value, "in_headline": in_headline, "on": m["on"]})

    # the bridge's options and why any was dropped
    bridge = compared.get("ss_bridge")
    dropped = {}
    if bridge:
        for s in SUBJECTS:
            for d in ((bridge.get(s) or {}).get("text") or {}).get("dropped_options") or []:
                dropped[d["option_id"]] = d["reason"]

    need = opt.get("need") or {}
    return {
        "rows": {s: rows_view(rows[s]) for s in SUBJECTS},
        "marks": marks,
        "reproduced": reproduced,
        "board": board,
        "metrics": metric_rows,
        "strays": strays,
        "need": {
            "stated": need.get("stated"),
            "judged_at": need.get("judged_at"),
            "fundable": need.get("fundable"),
            "short": need.get("short"),
            "note": need.get("note"),
        },
        "objective": opt.get("objective"),
        "objective_value": opt.get("objective_value"),
        "start_savings": None if facts is None else facts.start_savings,
        "never_say": never_say_found(packet, view["model_text"], view["code_text"]),
        "dropped_options": dropped,
        "versions": {
            "engine": {s: sims[s].get("engine_version") for s in SUBJECTS}
            | {"optimize": opt.get("engine_version")},
            "seed": sims["base"].get("seed"),
            "market_set": sims["base"].get("market_set"),
        },
    }


def list_row(view: dict) -> dict:
    """The plan list's row for a request."""
    row = {
        k: view.get(k)
        for k in (
            "request_id",
            "plan_id",
            "spec",
            "outcome",
            "superseded",
            "strict",
            "lenient",
            "failed",
            "status",
        )
    }
    if "claims" not in view:
        return row | {"weaknesses": [], "lost": 0, "short": None, "strict_only": False}
    row["strict_only"] = bool(view["lenient"]) and not view["strict"]
    row["lost"] = sum(c["fate"] == "lost" for c in view["claims"])
    row["weaknesses"] = [
        {"label": c["label"], "status": c["status"]}
        for c in view["claims"]
        if c["kind"] == "weakness"
    ]
    row["short"] = view["visuals"]["need"].get("short")
    row["reproduced"] = all(r["reproduced"] for r in view["visuals"]["board"])
    return row


def view_log(records: Sequence, source: str = "") -> dict:
    """The whole page's data: the protected lines, the list and every request's page."""
    groups = requests(records)
    if not groups:
        raise ViewError("the log holds no requests")
    check_versions(groups)
    plans = [view_plan(g) for g in groups]
    return {
        "view_version": VIEW_VERSION,
        "source": source,
        "guard_policy_logged": sorted({p["manifest"].get("guard_policy") for p in plans} - {None}),
        "guard_policy_code": G.GUARD_POLICY_VERSION,
        "lines": protected_lines(),
        "reasons": REASONS,
        "list": [list_row(p) for p in plans],
        "plans": {p["request_id"]: p for p in plans},
    }


def page(data: dict) -> str:
    """The self-contained HTML page for ``data`` (`view_log`)."""
    # No "<" in the script at all: "</script" would close it, and "<!--" with a later
    # "<script" would keep it from closing. JSON and JavaScript read \u003c as "<".
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = TEMPLATE.read_text(encoding="utf-8")
    marker = "/*__DATA__*/null"
    if template.count(marker) != 1:
        raise ViewError("the page template has no single data marker")
    return template.replace(marker, payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("log", help="a JSON-lines log of the harness")
    parser.add_argument("--out", help="the page to write (default: <log>.view.html)")
    args = parser.parse_args(argv)
    log = Path(args.log)
    out = Path(args.out) if args.out else log.with_suffix(".view.html")
    try:
        data = view_log(read_log(log), source=log.name)
        out.write_text(page(data), encoding="utf-8")
    except (ViewError, LogUnreadable, OSError) as error:
        parser.exit(2, f"log_view: {error}\n")
    shown = sum("claims" in p for p in data["plans"].values())
    print(f"wrote {out}: {len(data['plans'])} requests, {shown} with a page")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
