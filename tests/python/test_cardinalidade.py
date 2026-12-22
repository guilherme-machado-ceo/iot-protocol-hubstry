"""O pipeline HALE e a grade HPG precisam contar o mesmo conjunto H_N."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from hale_core.hale_equation import HALEPipeline  # noqa: E402
from hpg_core.omnigrid import cardinality_hn  # noqa: E402


class Cardinalidade(unittest.TestCase):
    def test_formula_igual_a_enumeracao(self):
        for n in (1, 2, 5, 16, 32):
            r = HALEPipeline(max_denominator=n).execute()
            self.assertEqual((r.cardinality, r.grid_size), (cardinality_hn(n), cardinality_hn(n)))
        self.assertEqual(HALEPipeline(max_denominator=16).execute().cardinality, 159)


if __name__ == "__main__":
    unittest.main()
