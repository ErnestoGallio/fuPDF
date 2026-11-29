"""Conservative inverses of a bounded subset of OpenType GSUB."""

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
from itertools import product
from struct import unpack_from
from unicodedata import normalize

from fontTools import agl, unicodedata
from fontTools.ttLib import TTFont

from ..domain.editorial_unicode import MAX_SEQUENCE, expand_standard as expand, usable_recovery as usable
from .unicode_pdf import UnsupportedUnicodeEvidence

MAX_TABLES = 128
MAX_LOOKUPS = 1024
MAX_RULES = 100_000
MAX_ALTERNATIVES = 32
MAX_DEPTH = 4
SEMANTIC_FEATURES = frozenset({"liga", "dlig", "clig", "rlig", "ccmp"})


def _validate_sfnt(data: bytes) -> None:
    if len(data) < 12 or data[:4] != b"\x00\x01\x00\x00":
        raise UnsupportedUnicodeEvidence("unsupported_font_program")
    count, = unpack_from(">H", data, 4)
    end = 12 + 16 * count
    if not 0 < count <= MAX_TABLES or end > len(data):
        raise UnsupportedUnicodeEvidence("font_table_count")
    tags = set()
    ranges = []
    for i in range(12, end, 16):
        tag, _, offset, length = unpack_from(">4sIII", data, i)
        if (tag in tags or offset+length > len(data) or length and offset < end
                or tag in (b"cmap", b"GSUB", b"post") and length > 2*1024*1024):
            raise UnsupportedUnicodeEvidence("invalid_font_table")
        tags.add(tag)
        if length:
            ranges.append((offset, offset+length))
    ranges.sort()
    if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        raise UnsupportedUnicodeEvidence("overlapping_font_tables")


@dataclass(frozen=True, slots=True)
class Ligature:
    components: tuple[str, ...]
    lookup: int


@dataclass(frozen=True, slots=True)
class Contextual:
    source: str
    before: tuple[frozenset[str], ...]
    after: tuple[frozenset[str], ...]
    parent: int
    child: int


@dataclass(frozen=True, slots=True)
class Multiple:
    source: str
    output: tuple[str, ...]
    target: int


def _records(table):
    """Find references in OpenType rule containers, without following lookup IDs."""
    todo = [table]
    visited = 0
    while todo:
        item = todo.pop()
        visited += 1
        if visited > MAX_RULES:
            raise UnsupportedUnicodeEvidence("context_rules_limit")
        if hasattr(item, "LookupListIndex") and hasattr(item, "SequenceIndex"):
            yield item
        elif isinstance(item, list):
            todo.extend(x for x in item if hasattr(x, "__dict__"))
        elif hasattr(item, "__dict__"):
            todo.extend(x for x in vars(item).values() if isinstance(x, list) or hasattr(x, "__dict__"))


class FontEvidence:
    def __init__(self, data: bytes) -> None:
        _validate_sfnt(data)
        with TTFont(BytesIO(data), lazy=True) as font:
            self.order = tuple(font.getGlyphOrder())
            self.gids = {name: i for i, name in enumerate(self.order)}
            self.cmap: dict[str, set[str]] = defaultdict(set)
            self.variant_targets = set()
            cmap_entries = 0
            if "cmap" in font:
                for table in font["cmap"].tables:
                    if table.isUnicode() and hasattr(table, "cmap"):
                        cmap_entries += len(table.cmap)
                        if cmap_entries > MAX_RULES:
                            raise UnsupportedUnicodeEvidence("cmap_entry_limit")
                        for cp, name in table.cmap.items():
                            if 0 <= cp <= 0x10ffff and usable(chr(cp)):
                                self.cmap[name].add(expand(chr(cp)))
                    if table.format == 14:
                        self.variant_targets.update(n for choices in table.uvsDict.values() for _, n in choices if n)
            self.names = frozenset(self.order) if "post" in font and font["post"].formatType in (1., 2., 2.5) else frozenset()
            self.ligatures: dict[str, list[Ligature]] = defaultdict(list)
            self.contexts: dict[str, list[Contextual]] = defaultdict(list)
            self.multiples: dict[str, list[Multiple]] = defaultdict(list)
            self.blocked = set()
            self.script_features: dict[str, tuple[dict[int, frozenset[str]], ...]] = {}
            if "GSUB" in font:
                self._read_gsub(font["GSUB"].table)

    def _read_gsub(self, gsub) -> None:
        if not gsub.LookupList or not gsub.ScriptList or not gsub.FeatureList:
            return
        lookups = gsub.LookupList.Lookup
        if len(lookups) > MAX_LOOKUPS or getattr(gsub, "FeatureVariations", None) is not None:
            raise UnsupportedUnicodeEvidence("unsupported_gsub_inventory")
        features = gsub.FeatureList.FeatureRecord
        direct = set()
        for script in gsub.ScriptList.ScriptRecord:
            languages = (script.Script.DefaultLangSys, *(r.LangSys for r in script.Script.LangSysRecord))
            script_rules = []
            for lang in languages:
                support = defaultdict(set)
                if lang is not None:
                    ids = list(lang.FeatureIndex)
                    if lang.ReqFeatureIndex != 0xffff:
                        ids.append(lang.ReqFeatureIndex)
                    for i in ids:
                        item = features[i]
                        for lookup in item.Feature.LookupListIndex:
                            direct.add(lookup)
                            support[lookup].add(item.FeatureTag)
                script_rules.append({i: frozenset(tags) for i, tags in support.items()})
            self.script_features[script.ScriptTag] = tuple(script_rules)

        tables = []
        for lookup in lookups:
            tables.append(tuple((t.ExtensionLookupType, t.ExtSubTable) if lookup.LookupType == 7
                                else (lookup.LookupType, t) for t in lookup.SubTable))
        callsites = defaultdict(list)
        count = 0
        for i, subtables in enumerate(tables):
            for kind, table in subtables:
                if kind in (5, 6):
                    for record in _records(table):
                        supported = (kind == 6 and table.Format == 3 and len(table.InputCoverage) == 1
                                     and len(table.SubstLookupRecord) == 1 and record.SequenceIndex == 0
                                     and not lookups[i].LookupFlag
                                     and len(table.BacktrackCoverage) <= MAX_DEPTH
                                     and len(table.LookAheadCoverage) <= MAX_DEPTH)
                        callsites[record.LookupListIndex].append((i, table if supported else None))
                elif kind == 4:
                    for first, ligatures in table.ligatures.items():
                        for lig in ligatures:
                            count += 1
                            if lookups[i].LookupFlag or len(lig.Component) >= MAX_SEQUENCE:
                                self.blocked.add(lig.LigGlyph)
                            else:
                                self.ligatures[lig.LigGlyph].append(Ligature((first, *lig.Component), i))
                elif kind == 2:
                    for source, output in table.mapping.items():
                        count += len(output)
                        for slot, glyph in enumerate(output):
                            if len(output) > MAX_SEQUENCE:
                                self.blocked.add(glyph)
                            else:
                                self.multiples[glyph].append(Multiple(source, tuple(output), slot))
                elif kind == 3:
                    self.blocked.update(g for values in table.alternates.values() for g in values)
                elif kind == 8:
                    self.blocked.update(table.Substitute)
                elif kind != 1:
                    raise UnsupportedUnicodeEvidence("unknown_gsub_lookup")
                if count > MAX_RULES:
                    raise UnsupportedUnicodeEvidence("gsub_rule_limit")
        for child, subtables in enumerate(tables):
            sites = callsites[child]
            for kind, table in subtables:
                if kind != 1:
                    continue
                if child in direct or not sites or lookups[child].LookupFlag or any(t is None for _, t in sites):
                    self.blocked.update(table.mapping.values())
                    continue
                for parent, context in sites:
                    before = tuple(frozenset(c.glyphs) for c in context.BacktrackCoverage)
                    after = tuple(frozenset(c.glyphs) for c in context.LookAheadCoverage)
                    for source in context.InputCoverage[0].glyphs:
                        target = table.mapping.get(source)
                        if target is not None:
                            count += 1
                            self.contexts[target].append(Contextual(source, before, after, parent, child))
                if count > MAX_RULES:
                    raise UnsupportedUnicodeEvidence("gsub_rule_limit")
        # A nested or conditional caller for a ligature lookup may impose
        # conditions that this interpreter cannot independently verify.
        self.blocked.update(name for name, forms in self.ligatures.items() if any(callsites[r.lookup] for r in forms))

    def _active(self, lookup: int, value: str, context: str) -> bool:
        scripts = {unicodedata.script(c) for c in value} - {"Zyyy", "Zinh", "Zzzz"}
        if not scripts:
            scripts = {unicodedata.script(c) for c in context} - {"Zyyy", "Zinh", "Zzzz"}
        if len(scripts) != 1:
            return False
        tags = unicodedata.ot_tags_from_script(next(iter(scripts)))
        language_rules = next((self.script_features[t] for t in tags if t in self.script_features),
                              self.script_features.get("DFLT", ()))
        return bool(language_rules) and all(SEMANTIC_FEATURES & r.get(lookup, frozenset()) for r in language_rules)

    def _inverse(self, name: str, trail: tuple[str, ...], budget: list[int]) -> tuple[set[str], set[str], bool]:
        budget[0] -= 1
        if budget[0] < 0 or len(trail) > MAX_DEPTH or name in trail or name in self.blocked or name in self.variant_targets:
            return set(), set(), False
        values = set(self.cmap.get(name, ()))
        provenance = {"cmap"} if values else set()
        for rule in self.ligatures.get(name, ()):
            inverses = [self._inverse(g, (*trail, name), budget) for g in rule.components]
            if any(not v or not complete for v, _, complete in inverses):
                return values, provenance, False
            readings = {""}
            for alternatives, steps, _ in inverses:
                if len(readings)*len(alternatives) > MAX_ALTERNATIVES:
                    return values, provenance, False
                readings = {a+b for a, b in product(readings, alternatives)}
                provenance.update(steps)
            if any(not usable(v) or not self._active(rule.lookup, v, "") for v in readings):
                return values, provenance, False
            values.update(readings)
            provenance.add(f"GSUB:ligature:{rule.lookup}:" + ",".join(str(self.gids[g]) for g in rule.components))
        return values, provenance, len(values) <= MAX_ALTERNATIVES

    def resolve(self, gid: int, before: tuple[int, ...], after: tuple[int, ...],
                neighbors: str) -> tuple[str, tuple[str, ...]] | None:
        if not 0 < gid < len(self.order):
            return None
        name = self.order[gid]
        past = tuple(self.order[g] if 0 < g < len(self.order) else "" for g in before)
        future = tuple(self.order[g] if 0 < g < len(self.order) else "" for g in after)
        values, rules, complete = self._inverse(name, (), [128])
        if not complete:
            return None
        matching_context = False
        for rule in self.contexts.get(name, ()):
            if (len(past) < len(rule.before) or len(future) < len(rule.after)
                    or any(g not in allowed for g, allowed in zip(past, rule.before))
                    or any(g not in allowed for g, allowed in zip(future, rule.after))):
                continue
            candidates = self.cmap.get(rule.source, ())
            if not candidates or any(not self._active(rule.parent, s, neighbors) for s in candidates):
                return None
            matching_context = True
            values.update(candidates)
            method = "chain_backtrack" if rule.before else "chain"
            rules.add(f"GSUB:{method}:{rule.parent}:{rule.child}:{self.gids[rule.source]}")
        if self.contexts.get(name) and not matching_context:
            return None
        # Check another way to get the same glyph via a multiple substitution.
        # It is compatible only if the actual neighbors prove the complete
        # output, and the competing source canonically equals that output.
        for rule in self.multiples.get(name, ()):
            prefix, suffix = rule.output[:rule.target], rule.output[rule.target+1:]
            if (past[:len(prefix)] != prefix[::-1] or future[:len(suffix)] != suffix):
                continue
            parts = [values if g == name else self.cmap.get(g, ()) for g in rule.output]
            source = self.cmap.get(rule.source, ())
            if not source or any(len(p) != 1 for p in parts):
                return None
            formed = normalize("NFD", "".join(next(iter(p)) for p in parts))
            if any(normalize("NFD", s) != formed for s in source):
                return None
            rules.add(f"GSUB:canonical_composition:{self.gids[rule.source]}")
        if name in self.names:
            named = expand(agl.toUnicode(name))
            if usable(named):
                values.add(named)
                rules.add("post:AGL")
        return (next(iter(values)), tuple(sorted(rules))) if len(values) == 1 and rules - {"post:AGL"} else None
