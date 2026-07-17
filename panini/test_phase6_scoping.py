import unittest

from panini.corpus import phase6_demo_corpus, validate_corpus
from panini.scoping import resolve_scopes, scoped_index


class Phase6ScopingTests(unittest.TestCase):
    def test_phase6_dataset_valid(self):
        corpus = phase6_demo_corpus()
        self.assertEqual(validate_corpus(corpus), [])

    def test_adhikara_propagation_and_reset(self):
        corpus = phase6_demo_corpus()
        scoped = scoped_index(resolve_scopes(corpus))

        self.assertEqual(scoped["S6.001"].effective_adhikara, ("सन्धिः",))
        self.assertEqual(scoped["S6.002"].effective_adhikara, ("सन्धिः",))
        self.assertEqual(scoped["S6.004"].effective_adhikara, ("सन्धिः",))
        self.assertEqual(scoped["S6.005"].effective_adhikara, ())

    def test_anuvritti_propagation(self):
        corpus = phase6_demo_corpus()
        scoped = scoped_index(resolve_scopes(corpus))

        self.assertEqual(scoped["S6.001"].effective_anuvritti, ("अचि",))
        self.assertEqual(scoped["S6.002"].effective_anuvritti, ("अचि",))
        self.assertEqual(scoped["S6.003"].effective_anuvritti, ("हलि",))
        self.assertEqual(scoped["S6.004"].effective_anuvritti, ("अचि", "हलि"))


if __name__ == "__main__":
    unittest.main()

