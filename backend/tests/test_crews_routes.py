"""The crew endpoints as FastAPI itself reads them.

The flow tests call the route functions directly, so they cannot notice FastAPI
taking a request body for a query parameter. It did: with postponed annotations
in the router, the pinned FastAPI could not resolve the payload types behind the
rate limiter's wrapper, and every crew request with a body answered
"Field required".
"""

import unittest

from fastapi.routing import APIRoute

from app.routers import crews

BODY_ROUTES = {
    ("POST", "/races/{race_id}/crews"),
    ("POST", "/championships/{championship_id}/crews"),
    ("POST", "/races/{race_id}/crews/manual"),
    ("POST", "/championships/{championship_id}/crews/manual"),
    ("PATCH", "/crews/{crew_id}"),
    ("POST", "/crews/{crew_id}/invitations"),
    ("POST", "/crews/{crew_id}/reject"),
    ("PATCH", "/crews/{crew_id}/staff"),
    ("POST", "/crews/{crew_id}/staff/members"),
}


class CrewRouteTests(unittest.TestCase):
    def test_payloads_are_read_from_the_request_body(self):
        read_from_body = {
            (method, route.path)
            for route in crews.router.routes
            if isinstance(route, APIRoute) and route.body_field is not None
            for method in route.methods
        }
        self.assertEqual(BODY_ROUTES - read_from_body, set())

    def test_no_payload_is_expected_in_the_address(self):
        for route in crews.router.routes:
            if isinstance(route, APIRoute):
                names = {param.name for param in route.dependant.query_params}
                self.assertNotIn("payload", names, route.path)


if __name__ == "__main__":
    unittest.main()
