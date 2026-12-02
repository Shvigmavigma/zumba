import unittest
from types import SimpleNamespace

from app.routers.app_settings import DEFAULT_AVATAR_URL, DEFAULT_BROWSER_DESCRIPTION, DEFAULT_BROWSER_ICON_URL, DEFAULT_BROWSER_TITLE, DEFAULT_LOGOS, DEFAULT_RATING_CHANGE_COEFFICIENT, DEFAULT_REQUESTS_PER_IP_PER_MINUTE, DEFAULT_REQUESTS_PER_USER_PER_MINUTE, DEFAULT_SR_PER_RACE, branding_settings_from_value, system_settings_from_value
from app.services import get_rating_change_coefficient, get_sr_per_race


class BrandingSettingsTest(unittest.TestCase):
    def test_defaults_and_independent_theme_values(self):
        self.assertEqual(
            branding_settings_from_value(None).model_dump(),
            {
                **DEFAULT_LOGOS,
                "default_avatar_url": DEFAULT_AVATAR_URL,
                "browser_title": DEFAULT_BROWSER_TITLE,
                "browser_description": DEFAULT_BROWSER_DESCRIPTION,
                "browser_icon_url": DEFAULT_BROWSER_ICON_URL,
            },
        )
        self.assertEqual(
            branding_settings_from_value({"light_logo_url": "/custom-light.png"}).model_dump(),
            {
                "light_logo_url": "/custom-light.png",
                "dark_logo_url": DEFAULT_LOGOS["dark_logo_url"],
                "default_avatar_url": DEFAULT_AVATAR_URL,
                "browser_title": DEFAULT_BROWSER_TITLE,
                "browser_description": DEFAULT_BROWSER_DESCRIPTION,
                "browser_icon_url": DEFAULT_BROWSER_ICON_URL,
            },
        )

    def test_system_settings_are_normalized(self):
        self.assertEqual(
            system_settings_from_value(None).model_dump(),
            {
                "requests_per_user_per_minute": DEFAULT_REQUESTS_PER_USER_PER_MINUTE,
                "requests_per_ip_per_minute": DEFAULT_REQUESTS_PER_IP_PER_MINUTE,
                "rating_change_coefficient": DEFAULT_RATING_CHANGE_COEFFICIENT,
                "sr_per_race": DEFAULT_SR_PER_RACE,
                "show_setups_section": True,
            },
        )
        normalized = system_settings_from_value({"rate_limit_per_minute": 0, "rating_change_coefficient": 99})
        self.assertEqual(normalized.requests_per_user_per_minute, 1)
        self.assertEqual(normalized.requests_per_ip_per_minute, 1)
        self.assertEqual(normalized.rating_change_coefficient, 10)
        self.assertEqual(normalized.sr_per_race, DEFAULT_SR_PER_RACE)
        separate = system_settings_from_value({"requests_per_user_per_minute": 5, "requests_per_ip_per_minute": 7})
        self.assertEqual(separate.requests_per_user_per_minute, 5)
        self.assertEqual(separate.requests_per_ip_per_minute, 7)

    def test_legacy_sr_coefficient_is_migrated_to_common_rating_coefficient(self):
        normalized = system_settings_from_value({"sr_change_coefficient": 2.5})
        self.assertEqual(normalized.rating_change_coefficient, 2.5)
        self.assertEqual(normalized.sr_per_race, DEFAULT_SR_PER_RACE)


class RatingRuntimeSettingsTest(unittest.IsolatedAsyncioTestCase):
    async def test_rating_runtime_uses_admin_settings(self):
        class Session:
            async def get(self, model, key):
                return SimpleNamespace(value={"rating_change_coefficient": 2.0, "sr_per_race": 0.75})

        self.assertEqual(await get_rating_change_coefficient(Session()), 2.0)
        self.assertEqual(await get_sr_per_race(Session()), 0.75)


if __name__ == "__main__":
    unittest.main()


class SeasonSettingsTest(unittest.TestCase):
    def test_winter_mode_is_off_until_switched_on(self):
        from app.routers.app_settings import season_settings_from_value

        self.assertFalse(season_settings_from_value(None).winter_mode)
        self.assertFalse(season_settings_from_value({"winter_mode": "off"}).winter_mode)
        self.assertTrue(season_settings_from_value({"winter_mode": True}).winter_mode)
        self.assertTrue(season_settings_from_value({"winter_mode": "on"}).winter_mode)

    def test_the_winter_palette_is_blue_unless_set_to_red(self):
        from app.routers.app_settings import season_settings_from_value

        self.assertEqual(season_settings_from_value(None).winter_palette, "blue")
        self.assertEqual(season_settings_from_value({"winter_mode": True}).winter_palette, "blue")
        self.assertEqual(season_settings_from_value({"winter_palette": "red"}).winter_palette, "red")
        self.assertEqual(season_settings_from_value({"winter_palette": "xmas"}).winter_palette, "xmas")
        self.assertEqual(season_settings_from_value({"winter_palette": "green"}).winter_palette, "blue")


class SeasonSettingsUpdateTest(unittest.IsolatedAsyncioTestCase):
    async def update(self, saved, payload):
        from app.routers.app_settings import update_season_settings
        from app.schemas import SeasonSettingsUpdate

        setting = SimpleNamespace(value=saved)

        class Session:
            async def get(self, model, key):
                return setting

            async def commit(self):
                pass

        # The rate limiter wraps the handler; call the function under it.
        handler = getattr(update_season_settings, "__wrapped__", update_season_settings)
        result = await handler(payload=SeasonSettingsUpdate(**payload), request=None, _=None, session=Session())
        return result, setting.value

    async def test_one_field_keeps_the_other(self):
        result, saved = await self.update({"winter_mode": True, "winter_palette": "blue"}, {"winter_palette": "red"})
        self.assertEqual(saved, {"winter_mode": True, "winter_palette": "red"})
        self.assertTrue(result.winter_mode)
        result, saved = await self.update({"winter_mode": True, "winter_palette": "red"}, {"winter_mode": False})
        self.assertEqual(saved, {"winter_mode": False, "winter_palette": "red"})
        result, saved = await self.update({"winter_mode": True, "winter_palette": "red"}, {"winter_palette": "xmas"})
        self.assertEqual(saved, {"winter_mode": True, "winter_palette": "xmas"})
