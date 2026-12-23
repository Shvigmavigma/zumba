"""``entry_list.ini`` of an Assetto Corsa server, in the shape ACSM uses: one
``[CAR_n]`` section per car, the drivers of a crew joined by ``;``."""

LIVERY_MAX_LENGTH = 160
# Windows does not allow the first ones in a folder name; ";" separates values in the ini.
LIVERY_FORBIDDEN = set('\\/:*?"<>|;')


class EntryListError(ValueError):
    pass


def clean_livery(value: str | None) -> str | None:
    """The skin folder a pilot named, or None when the field is empty.

    It has to match the folder letter for letter, so nothing is corrected
    but the spaces around it."""
    livery = str(value or "").strip()
    if not livery:
        return None
    if len(livery) > LIVERY_MAX_LENGTH:
        raise ValueError(f"Livery name must be at most {LIVERY_MAX_LENGTH} characters")
    if livery in {".", ".."} or any(char in LIVERY_FORBIDDEN or not char.isprintable() for char in livery):
        raise ValueError("Livery must be the name of a skin folder")
    return livery


def livery_after_change(item, data: dict, car_changed: bool) -> str | None:
    """The livery of an entry after a change of it (``data``: the fields sent).
    A skin belongs to one car: with another car the old one is dropped."""
    if "livery" in data:
        return data["livery"]
    return None if car_changed else item.livery


def ini_value(value) -> str:
    """One line, and no ``;``: it separates the drivers of a car."""
    return " ".join(str(value or "").replace(";", " ").split())


def driver_name(driver: dict) -> str:
    full = " ".join(filter(None, [driver.get("first_name"), driver.get("last_name")]))
    return ini_value(full or driver.get("nickname") or driver.get("login"))


def render_entry_list(entries: list[dict], car_mods: dict) -> str:
    """``entries``: name (team or crew, may be empty), number, car, drivers.

    A car's mod folder comes from the site's settings; a car that is already
    named like a folder needs no setting. The skin is the one the pilot named
    when registering; without it the field is empty and ACSM assigns one."""
    if not entries:
        raise EntryListError("There are no participants to export")
    mods = {name.casefold(): mod for name, mod in car_mods.items()}
    sections: list[str] = []
    missing: list[str] = []
    for index, entry in enumerate(entries):
        car = ini_value(entry.get("car"))
        mod = mods.get(car.casefold())
        folder = ini_value(mod.folder) if mod else ""
        if not folder and car and " " not in car and car.upper() != "TBD":
            folder = car
        if not folder:
            missing.append(car or "TBD")
            continue
        number = entry.get("number")
        team = " ".join(filter(None, [ini_value(entry.get("name")), f"{number:03d}" if number is not None else ""]))
        fields = {
            "DRIVERNAME": ";".join(driver_name(driver) for driver in entry["drivers"]),
            "TEAM": team,
            "GUID": ";".join(ini_value(driver.get("steam_id")) for driver in entry["drivers"]),
            "MODEL": folder,
            "SKIN": entry.get("livery") or "",
            "BALLAST": 0,
            "SPECTATOR_MODE": 0,
            "RESTRICTOR": 0,
            "FIXED_SETUP": "",
        }
        sections.append("\n".join([f"[CAR_{index}]", *(f"{key}={value}" for key, value in fields.items())]))
    if missing:
        raise EntryListError(f"Set the mod folder for these cars: {', '.join(dict.fromkeys(missing))}")
    return "\n\n".join(sections) + "\n"
