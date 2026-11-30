import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "drive_report"))
import engagements as eng  # noqa: E402


def make(n, changes, active):
  """Synthetic extract: 1 Hz heartbeat 0..n plus change messages; active(name_time) -> list of event names."""
  times = sorted(set([float(i) for i in range(n + 1)] + list(changes)))
  ev = []
  for t in times:
    for name in active(t):
      ev.append([t, name] + [False] * 10)
  return {"ev": ev, "evt": list(times)}


def steady():
  return make(100, [10.3, 70.3], lambda t: ["fcw"] if 10.3 <= t < 70.3 else [])


class TestEngagements(unittest.TestCase):
  def test_steady_60s(self):
    eps, fallback = eng.event_episodes(steady())
    self.assertFalse(fallback)
    self.assertEqual(len(eps["fcw"]), 1)
    s, e = eps["fcw"][0]
    self.assertEqual(s, 10.3)
    self.assertEqual(e, 70.3)
    self.assertAlmostEqual(e - s, 60.0, places=6)

  def test_two_short_episodes(self):
    def active(t):
      return ["fcw"] if (10.5 <= t < 15.5 or 45.5 <= t < 50.5) else []
    D = make(100, [10.5, 15.5, 45.5, 50.5], active)
    eps, _ = eng.event_episodes(D)
    self.assertEqual(len(eps["fcw"]), 2)
    self.assertAlmostEqual(sum(e - s for s, e in eps["fcw"]), 10.0, places=6)

  def test_active_at_end(self):
    D = make(20, [12.5], lambda t: ["fcw"] if t >= 12.5 else [])
    eps, _ = eng.event_episodes(D)
    self.assertEqual(len(eps["fcw"]), 1)
    self.assertEqual(eps["fcw"][0], (12.5, 20.0))

  def test_old_format_fallback(self):
    D = steady()
    del D["evt"]
    eps, fallback = eng.event_episodes(D)
    self.assertTrue(fallback)
    self.assertEqual(len(eps["fcw"]), 1)
    s, e = eps["fcw"][0]
    self.assertAlmostEqual(e - s, 59.7, places=6)
    self.assertEqual((s, e), (10.3, 70.0))
    rows = [[float(t), "x"] + [False] * 10 for t in list(range(6)) + list(range(20, 26))]
    eps, fallback = eng.event_episodes({"ev": rows})
    self.assertTrue(fallback)
    self.assertEqual(len(eps["x"]), 2)

  def test_summary_lines(self):
    old = steady()
    del old["evt"]
    self.assertIn("old extract", eng.event_summary(old)[0])
    lines = eng.event_summary(steady())
    self.assertFalse(any("old extract" in line for line in lines))
    self.assertEqual(len(lines), 1)
    self.assertIn("episodes 1", lines[0])
    self.assertIn("longest", lines[0])
    self.assertEqual(eng.event_summary({"ev": [], "evt": []}), [])


if __name__ == "__main__":
  unittest.main()
