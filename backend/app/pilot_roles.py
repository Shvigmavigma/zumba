# A pilot's choice of card (users.card_look): None lets the site decide,
# "rank" is their current RER rank, "role:<id>" the title that role gives.
# Which roles are titles is the site's business (frontend pilotTitle.js).
CARD_LOOK_RANK = "rank"
CARD_LOOK_PATTERN = r"^(rank|role:[1-9][0-9]{0,9})$"


def card_look_allowed(user, look: str | None) -> bool:
    """A pilot can only wear a role they hold."""
    if look is None or look == CARD_LOOK_RANK:
        return True
    return look in {f"role:{role.id}" for role in (getattr(user, "pilot_roles", None) or [])}


def role_on_card(user, role_id: int) -> bool | None:
    """True for the role chosen for the card, False when the pilot chose their rank, None otherwise.

    It travels with the roles, so every list that shows them knows the choice.
    """
    look = getattr(user, "card_look", None)
    if look == CARD_LOOK_RANK:
        return False
    return True if look == f"role:{role_id}" else None


def mark_roles_on_card(user, roles: list[dict]) -> list[dict]:
    return [{**role, "on_card": role_on_card(user, role["id"])} for role in roles]


def pilot_roles_payload(user) -> list[dict]:
    if getattr(user, "show_pilot_roles", True) is False:
        return []
    return [
        {
            "id": role.id,
            "name": role.name,
            "image_url": role.image_url,
            "display_mode": role.display_mode,
            "border_color": role.border_color,
            "created_at": role.created_at,
            "updated_at": role.updated_at,
            "game": role.game,
            "on_card": role_on_card(user, role.id),
        }
        for role in (getattr(user, "pilot_roles", None) or [])
    ]
