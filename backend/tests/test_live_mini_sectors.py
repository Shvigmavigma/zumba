import unittest

from app.routers import live_timing


def car(best_ms, sectors_ms, pace=None, unit=1_000_000, steps=500):
    """A server-manager car entry whose best lap runs at `pace(share)` (relative speed)."""
    pace = pace or (lambda share: 1.0)
    weights = [1 / pace((index + 0.5) / steps) for index in range(steps)]
    total = sum(weights)
    elapsed, profile = 0.0, []
    for index in range(steps):
        profile.append({"Time": "x", "TimeInLap": round(elapsed * unit), "Lap": 3})
        elapsed += best_ms * weights[index] / total
    return {
        "BestLap": best_ms * 1_000_000,
        "BestLapMiniSectors": profile,
        "BestLapSplits": {str(i): {"SplitTime": value * 1_000_000} for i, value in enumerate(sectors_ms)},
    }


def driver(slot, entry, online=True):
    return {"CarInfo": {"CarID": slot, "DriverName": f"Driver {slot}", "CarModel": "m", "RaceNumber": slot + 10},
            "Cars": {"m": entry}, "NormalisedSplinePos": 0.25}


class MiniSectorTest(unittest.TestCase):
    def test_sector_lines_come_from_the_best_lap_and_each_sector_gets_its_minis(self):
        # Even pace: the sector lines sit where the sector times say.
        fast = car(90_000, [30_000, 36_000, 24_000])
        drivers = [live_timing.public_driver(driver(0, fast), True)]
        minis = live_timing.with_mini_sectors(drivers)

        bounds = minis["bounds"]
        per = live_timing.MINI_PER_SECTOR
        self.assertEqual(len(bounds), 3 * per + 1)
        self.assertAlmostEqual(bounds[per], 30 / 90, places=3)
        self.assertAlmostEqual(bounds[2 * per], 66 / 90, places=3)
        self.assertEqual(bounds[0], 0.0)
        self.assertEqual(bounds[-1], 1.0)
        # Eight equal minis of sector one at an even pace.
        self.assertTrue(all(abs(value - 30_000 / per) <= 2 for value in drivers[0]["miniBest"][:per]))
        self.assertAlmostEqual(sum(drivers[0]["miniBest"]), 90_000, delta=3)
        self.assertNotIn("profile", drivers[0])
        self.assertEqual(drivers[0]["number"], 10)
        self.assertEqual(drivers[0]["s"], 0.25)

    def test_session_best_takes_each_mini_from_whoever_was_fastest_there(self):
        # One driver is quicker in the first half of the lap, the other in the second.
        early = car(92_000, [30_000, 36_000, 26_000], pace=lambda share: 1.1 if share < 0.5 else 0.95)
        late = car(91_000, [30_500, 35_500, 25_000], pace=lambda share: 0.95 if share < 0.5 else 1.1)
        drivers = [live_timing.public_driver(driver(0, early), True), live_timing.public_driver(driver(1, late), False)]
        minis = live_timing.with_mini_sectors(drivers)

        first, second = drivers[0]["miniBest"], drivers[1]["miniBest"]
        self.assertEqual(minis["best"], [min(a, b) for a, b in zip(first, second)])
        self.assertEqual(minis["best"][0], first[0])
        self.assertEqual(minis["best"][-1], second[-1])

    def test_profile_units_are_read_against_the_lap_time(self):
        for unit in (1, 1_000, 1_000_000):
            points = live_timing.lap_profile(car(80_000, [20_000, 30_000, 30_000], unit=unit))
            self.assertAlmostEqual(live_timing.time_at(points, 0.5), 40_000, delta=200)

    def test_no_best_lap_means_no_minis_and_the_lap_is_cut_in_thirds(self):
        entry = {"BestLap": 0, "BestLapMiniSectors": [None] * 500, "BestLapSplits": None}
        drivers = [live_timing.public_driver(driver(0, entry), True)]
        minis = live_timing.with_mini_sectors(drivers)

        self.assertIsNone(drivers[0]["miniBest"])
        self.assertEqual(minis["best"], [None] * (3 * live_timing.MINI_PER_SECTOR))
        self.assertAlmostEqual(minis["bounds"][live_timing.MINI_PER_SECTOR], 1 / 3, places=5)


if __name__ == "__main__":
    unittest.main()
