import unittest

from panini.corpus import core_corpus, ordered_rules
from panini.derivation import DerivationEngine
from panini.morphology import best_surface, derive_subanta, derive_tinanta


class DerivationPhase3Tests(unittest.TestCase):
    def test_bfs_finds_e_merge(self):
        eng = DerivationEngine(ordered_rules(core_corpus()))
        res = eng.derive(["अ", "|", "इ"], max_depth=3)
        self.assertIn(("ए",), res.finals)
        self.assertGreaterEqual(res.explored, 1)

    def test_trace_for_target(self):
        eng = DerivationEngine(ordered_rules(core_corpus()))
        res = eng.derive(["अ", "|", "उ"], max_depth=3)
        trace = eng.shortest_trace(res, ["ओ"])
        self.assertIsNotNone(trace)
        self.assertTrue(trace)

    def test_tinanta_scaffold(self):
        res = derive_tinanta("भू", "लट्-प्रथम-एक")
        surface = best_surface(res.finals)
        self.assertTrue(surface)

    def test_subanta_scaffold(self):
        res = derive_subanta("राम", "प्रथमा-एक")
        surface = best_surface(res.finals)
        self.assertTrue(surface)


if __name__ == "__main__":
    unittest.main()

