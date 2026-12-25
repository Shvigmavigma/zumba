"""Classes of a multiclass Assetto Corsa race. The simulator knows none: the
class of a result is the class of its car among the race's ``car_classes``."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Crew, Race
from app.race_assets import get_race_assets
from app.services import UNKNOWN_CLASS, result_rows, result_sort_key


def class_ids_by_car(car_classes: list[dict], car_mods: dict) -> dict[str, int]:
    """Car name or mod folder -> number of its class, from 1."""
    by_car = {car.casefold(): class_id for class_id, item in enumerate(car_classes, start=1) for car in item["cars"]}
    by_folder: dict[str, set[int]] = {}
    for name, mod in car_mods.items():
        if class_id := by_car.get(name.casefold()):
            by_folder.setdefault(mod.folder.strip().casefold(), set()).add(class_id)
    # A folder shared by cars of two classes tells nothing.
    return {**{folder: min(ids) for folder, ids in by_folder.items() if len(ids) == 1}, **by_car}


async def classify_results(session: AsyncSession, race: Race, results: dict | list) -> dict | list:
    """``results`` with a class in every row, before the penalties and the places."""
    if not race.car_classes:
        return results
    class_ids = class_ids_by_car(race.car_classes, (await get_race_assets(session)).ac_car_mods)
    crew_cars = {}
    if race.is_crew_event:
        # A crew's row names the car as the file does, the entry as the site does.
        crew_cars = dict((await session.execute(select(Crew.id, Crew.car_model).where(Crew.race_id == race.id))).tuples().all())

    def class_id(row: dict) -> int | None:
        cars = (crew_cars.get(row.get("crew_id")), row.get("car_model"))
        return next((class_ids[key] for car in cars if (key := str(car or "").strip().casefold()) in class_ids), None)

    def order(item: tuple[int, dict]) -> tuple:
        index, row = item
        return bool(row.get("disqualified")), result_sort_key({**row, "adjusted_finish_ms": row.get("finish_ms")}, index)

    rows: list[dict] = []
    for place, (_, row) in enumerate(sorted(enumerate(result_rows(results)), key=order), start=1):
        number = class_id(row)
        row = {**row, "class_id": number, "class_name": race.car_classes[number - 1]["name"] if number else None, "overall_position": place}
        if number is None:
            row["unrated_reason"] = UNKNOWN_CLASS
        elif row.get("unrated_reason") == UNKNOWN_CLASS:
            del row["unrated_reason"]
        rows.append(row)

    grid: dict[int | None, int] = {}
    for row in sorted((row for row in rows if row.get("qualification_position") is not None), key=lambda row: row["qualification_position"]):
        grid[row["class_id"]] = row["qualification_position"] = grid.get(row["class_id"], 0) + 1

    return {
        **(results if isinstance(results, dict) else {"format": "legacy"}),
        # The classes that raced, the one of the fastest car first.
        "classes": [{"class_id": number, "class_name": race.car_classes[number - 1]["name"]} for number in dict.fromkeys(row["class_id"] for row in rows) if number],
        "rows": rows,
    }
