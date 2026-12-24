import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.models import default_game_ratings
from app.services import (
    SR_TARGET,
    apply_manual_adjustments,
    pending_manual_adjustments,
    record_manual_adjustment,
    reset_ratings_for_recalculation,
)


NOW = datetime(2026, 12, 24, tzinfo=timezone.utc)


def make_user(**fields):
    defaults = dict(rating_adjustments={}, manual_adjustments=[], game_ratings=default_game_ratings(), rating=1000, rating_race_count=0, sr=5)
    return SimpleNamespace(**{**defaults, **fields})


class RatingAdjustmentsTest(unittest.TestCase):
    def test_undated_adjustments_still_shift_the_start(self):
        user = make_user(rating_adjustments={"ACC": 125})
        reset_ratings_for_recalculation(user)
        self.assertEqual(user.game_ratings["ACC"]["rating"], 1125)
        self.assertEqual(user.rating, 1125)

    def test_adjustments_are_applied_in_the_order_of_time(self):
        user = make_user()
        record_manual_adjustment(user, "ACC", 125, NOW)
        record_manual_adjustment(user, SR_TARGET, 2.5, NOW + timedelta(days=2))
        pending = pending_manual_adjustments([user], ("ACC", SR_TARGET))
        apply_manual_adjustments(pending, before=NOW)
        self.assertEqual((user.rating, user.sr), (1000, 5))
        apply_manual_adjustments(pending, before=NOW + timedelta(days=1))
        self.assertEqual((user.rating, user.sr), (1125, 5))
        apply_manual_adjustments(pending)
        self.assertEqual((user.rating, user.sr), (1125, 7.5))

    def test_an_empty_change_is_not_recorded(self):
        user = make_user()
        record_manual_adjustment(user, "ACC", 0, NOW)
        self.assertEqual(user.manual_adjustments, [])


if __name__ == "__main__":
    unittest.main()
