import tempfile
import unittest
from pathlib import Path
from nova_qa.knowledge import MarkdownWikiProvider

class WikiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'a.md').write_text('# Search\nCoffee search result\n', encoding='utf-8')
        (self.root / 'secret.md').write_text('# Secret\nCoffee secret\n', encoding='utf-8')

    def test_search_scope_hash_and_budget(self):
        wiki = MarkdownWikiProvider(self.root, {'a.md'})
        hits = wiki.search('coffee', 4)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].path, 'a.md')
        self.assertEqual(len(hits[0].sha256), 64)
        self.assertLessEqual(len(hits[0].excerpt), 16)
        self.assertEqual(wiki.search('missing', 10), [])
        self.assertEqual(wiki.search('coffee', 0), [])

    def test_traversal_and_symlink_are_skipped(self):
        (self.root / 'link.md').symlink_to(self.root / 'secret.md')
        wiki = MarkdownWikiProvider(self.root, {'../secret.md', 'link.md', 'a.md'})
        self.assertEqual([h.path for h in wiki.search('coffee', 100)], ['a.md'])

    def test_hash_changes_with_source(self):
        wiki = MarkdownWikiProvider(self.root, {'a.md'})
        first = wiki.search('coffee', 100)[0]
        (self.root / 'a.md').write_text('# Search\nCoffee modified\n', encoding='utf-8')
        second = wiki.search('coffee', 100)[0]
        self.assertNotEqual(first.sha256, second.sha256)

if __name__ == '__main__':
    unittest.main()
