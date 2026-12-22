import sys, pathlib, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "service"))
from exposure import cmp_version, is_affected, exposure_report

class VersionTests(unittest.TestCase):
    def test_ordering(self):
        self.assertLess(cmp_version("1.2.3", "1.2.10"), 0)
        self.assertEqual(cmp_version("v2.0", "2.0.0"), 0)
        self.assertGreater(cmp_version("3.0.2", "3.0.1"), 0)
        self.assertGreater(cmp_version("1.0", "1.0rc1"), 0)

class AffectedTests(unittest.TestCase):
    def test_fixed_version(self):
        adv = {"fixed_version": "3.0.2"}
        self.assertTrue(is_affected("3.0.1", adv))
        self.assertFalse(is_affected("3.0.2", adv))
        self.assertFalse(is_affected("3.1", adv))
    def test_range_and_list(self):
        self.assertTrue(is_affected("1.5", {"affected_range": ">=1.0,<2.0"}))
        self.assertFalse(is_affected("2.0", {"affected_range": ">=1.0,<2.0"}))
        self.assertTrue(is_affected("1.5", {"affected_versions": ["1.5"]}))

PAYLOAD = {"date": "2026-12-22",
 "machines": [
   {"id": "web-1", "internet_facing": True, "criticality": "high",
    "software": [{"name": "openssl", "version": "3.0.1"},
                 {"name": "nginx", "version": "1.27.0"}]},
   {"id": "db-1", "internet_facing": False,
    "software": [{"name": "openssl", "version": "3.0.2"}]}],
 "advisories": [
   {"id": "CVE-2026-0001", "package": "OpenSSL", "severity": "critical",
    "cvss": 9.8, "fixed_version": "3.0.2", "published": "2026-12-20",
    "exploit_known": True},
   {"id": "CVE-2026-0002", "package": "nginx", "severity": "low",
    "fixed_version": "1.27.1", "published": "2026-12-01"}]}

class ReportTests(unittest.TestCase):
    def test_report(self):
        r = exposure_report(PAYLOAD)
        self.assertEqual(r["summary"]["machines"], 2)
        self.assertEqual(r["summary"]["machines_exposed"], 1)
        self.assertEqual(r["summary"]["total_exposures"], 2)
        top = r["patch_plan"][0]
        self.assertEqual(top["advisory"], "CVE-2026-0001")
        self.assertEqual(top["priority"], "P0-today")
        self.assertIn("3.0.1 -> 3.0.2", top["action"])
    def test_empty_fleet(self):
        r = exposure_report({"machines": [], "advisories": []})
        self.assertEqual(r["summary"]["total_exposures"], 0)

if __name__ == "__main__":
    unittest.main()
