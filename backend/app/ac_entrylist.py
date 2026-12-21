"""``entry_list.ini`` of an Assetto Corsa server, in the shape ACSM uses: one
``[CAR_n]`` section per car, the drivers of a crew joined by ``;``."""

class EntryListError(ValueError):
    pass


def ini_value(value) -> str:
    """One line, and no ``;``: it separates the drivers of a car."""
    return " ".join(str(value or "").replace(";", " ").split())


def driver_name(driver: dict) -> str:
    full = " ".join(filter(None, [driver.get("first_name"), driver.get("last_name")]))
    return ini_value(full or driver.get("nickname") or driver.get("login"))


def render_entry_list(entries: list[dict], car_mods: dict) -> str:
    """``entries``: name (team or crew, may be empty), number, car, drivers.

    A car's mod folder comes from the site's settings; a car that is already
    named like a folder needs no setting. The skin is left empty for ACSM."""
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
            "SKIN": "",
            "BALLAST": 0,
            "SPECTATOR_MODE": 0,
            "RESTRICTOR": 0,
            "FIXED_SETUP": "",
        }
        sections.append("\n".join([f"[CAR_{index}]", *(f"{key}={value}" for key, value in fields.items())]))
    if missing:
        raise EntryListError(f"Set the mod folder for these cars: {', '.join(dict.fromkeys(missing))}")
    return "\n\n".join(sections) + "\n"
