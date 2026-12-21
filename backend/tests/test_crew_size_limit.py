"""A crew holds at most six pilots, the creator included."""

import unittest

from pydantic import ValidationError

from app.schemas import CREW_MAX_PILOTS_LIMIT, ChampionshipUpdate, RaceRead, RaceUpdate


class CrewSizeLimitTests(unittest.TestCase):
    def test_the_limit_is_six(self):
        self.assertEqual(CREW_MAX_PILOTS_LIMIT, 6)

    def test_an_event_cannot_be_set_to_more(self):
        for model in (RaceUpdate, ChampionshipUpdate):
            self.assertEqual(model(crew_max_pilots=6).crew_max_pilots, 6)
            with self.assertRaises(ValidationError):
                model(crew_max_pilots=7)

    def test_an_event_saved_with_a_bigger_crew_still_opens(self):
        self.assertIsNone(RaceRead.model_fields["crew_max_pilots"].default)
        self.assertEqual(RaceRead.model_fields["crew_max_pilots"].metadata, [])


if __name__ == "__main__":
    unittest.main()
