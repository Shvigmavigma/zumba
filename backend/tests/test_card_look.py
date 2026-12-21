import unittest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.models import PilotRoleBadge, PilotRoleDisplayMode, Role, User, UserStatus
from app.pilot_roles import pilot_roles_payload
from app.routers import users
from app.schemas import PilotRoleCreate, PilotRoleRead, PilotRoleUpdate, UserUpdate

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


def badge(role_id: int, name: str) -> PilotRoleBadge:
    return PilotRoleBadge(id=role_id, name=name, image_url=None, display_mode=PilotRoleDisplayMode.text, border_color="#ffd500", created_at=NOW, updated_at=NOW)


def make_pilot(card_look: str | None = None, role: Role = Role.pilot) -> User:
    return User(
        id=7, login="pilot", email="pilot@example.com", first_name="Test", last_name="Pilot", nickname="Tester",
        pilot_number=77, sr=5.0, rating=1000, rating_race_count=0, game_ratings={}, exclude_from_rer=False,
        avatar_color="#1652d8", games=["ACC"], role=role, status=UserStatus.active, created_at=NOW, updated_at=NOW,
        show_pilot_roles=True, card_look=card_look,
        pilot_roles=[badge(1, "Победитель BMRL CHAMPIONSHIP 1"), badge(2, "Победитель SPA 4H 2026")],
    )


def flags(roles: list[dict]) -> list[bool | None]:
    return [role["on_card"] for role in roles]


class CardLookTest(unittest.IsolatedAsyncioTestCase):
    def test_the_choice_travels_with_the_roles(self):
        for look, expected in ((None, [None, None]), ("rank", [False, False]), ("role:2", [None, True]), ("role:99", [None, None])):
            pilot = make_pilot(look)
            self.assertEqual(flags(pilot_roles_payload(pilot)), expected, look)
            self.assertEqual(flags(users.user_response(pilot)["pilot_roles"]), expected, look)

    def test_the_choice_itself_is_private(self):
        self.assertNotIn("card_look", users.user_response(make_pilot("rank")))
        self.assertEqual(users.user_response(make_pilot("rank"), private=True)["card_look"], "rank")

    def test_only_a_look_is_accepted(self):
        for look in ("silver", "role:", "role:0", "role:1; drop", "rank:silver"):
            with self.assertRaises(ValidationError, msg=look):
                UserUpdate(card_look=look)

    async def save(self, pilot: User, **changes) -> dict:
        update = getattr(users.update_me, "__wrapped__", users.update_me)
        with patch.object(users, "ensure_unique_user_fields", AsyncMock()), patch.object(users, "user_team_info", AsyncMock(return_value=(None, None))):
            return await update(request=None, payload=UserUpdate(**changes), user=pilot, session=AsyncMock())

    async def test_a_pilot_saves_the_choice_without_review(self):
        pilot = make_pilot()
        saved = await self.save(pilot, card_look="role:2")
        self.assertEqual(pilot.card_look, "role:2")
        self.assertIsNone(pilot.pending_profile_changes)
        self.assertEqual(flags(saved["pilot_roles"]), [None, True])
        await self.save(pilot, card_look=None)
        self.assertIsNone(pilot.card_look)

    async def test_other_edits_keep_the_choice(self):
        pilot = make_pilot("rank")
        await self.save(pilot, nickname="New")
        self.assertEqual(pilot.card_look, "rank")
        self.assertEqual(pilot.pending_profile_changes, {"nickname": "New"})

    async def test_someone_elses_title_is_refused(self):
        pilot = make_pilot()
        with self.assertRaises(HTTPException) as refused:
            await self.save(pilot, card_look="role:3")
        self.assertEqual(refused.exception.status_code, 400)
        self.assertIsNone(pilot.card_look)


class RoleGameTest(unittest.IsolatedAsyncioTestCase):
    async def patch_role(self, role: PilotRoleBadge, **changes) -> PilotRoleBadge:
        update = getattr(users.update_pilot_role, "__wrapped__", users.update_pilot_role)
        session = AsyncMock()
        session.get.return_value = role
        return await update(role_id=role.id, payload=PilotRoleUpdate(**changes), request=None, _=None, session=session)

    async def test_the_game_is_set_kept_and_cleared(self):
        role = badge(1, "Победитель BMRL CHAMPIONSHIP 2")
        await self.patch_role(role, game="LMU")
        self.assertEqual(role.game, "LMU")
        self.assertEqual(PilotRoleRead.model_validate(role).game, "LMU")
        await self.patch_role(role, name="Победитель BMRL CHAMPIONSHIP 3")
        self.assertEqual(role.game, "LMU")
        await self.patch_role(role, game=None)
        self.assertIsNone(role.game)

    def test_the_game_travels_with_the_roles(self):
        pilot = make_pilot()
        pilot.pilot_roles[0].game = "LMU"
        self.assertEqual([role["game"] for role in pilot_roles_payload(pilot)], ["LMU", None])

    def test_an_unknown_game_is_refused(self):
        with self.assertRaises(ValidationError):
            PilotRoleCreate(name="Победитель", game="GT7")


if __name__ == "__main__":
    unittest.main()
