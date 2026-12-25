import unittest
import d1_budget_monitor as m

class Monitor(unittest.TestCase):
    def run_(self, totals, argv=("--account", "a", "--arm", "testdb")):
        writes = []
        def fetch(account, day):
            if isinstance(totals, Exception):
                raise totals
            return totals
        return m.main(list(argv), fetch=fetch, write=lambda p, b: writes.append(p)), writes

    def test_below_limits_arms(self):
        rc, w = self.run_({"rowsWritten": 10, "rowsRead": 10})
        self.assertEqual((rc, len(w)), (0, 1))

    def test_over_limit_does_not_arm(self):
        rc, w = self.run_({"rowsWritten": 60_000, "rowsRead": 10})
        self.assertEqual((rc, w), (2, []))

    def test_unreadable_analytics_fails_closed(self):
        rc, w = self.run_(RuntimeError("boom"))
        self.assertEqual((rc, w), (3, []))

    def test_production_database_refused(self):
        rc, w = self.run_({"rowsWritten": 0, "rowsRead": 0}, ("--account", "a", "--arm", m.PRODUCTION_DB))
        self.assertEqual((rc, w), (3, []))

if __name__ == "__main__":
    unittest.main()
