import unittest
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from slowapi.errors import RateLimitExceeded

from app import rate_limit
from app.avatar_uploads import current_upload_day, ensure_avatar_upload_allowed
from app.main import app as site
from app.rate_limit import ROUTE_LIMIT_DEFAULTS, RuntimeLimiter, clean_route_limits, set_route_limits


class RouteLimitsTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(set_route_limits, None)
        store = rate_limit._get_runtime_limit_store
        rate_limit._get_runtime_limit_store = lambda: None
        self.addCleanup(setattr, rate_limit, "_get_runtime_limit_store", store)

    def test_every_default_in_the_code_can_be_edited(self):
        self.assertEqual([key for key, limit in ROUTE_LIMIT_DEFAULTS.items() if not rate_limit.ROUTE_LIMIT_PATTERN.fullmatch(limit)], [])
        self.assertNotIn("app_settings.update_rate_limits", ROUTE_LIMIT_DEFAULTS)
        names = {f"{r.endpoint.__module__.rsplit('.', 1)[-1]}.{r.endpoint.__name__}" for r in site.routes if hasattr(r, "endpoint")}
        self.assertEqual(set(ROUTE_LIMIT_DEFAULTS) - names, {"avatar.daily"})

    def test_bad_values_never_replace_a_default(self):
        for value in (None, [], "x", {"races.close_race": "0/minute"}, {"races.close_race": "10001/minute"}, {"races.close_race": "fast"},
                      {"races.close_race": 5}, {"races.close_race": "5/second"}, {"nope.nope": "5/minute"}, {"avatar.daily": "5/minute"},
                      {"races.close_race": ROUTE_LIMIT_DEFAULTS["races.close_race"]}):
            self.assertEqual(clean_route_limits(value), {}, value)
        self.assertEqual(clean_route_limits({"races.close_race": "10000/hour"}), {"races.close_race": "10000/hour"})

    def test_an_override_changes_the_limit_and_a_reset_restores_it(self):
        app = FastAPI()
        limiter = RuntimeLimiter(key_func=lambda request: "someone")
        app.state.limiter = limiter
        app.add_exception_handler(RateLimitExceeded, lambda request, exc: JSONResponse({}, status_code=429))

        @app.get("/{item}")
        @limiter.limit("3/minute")
        async def limited_probe(item: str, request: Request):
            return {}

        self.addCleanup(ROUTE_LIMIT_DEFAULTS.pop, "test_rate_limits.limited_probe")
        client = TestClient(app)
        passed = lambda path: [client.get(path).status_code for _ in range(8)].count(200)
        self.assertEqual(passed("/a"), 3)
        set_route_limits({"test_rate_limits.limited_probe": "5/minute"})
        self.assertEqual(passed("/b"), 5)
        set_route_limits({})
        self.assertEqual(passed("/c"), 3)

    def test_the_avatar_limit_follows_the_setting(self):
        entity = SimpleNamespace(avatar_upload_count=3, avatar_upload_window_start=current_upload_day())
        with self.assertRaises(HTTPException):
            ensure_avatar_upload_allowed(entity)
        set_route_limits({"avatar.daily": "4/day"})
        ensure_avatar_upload_allowed(entity)


if __name__ == "__main__":
    unittest.main()
