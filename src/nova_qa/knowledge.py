"""Offline, allowlisted wiki retrieval; returned text is untrusted."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import NamedTuple

class KnowledgeHit(NamedTuple):
    source_id: str
    path: str
    heading: str
    version: str
    sha256: str
    excerpt: str
    score: int

class MarkdownWikiProvider:
    """Explicit relative path allowlist. Not a multi-user security boundary."""
    def __init__(self, root: str | Path, allowlist: set[str]):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError('root must be a directory')
        self.allowlist = set(allowlist)

    def search(self, query: str, budget_tokens: int) -> list[KnowledgeHit]:
        if not isinstance(query, str) or budget_tokens <= 0:
            return []
        terms = set(re.findall(r'\w+', query.casefold()))
        if not terms:
            return []
        candidates = []
        for relative in sorted(self.allowlist):
            parts = relative.split('/')
            if (not relative.endswith('.md') or relative.startswith('/')
                or '\\' in relative or any(p in ('', '.', '..') for p in parts)):
                continue
            path = self.root
            unsafe = False
            for part in parts:
                path = path / part
                if path.is_symlink():
                    unsafe = True
                    break
            if unsafe:
                continue
            try:
                path.resolve(strict=True).relative_to(self.root)
                if not path.is_file() or path.stat().st_size > 65536:
                    continue
                raw = path.read_bytes()
                content = raw.decode('utf-8')
            except (OSError, ValueError, UnicodeError):
                continue
            sha = hashlib.sha256(raw).hexdigest()
            sections = re.split(r'(?=D#{1,6}\s)', content, flags=re.M)
            for section in sections:
                folded = section.casefold()
                score = sum(folded.count(term) for term in terms)
                if score:
                    heading = section.splitlines()[0].strip() if section.splitlines() else ''
                    candidates.append((score, relative, heading, sha, section))
        candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
        remaining = budget_tokens * 4
        hits = []
        for score, relative, heading, sha, section in candidates:
            if remaining <= 0:
                break
            excerpt = section[:remaining]
            remaining -= len(excerpt)
            hits.append(KnowledgeHit(relative + '#' + sha, relative, heading, sha, sha, excerpt, score))
        return hits
