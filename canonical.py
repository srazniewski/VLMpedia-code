"""Deterministic distance-one labels, with Arabic/Roman numerals protected.

Only canonical representatives enter the fuzzy index. Exact archived aliases
also resolve, but do not cause transitive chains of increasingly distant names.
"""
import re
import unicodedata
from collections import defaultdict

ROMAN = re.compile(r'm{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})$')

def norm(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s).casefold()
                if not unicodedata.combining(c))
    return ' '.join(re.sub('[^a-z0-9 ]', ' ', s).split())

def numerals(key):
    return (tuple(re.findall(r'\d+', key)),
            tuple(t for t in key.split() if t and ROMAN.fullmatch(t)))

def within_one(a, b):
    if abs(len(a)-len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i+1:]

def deletions(key):
    return {key[:i]+key[i+1:] for i in range(len(key))}

class LabelIndex:
    def __init__(self):
        self.exact = {}
        self.representatives = {}
        self.deleted = defaultdict(set)
        self.rank = {}

    def add(self, key, ident):
        self.exact[key] = ident
        self.rank.setdefault(ident, len(self.rank))
        self.representatives[key] = ident
        signature = numerals(key)
        for short in deletions(key):
            self.deleted[(signature, short)].add(key)

    def alias(self, key, ident):
        self.exact[key] = ident

    def find(self, key):
        if key in self.exact:
            return self.exact[key]
        signature = numerals(key)
        candidates = set(self.deleted.get((signature, key), ()))
        for short in deletions(key):
            if short in self.representatives:
                candidates.add(short)
            candidates.update(self.deleted.get((signature, short), ()))
        candidates = [k for k in candidates
                      if numerals(k) == signature and within_one(k, key)]
        if not candidates:
            return None
        return min((self.representatives[k] for k in candidates), key=self.rank.get)
