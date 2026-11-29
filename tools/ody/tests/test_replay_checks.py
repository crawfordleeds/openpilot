import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import replay_checks as rc
ROOT = pathlib.Path(__file__).resolve().parents[3]


def good_procs():
  return [
    rc.ProcResult("card", valid=True, counts={"carState": 10, "sendcan": 5}),
    rc.ProcResult("controlsd", valid=True, counts={"carControl": 10}),
    rc.ProcResult("plannerd", valid=True, counts={"longitudinalPlan": 5}),
  ]


def run(procs=None, fp="HONDA_ODYSSEY_5G_MMR", safety=(("hondaBosch", 259),), sendcan=3, **kw):
  return rc.segment_failures(procs if procs is not None else good_procs(), fp, list(safety), sendcan, **kw)


class TestMatchByTime(unittest.TestCase):
  def test_exact_and_near(self):
    rec = [0, 10_000_000, 20_000_000]
    rep = [0, 14_000_000, 20_000_000]
    self.assertEqual(rc.match_by_time(rep, rec, 5_000_000), [(0, 0), (1, 1), (2, 2)])

  def test_outside_tolerance_skipped(self):
    self.assertEqual(rc.match_by_time([0, 100], [0, 10], 5), [(0, 0)])

  def test_dropped_frames(self):
    rec = [i * 10_000_000 for i in range(30)]
    kept = [i for i in range(30) if i % 3 != 2]
    rep = [rec[i] + 4_000_000 for i in kept]
    self.assertEqual(rc.match_by_time(rep, rec, 5_000_000), [(n, i) for n, i in enumerate(kept)])

  def test_tie_takes_smaller_j(self):
    self.assertEqual(rc.match_by_time([5], [0, 10], 10), [(0, 0)])

  def test_empty(self):
    self.assertEqual(rc.match_by_time([], [1, 2], 5), [])
    self.assertEqual(rc.match_by_time([1], [], 5), [])


class TestCompareSeries(unittest.TestCase):
  def test_values(self):
    rep = [(0, 1.0), (10, 2.0), (20, 5.0)]
    rec = [(0, 1.5), (10, 2.0), (20, 3.0)]
    r = rc.compare_series(rep, rec, 1)
    self.assertEqual(r["matched"], 3)
    self.assertEqual(r["total"], 3)
    self.assertAlmostEqual(r["max_abs"], 2.0)
    self.assertAlmostEqual(r["mean_abs"], (0.5 + 0.0 + 2.0) / 3)

  def test_no_match(self):
    r = rc.compare_series([(0, 1.0)], [(1000, 1.0)], 5)
    self.assertEqual(r, {"matched": 0, "total": 1, "max_abs": None, "mean_abs": None})


class TestSegmentFailures(unittest.TestCase):
  def test_all_good(self):
    self.assertEqual(run(), [])

  def test_card_crash_only(self):
    procs = good_procs()
    procs[0] = rc.ProcResult("card", crash="ValueError: boom")
    self.assertEqual(run(procs, fp=None, safety=(), sendcan=0), ["card: crash ValueError: boom"])

  def test_valid_false(self):
    procs = good_procs()
    procs[1].valid = False
    self.assertEqual(run(procs), ["controlsd: check_most_messages_valid is false"])

  def test_wrong_fingerprint(self):
    self.assertEqual(run(fp="HONDA_CIVIC"), ["card: carFingerprint HONDA_CIVIC, expected HONDA_ODYSSEY_5G_MMR"])

  def test_fingerprint_none(self):
    self.assertEqual(run(fp=None), ["card: no carParams output"])

  def test_safety(self):
    self.assertEqual(len(run(safety=[("hondaBosch", 0)])), 1)
    self.assertEqual(run(safety=[("noOutput", 0), ("hondaBosch", 259)]), [])

  def test_sendcan_zero(self):
    self.assertEqual(run(sendcan=0), ["card: no sendcan frame carries messages"])

  def test_controlsd_no_output(self):
    procs = good_procs()
    procs[1].counts = {}
    self.assertEqual(run(procs), ["controlsd: no carControl output"])

  def test_plannerd_no_output(self):
    procs = good_procs()
    procs[2].counts = {"driverAssistance": 3}
    self.assertEqual(run(procs), ["plannerd: no longitudinalPlan output"])

  def test_plannerd_crash(self):
    procs = good_procs()
    procs[2] = rc.ProcResult("plannerd", crash="KeyError: x")
    self.assertEqual(run(procs), ["plannerd: crash KeyError: x"])

  def test_custom_expectations(self):
    self.assertEqual(run(fp="OTHER", safety=[("honda", 1)], expect_fingerprint="OTHER", expect_safety=("honda", 1)), [])
    self.assertEqual(len(run(fp="OTHER", expect_fingerprint="OTHER", expect_safety=("honda", 1))), 1)


class TestNewestFirst(unittest.TestCase):
  def test_order(self):
    names = ["00000007--aa--3", "00000008--bb--2", "00000008--bb--10", "junk", "/x/00000009--cc--0"]
    self.assertEqual(rc.newest_first(names), ["/x/00000009--cc--0", "00000008--bb--10", "00000008--bb--2", "00000007--aa--3"])


class TestWiring(unittest.TestCase):
  def test_replay_segments(self):
    s = (ROOT / "tools/ody/replay_segments.py").read_text()
    for needle in ("plannerd", "from replay_checks import", "--fingerprint", "--safety-model", "--safety-param", "--pick-newest-long", "sys.exit(main("):
      self.assertIn(needle, s)
    for needle in ("len(cs) == len(rec_cs)", "rec_cc[:len(cc)]"):
      self.assertNotIn(needle, s)

  def test_prepush(self):
    s = (ROOT / "tools/ody/prepush.sh").read_text()
    self.assertIn("--pick-newest-long", s)
    self.assertNotIn("tail -40", s)


if __name__ == "__main__":
  unittest.main()
