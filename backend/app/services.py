from collections import deque
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AppSetting, DEFAULT_RATING, DEFAULT_SR, MAX_RATING, MAX_SR, MIN_RATING, MIN_SR, RACE_GAMES, Penalty, PenaltyStatus, PenaltyType, Race, RaceStatus, User, default_game_ratings


APPLIED_PENALTY_STATUSES = {PenaltyStatus.active, PenaltyStatus.appealed}
# Faster progression: a full-field winner starting at 1000 reaches 10000 in ~71 races.
RATING_DELTA_SCALE = 2.5
RATING_POSITION_WEIGHT = 100
RATING_EXPECTATION_WEIGHT = 50
RATING_FULL_FIELD_SIZE = 8
SYSTEM_SETTINGS_KEY = "system_settings"
DEFAULT_RATING_CHANGE_COEFFICIENT = 1.5
RATING_ROW_KEYS = ("rating_old", "rating_new", "rating_delta", "rating_expected", "rating_score", "rating_k")
SR_FINISH_BONUS = 0.3
SR_TARGET = "SR"
SR_BONUS_META_KEY = "sr_bonus"


def penalty_time_ms(penalty: Penalty) -> float:
    value = float(penalty.time_penalty_ms or 0)
    if value <= 0 and penalty.penalty_type == PenaltyType.time:
        return float(penalty.penalty_value or 0)
    return value


def penalty_sr_value(penalty: Penalty) -> float:
    value = float(penalty.sr_penalty_value or 0)
    if value <= 0 and penalty.penalty_type == PenaltyType.sr:
        return float(penalty.penalty_value or 0)
    return value


def clamp_rating(value: float) -> int:
    return int(round(min(MAX_RATING, max(MIN_RATING, value))))


def rating_game(game: str | None) -> str:
    return game if game in RACE_GAMES else RACE_GAMES[0]


def user_game_rating_state(user: User, game: str) -> tuple[int, int]:
    ratings = user.game_ratings if isinstance(user.game_ratings, dict) else {}
    item = ratings.get(game) if isinstance(ratings.get(game), dict) else {}
    rating = item.get("rating", user.rating if user.rating is not None else DEFAULT_RATING)
    race_count = item.get("race_count", user.rating_race_count if user.rating_race_count is not None else 0)
    return clamp_rating(float(rating or DEFAULT_RATING)), max(0, int(race_count or 0))


def set_user_game_rating(user: User, game: str, rating: float, race_count: int) -> None:
    ratings = default_game_ratings()
    existing = user.game_ratings if isinstance(user.game_ratings, dict) else {}
    for item_game in RACE_GAMES:
        existing_item = existing.get(item_game)
        if isinstance(existing_item, dict):
            current_rating, current_count = user_game_rating_state(user, item_game)
            ratings[item_game] = {"rating": current_rating, "race_count": current_count}
    normalized_rating = clamp_rating(float(rating))
    normalized_count = max(0, int(race_count))
    ratings[game] = {"rating": normalized_rating, "race_count": normalized_count}
    user.game_ratings = ratings
    if game == RACE_GAMES[0]:
        user.rating = normalized_rating
        user.rating_race_count = normalized_count


def record_manual_adjustment(user: User, target: str, delta: float, at: datetime) -> None:
    """Remember a rating changed by hand. ``target`` is a game code or SR_TARGET.

    The change is kept as a dated difference, so a recalculation replays it
    after the races that had already been run when it was made."""
    if not delta:
        return
    entry = {"at": at.astimezone(timezone.utc).isoformat(), "target": target, "delta": delta}
    user.manual_adjustments = [*(user.manual_adjustments or []), entry]


async def manual_adjustment_time(session: AsyncSession) -> datetime:
    """When a change made now happens in the replay: after every finished race,
    including one that was closed before its scheduled start."""
    last_start = await session.scalar(
        select(func.max(Race.datetime_start)).where(Race.status == RaceStatus.finished, Race.results.is_not(None))
    )
    now = datetime.now(timezone.utc)
    return max(now, last_start) if last_start is not None else now


def pending_manual_adjustments(users: list[User], targets: tuple[str, ...]) -> deque[tuple[datetime, User, str, float]]:
    pending = [
        (datetime.fromisoformat(entry["at"]), user, entry["target"], entry["delta"])
        for user in users
        for entry in user.manual_adjustments or []
        if entry["target"] in targets
    ]
    return deque(sorted(pending, key=lambda item: item[0]))


def apply_manual_adjustments(pending: deque[tuple[datetime, User, str, float]], before: datetime | None = None) -> None:
    """Apply the adjustments made before a race started, or all that are left."""
    while pending and (before is None or pending[0][0] < before):
        _, user, target, delta = pending.popleft()
        if target == SR_TARGET:
            user.sr = clamp_sr(float(user.sr) + delta)
        else:
            rating, race_count = user_game_rating_state(user, target)
            set_user_game_rating(user, target, rating + delta, race_count)


def reset_ratings_for_recalculation(user: User) -> None:
    ratings = default_game_ratings()
    raw_adjustments = user.rating_adjustments if isinstance(user.rating_adjustments, dict) else {}
    for game in RACE_GAMES:
        try:
            adjustment = int(raw_adjustments.get(game, 0))
        except (TypeError, ValueError):
            adjustment = 0
        ratings[game]["rating"] = clamp_rating(DEFAULT_RATING + adjustment)
    user.game_ratings = ratings
    user.rating = ratings[RACE_GAMES[0]]["rating"]
    user.rating_race_count = ratings[RACE_GAMES[0]]["race_count"]


def clamp_sr(value: float) -> float:
    return round(min(MAX_SR, max(MIN_SR, value)), 1)


IRACING_SOURCES = ("iracing", "iracing_crew")


def is_iracing_row(row: dict) -> bool:
    """A row of an imported iRacing file: placed and rated in its class, and
    rated last there when disqualified (the other games leave such a row out)."""
    return row.get("source") in IRACING_SOURCES


def has_classes(results: dict | list | None) -> bool:
    """Places, gaps and rating are counted in each class: a multiclass race or an iRacing file."""
    return isinstance(results, dict) and results.get("classes") is not None


def is_disqualified(row: dict, by_class: bool) -> bool:
    """By the stewards, or by the file where the results are counted in classes
    (a file of the other games only leaves such a row without a time)."""
    return bool(row.get("steward_dq") or (by_class and row.get("disqualified")))


UNKNOWN_CLASS = "unknown_class"


def is_unrated(row: dict) -> bool:
    """Shown in the results, but gives no rating, SR, medals or fan votes."""
    return row.get("status") == "missing" or bool(row.get("unrated_reason"))


def result_sort_key(row: dict, fallback_index: int) -> tuple:
    adjusted = row.get("adjusted_finish_ms", row.get("finish_ms"))
    lap_count = row.get("order_laps", row.get("lap_count", 0)) or 0
    has_time = isinstance(adjusted, (int, float))
    return (
        0 if has_time else 1,
        -int(lap_count) if isinstance(lap_count, (int, float)) else 0,
        float(adjusted) if has_time else float("inf"),
        fallback_index,
    )


def recalculate_class_positions(rows: list[dict]) -> list[dict]:
    """Places and gaps counted in each class; the classes keep their order.
    Cars without a lap come after the finishers, the disqualified after them.
    Cars of no class of the race and the missing have no place."""
    recalculated: list[dict] = []
    entered: list[dict] = []
    unplaced: list[dict] = []
    for row in rows:
        (unplaced if row.get("unrated_reason") == UNKNOWN_CLASS or row.get("status") == "missing" else entered).append(row)
    for class_id in dict.fromkeys(row.get("class_id") for row in entered):
        members = [(index, row) for index, row in enumerate(entered) if row.get("class_id") == class_id]
        members.sort(key=lambda item: (is_disqualified(item[1], True), result_sort_key(item[1], item[0])))
        leader = members[0][1]
        leader_laps = leader.get("lap_count") or 0
        leader_time = leader.get("adjusted_finish_ms", leader.get("finish_ms"))
        for place, (_, row) in enumerate(members, start=1):
            time = None if is_disqualified(row, True) else row.get("adjusted_finish_ms", row.get("finish_ms"))
            laps_down = None if time is None or leader_time is None else max(0, leader_laps - (row.get("lap_count") or 0))
            recalculated.append(
                {
                    **row,
                    "position": place,
                    "class_position": place,
                    "laps_down": laps_down,
                    "gap_ms": max(0, float(time) - float(leader_time)) if laps_down == 0 else None,
                }
            )
    return recalculated + [{**row, "position": None} for row in unplaced]


def recalculate_positions(rows: list[dict], by_class: bool = False) -> list[dict]:
    if by_class or any(is_iracing_row(row) for row in rows):
        return recalculate_class_positions(rows)
    indexed_rows = [(index, row) for index, row in enumerate(rows)]
    sorted_rows = sorted(indexed_rows, key=lambda item: (is_disqualified(item[1], False), result_sort_key(item[1], item[0])))
    leader_adjusted: float | None = None
    leader_laps: int | None = None
    recalculated: list[dict] = []

    for position, (_, row) in enumerate(sorted_rows, start=1):
        updated = dict(row)
        adjusted = updated.get("adjusted_finish_ms", updated.get("finish_ms"))
        lap_count = updated.get("lap_count", 0) or 0
        updated["position"] = position
        if is_disqualified(updated, False):
            updated["gap_ms"] = None
        elif isinstance(adjusted, (int, float)):
            if leader_adjusted is None:
                leader_adjusted = float(adjusted)
                leader_laps = int(lap_count) if isinstance(lap_count, (int, float)) else 0
                updated["gap_ms"] = 0
            elif leader_laps is not None and int(lap_count or 0) == leader_laps:
                updated["gap_ms"] = max(0, float(adjusted) - leader_adjusted)
            else:
                updated["gap_ms"] = None
        recalculated.append(updated)
    return recalculated


def result_rows(results: dict | list | None) -> list[dict]:
    if isinstance(results, list):
        return [row for row in results if isinstance(row, dict)]
    if isinstance(results, dict) and isinstance(results.get("rows"), list):
        return [row for row in results["rows"] if isinstance(row, dict)]
    return []


CREW_DRIVER_RATING_KEYS = (*RATING_ROW_KEYS, "rating_share", "rating_full_delta")
# Crew-row fields that describe the whole car, not one of its drivers.
CREW_ONLY_TIMING_KEYS = (
    "best_lap_ms",
    "best_sectors_ms",
    "valid_laps",
    "qualification_best_lap_ms",
    "qualification_best_sectors_ms",
    "qualification_valid_laps",
    "drivers",
)


def is_crew_row(row: dict) -> bool:
    """A result row of a crew: one car, several drivers in ``drivers``."""
    return row.get("crew_id") is not None and isinstance(row.get("drivers"), list)


def crew_row_drivers(row: dict) -> list[dict]:
    return [driver for driver in row.get("drivers") or [] if isinstance(driver, dict) and driver.get("user_id") is not None]


def driver_shares(row: dict) -> dict[int, float]:
    """How much of a full rating change each driver of a crew row earns.

    A driver's fair share is the crew's distance split evenly between the
    drivers who drove; whoever drove at least that much earns the full change
    (it is never split), whoever drove less earns the part they drove, and a
    driver without a lap earns nothing. Laps are used when known, otherwise
    driving time; with neither, every listed driver counts in full. A driver
    from outside the crew has no share, and in an iRacing file, which always
    has the laps, a crew that did not drive the car earns nothing.
    """
    drivers = [driver for driver in crew_row_drivers(row) if not driver.get("unrated_reason")]
    weights: dict[int, float] = {}
    for key in ("laps", "drive_ms"):
        values = {int(driver["user_id"]): driver.get(key) for driver in drivers}
        if any(isinstance(value, (int, float)) and value > 0 for value in values.values()):
            weights = {user_id: float(value) if isinstance(value, (int, float)) and value > 0 else 0.0 for user_id, value in values.items()}
            break
    if not weights:
        return {int(driver["user_id"]): 0.0 if is_iracing_row(row) else 1.0 for driver in drivers}
    drove = [value for value in weights.values() if value > 0]
    fair_share = sum(drove) / len(drove)
    return {user_id: min(1.0, value / fair_share) if value > 0 else 0.0 for user_id, value in weights.items()}


def pilot_result_rows(results: dict | list | None) -> list[dict]:
    """Result rows as seen by each pilot.

    A solo row stays as it is. A crew row becomes one row per driver: the
    crew's place, laps and race time with the driver's own best laps and
    rating change. A driver who did not drive is marked ``missing``.
    """
    pilot_rows: list[dict] = []
    for row in result_rows(results):
        if not is_crew_row(row):
            pilot_rows.append(row)
            continue
        shares = driver_shares(row)
        base = {key: value for key, value in row.items() if key not in CREW_ONLY_TIMING_KEYS}
        for driver in crew_row_drivers(row):
            view = {**base, **driver, "crew_lap_count": row.get("lap_count")}
            drove_as_guest = driver.get("unrated_reason") and driver.get("laps")
            if shares.get(int(driver["user_id"]), 0) <= 0 and not drove_as_guest and view.get("status") != "missing":
                view["status"] = "missing"
            pilot_rows.append(view)
    return pilot_rows


def update_result_rows(results: dict | list | None, rows: list[dict]) -> dict | list | None:
    if isinstance(results, list):
        return rows
    if isinstance(results, dict) and isinstance(results.get("rows"), list):
        updated = dict(results)
        updated["rows"] = rows
        return updated
    return results


def set_sr_bonus_meta(results: dict | list | None, meta: dict | None) -> dict | list | None:
    if isinstance(results, dict):
        updated = dict(results)
    elif isinstance(results, list):
        updated = {"format": "legacy", "rows": results}
    else:
        return results
    if meta is None:
        updated.pop(SR_BONUS_META_KEY, None)
    else:
        updated[SR_BONUS_META_KEY] = meta
    return updated


def sr_bonus_meta(results: dict | list | None) -> dict | None:
    if not isinstance(results, dict):
        return None
    meta = results.get(SR_BONUS_META_KEY)
    return meta if isinstance(meta, dict) else None


def sr_bonus_user_ids(results: dict | list | None) -> list[int]:
    user_ids: list[int] = []
    seen: set[int] = set()
    for row in pilot_result_rows(results):
        user_id = row.get("user_id")
        if user_id is None or is_unrated(row):
            continue
        normalized_user_id = int(user_id)
        if normalized_user_id in seen:
            continue
        seen.add(normalized_user_id)
        user_ids.append(normalized_user_id)
    return user_ids


def rating_time_ms(row: dict) -> float | None:
    adjusted = row.get("adjusted_finish_ms", row.get("finish_ms"))
    if isinstance(adjusted, (int, float)):
        return float(adjusted)
    best_lap = row.get("best_lap_ms")
    if isinstance(best_lap, (int, float)):
        return float(best_lap)
    # Disqualified without a best lap: still rated, by the place.
    return 0.0 if is_iracing_row(row) and row.get("disqualified") else None


def rating_source_rows(results: dict | list | None) -> list[dict]:
    best_by_user: dict[int, tuple[int, dict, float]] = {}
    for index, row in enumerate(result_rows(results)):
        user_id = row.get("user_id")
        if user_id is None or row.get("unrated_reason"):
            continue
        time_ms = rating_time_ms(row)
        if time_ms is None:
            continue
        user_id = int(user_id)
        current = best_by_user.get(user_id)
        candidate = (index, row, time_ms)
        if current is None or result_sort_key({**row, "adjusted_finish_ms": time_ms}, index) < result_sort_key({**current[1], "adjusted_finish_ms": current[2]}, current[0]):
            best_by_user[user_id] = candidate
    return [item[1] for item in sorted(best_by_user.values(), key=lambda item: result_sort_key({**item[1], "adjusted_finish_ms": item[2]}, item[0]))]


def rating_positions(rows: list[dict]) -> dict[int, float]:
    explicit_positions: dict[int, float] = {}
    for row in rows:
        user_id = row.get("user_id")
        position = row.get("position")
        if user_id is None or not isinstance(position, (int, float)) or float(position) <= 0:
            explicit_positions = {}
            break
        explicit_positions[int(user_id)] = float(position)
    if len(explicit_positions) == len(rows):
        sorted_rows = sorted(rows, key=lambda row: (float(row["position"]), int(row["user_id"])))
        positions: dict[int, float] = {}
        start = 0
        while start < len(sorted_rows):
            position = float(sorted_rows[start]["position"])
            end = start + 1
            while end < len(sorted_rows) and float(sorted_rows[end]["position"]) == position:
                end += 1
            average_position = (start + 1 + end) / 2
            for row in sorted_rows[start:end]:
                positions[int(row["user_id"])] = average_position
            start = end
        return positions

    sorted_rows = sorted(rows, key=lambda row: (rating_time_ms(row) or float("inf"), int(row.get("user_id") or 0)))
    positions: dict[int, float] = {}
    start = 0
    while start < len(sorted_rows):
        time_ms = rating_time_ms(sorted_rows[start])
        end = start + 1
        while end < len(sorted_rows) and rating_time_ms(sorted_rows[end]) == time_ms:
            end += 1
        average_position = (start + 1 + end) / 2
        for row in sorted_rows[start:end]:
            positions[int(row["user_id"])] = average_position
        start = end
    return positions


def _bound_rating_delta(old_rating: int, delta: int) -> int:
    # There is no per-race delta cap; only keep ratings inside the global scale.
    minimum_delta = int(MIN_RATING - old_rating)
    maximum_delta = int(MAX_RATING - old_rating)
    return max(minimum_delta, min(maximum_delta, int(delta)))


def _balance_rating_changes(changes: list[dict]) -> None:
    remainder = sum(int(change["delta"]) for change in changes)
    # ponytail: only correct rounding-sized drift; do not force winners down
    # when other drivers already sit at the minimum rating.
    if abs(remainder) <= len(changes):
        if remainder > 0:
            for change in sorted(changes, key=lambda item: item["delta"], reverse=True):
                reducible = max(0, int(change["delta"]))
                reduction = min(remainder, reducible)
                change["delta"] -= reduction
                remainder -= reduction
                if remainder == 0:
                    break
        elif remainder < 0:
            remainder = -remainder
            for change in sorted(changes, key=lambda item: item["delta"]):
                available = max(0, -int(change["delta"]))
                increase = min(remainder, available)
                change["delta"] += increase
                remainder -= increase
                if remainder == 0:
                    break
    for change in changes:
        change["new_rating"] = clamp_rating(change["old_rating"] + change["delta"])
        change["delta"] = change["new_rating"] - change["old_rating"]


def build_rating_changes(
    race_rows: list[dict],
    users: dict[int, User],
    game: str,
    rating_change_coefficient: float = 1.0,
) -> tuple[list[dict], float]:
    # Excluded pilots remain visible in results but never affect RER or the
    # strength of field used for the other participants.
    eligible_rows = [
        row
        for row in race_rows
        if (user := users.get(int(row.get("user_id") or 0))) is not None
        and not user.exclude_from_rer
        and rating_time_ms(row) is not None
    ]
    participant_count = len(eligible_rows)
    if participant_count < 2:
        return [], 0

    positions = rating_positions(eligible_rows)
    sof = sum(user_game_rating_state(users[int(row["user_id"])], game)[0] for row in eligible_rows) / participant_count
    changes: list[dict] = []
    for row in eligible_rows:
        user_id = int(row["user_id"])
        user = users[user_id]
        old_rating, race_count_before = user_game_rating_state(user, game)
        opponent_ratings = [
            user_game_rating_state(users[int(opponent_row["user_id"])], game)[0]
            for opponent_row in eligible_rows
            if int(opponent_row["user_id"]) != user_id
        ]
        place = place_rating_change(old_rating, positions[user_id], opponent_ratings, rating_change_coefficient)
        delta = _bound_rating_delta(old_rating, place["delta"])
        changes.append(
            {
                "user_id": user_id,
                "old_rating": old_rating,
                "new_rating": old_rating + delta,
                "delta": delta,
                "position": positions[user_id],
                "score": place["score"],
                "expected": place["expected"],
                "k": place["k"],
                "time_ms": rating_time_ms(row),
                "race_count_before": race_count_before,
                "race_count_after": race_count_before + 1,
            }
        )
    _balance_rating_changes(changes)
    return changes, sof


def place_rating_change(
    old_rating: float,
    position: float,
    opponent_ratings: list[float],
    rating_change_coefficient: float = 1.0,
) -> dict:
    """RER change of one entrant: a pilot with ``old_rating`` finishing at
    ``position`` against opponents rated ``opponent_ratings``. Solo races and
    crew races both rate a place with this one formula."""
    participant_count = len(opponent_ratings) + 1
    expected = 0.0
    for opponent_rating in opponent_ratings:
        expected += 1 / (1 + 10 ** ((opponent_rating - old_rating) / 400))
    opponents = participant_count - 1
    score = (participant_count - position) / opponents
    expected_score = expected / opponents
    field_factor = min(1.0, opponents / (RATING_FULL_FIELD_SIZE - 1))
    raw_delta = (
        (
            RATING_POSITION_WEIGHT * (score - 0.5)
            + RATING_EXPECTATION_WEIGHT * (score - expected_score)
        )
        * field_factor
        * RATING_DELTA_SCALE
        * max(0.01, float(rating_change_coefficient))
    )
    return {
        "delta": round(raw_delta),
        "raw_delta": raw_delta,
        "score": round(score, 4),
        "expected": round(expected_score, 4),
        "k": round(
            RATING_POSITION_WEIGHT
            * field_factor
            * RATING_DELTA_SCALE
            * max(0.01, float(rating_change_coefficient)),
            4,
        ),
    }


def crew_rating_source_rows(results: dict | list | None) -> list[dict]:
    return [row for row in result_rows(results) if is_crew_row(row) and not row.get("unrated_reason") and rating_time_ms(row) is not None]


def build_class_rating_changes(build, rows: list[dict], users: dict[int, User], game: str, coefficient: float) -> tuple[list[dict], float, list[dict]]:
    """The changes of ``build`` (solo or crew) for each class on its own, and
    the classes that were rated. Rows of a race without classes are one group."""
    changes: list[dict] = []
    classes: list[dict] = []
    first_sof = 0.0
    for class_id in dict.fromkeys(row.get("class_id") for row in rows):
        members = [row for row in rows if row.get("class_id") == class_id]
        class_changes, sof = build(members, users, game, coefficient)
        if not class_changes:
            continue
        first_sof = first_sof if changes else sof
        changes += class_changes
        classes.append(
            {
                "class_id": class_id,
                "class_name": members[0].get("class_name"),
                "sof": int(round(sof)),
                "participants": len({change.get("crew_id", change["user_id"]) for change in class_changes}),
            }
        )
    return changes, first_sof, classes


def add_class_ratings(results: dict | list | None, classes: list[dict]) -> dict | list | None:
    if not has_classes(results):
        return results
    rating = {**results["rating"], "classes": classes}
    if len({row.get("class_id") for row in result_rows(results) if row.get("position") is not None}) > 1:
        rating["sof"] = None
    return {**results, "rating": rating}


def build_crew_rating_changes(
    crew_rows: list[dict],
    users: dict[int, User],
    game: str,
    rating_change_coefficient: float = 1.0,
) -> tuple[list[dict], float]:
    """RER changes of a crew race, one per driver.

    The crews are the entrants: places and the field size are counted in
    crews. A crew is rated as the average of its drivers weighted by how much
    each drove. Every driver's change is the change a solo pilot with the
    driver's own rating would get for the crew's place against the other
    crews, times the driver's share (see ``driver_shares``): a driver who drove
    their fair part gets it in full.
    """
    entrants: list[dict] = []
    for row in crew_rows:
        shares = driver_shares(row)
        drivers = []
        for driver in crew_row_drivers(row):
            user = users.get(int(driver["user_id"]))
            share = shares.get(int(driver["user_id"]), 0.0)
            if user is None or user.exclude_from_rer or share <= 0:
                continue
            drivers.append((user, share))
        if not drivers:
            continue
        weight = sum(share for _, share in drivers)
        crew_rating = sum(user_game_rating_state(user, game)[0] * share for user, share in drivers) / weight
        entrants.append({"row": row, "crew_id": int(row["crew_id"]), "drivers": drivers, "rating": crew_rating})
    if len(entrants) < 2:
        return [], 0

    # rating_positions reads places by "user_id": key the crews by their id.
    positions = rating_positions([{**entrant["row"], "user_id": entrant["crew_id"]} for entrant in entrants])
    sof = sum(entrant["rating"] for entrant in entrants) / len(entrants)
    changes: list[dict] = []
    for entrant in entrants:
        opponent_ratings = [other["rating"] for other in entrants if other is not entrant]
        position = positions[entrant["crew_id"]]
        for user, share in entrant["drivers"]:
            old_rating, race_count_before = user_game_rating_state(user, game)
            place = place_rating_change(old_rating, position, opponent_ratings, rating_change_coefficient)
            delta = _bound_rating_delta(old_rating, round(place["raw_delta"] * share) if share < 1 else place["delta"])
            changes.append(
                {
                    "user_id": user.id,
                    "crew_id": entrant["crew_id"],
                    "old_rating": old_rating,
                    "new_rating": clamp_rating(old_rating + delta),
                    "delta": clamp_rating(old_rating + delta) - old_rating,
                    "full_delta": place["delta"],
                    "share": round(share, 4),
                    "position": position,
                    "score": place["score"],
                    "expected": place["expected"],
                    "k": place["k"],
                    "time_ms": rating_time_ms(entrant["row"]),
                    "race_count_before": race_count_before,
                    "race_count_after": race_count_before + 1,
                }
            )
    return changes, sof


def annotate_crew_rating_rows(results: dict | list | None, changes: list[dict], sof: float, game: str) -> dict | list | None:
    changes_by_user = {int(change["user_id"]): change for change in changes}
    annotated_rows: list[dict] = []
    for row in result_rows(results):
        if not is_crew_row(row):
            annotated_rows.append(row)
            continue
        drivers = []
        for driver in row.get("drivers") or []:
            updated = {key: value for key, value in driver.items() if key not in CREW_DRIVER_RATING_KEYS} if isinstance(driver, dict) else driver
            change = changes_by_user.get(int(driver["user_id"])) if isinstance(driver, dict) and driver.get("user_id") is not None else None
            if change:
                updated.update(
                    {
                        "rating_old": change["old_rating"],
                        "rating_new": change["new_rating"],
                        "rating_delta": change["delta"],
                        "rating_expected": change["expected"],
                        "rating_score": change["score"],
                        "rating_k": change["k"],
                        "rating_share": change["share"],
                        "rating_full_delta": change["full_delta"],
                    }
                )
            drivers.append(updated)
        annotated_rows.append({**row, "drivers": drivers})
    updated_results = update_result_rows(results, annotated_rows)
    if isinstance(updated_results, dict):
        updated_results["rating"] = {
            "system": "RER",
            "game": game,
            "sof": int(round(sof)),
            "participants": len({change["crew_id"] for change in changes}),
            "changes": changes,
        }
    return updated_results


def annotate_rating_rows(results: dict | list | None, changes: list[dict], sof: float, game: str) -> dict | list | None:
    rows = result_rows(results)
    if not rows:
        return results
    changes_by_user = {int(change["user_id"]): change for change in changes}
    annotated_rows: list[dict] = []
    for row in rows:
        updated = dict(row)
        user_id = updated.get("user_id")
        change = changes_by_user.get(int(user_id)) if user_id is not None else None
        if change:
            updated["rating_old"] = change["old_rating"]
            updated["rating_new"] = change["new_rating"]
            updated["rating_delta"] = change["delta"]
            updated["rating_expected"] = change["expected"]
            updated["rating_score"] = change["score"]
            updated["rating_k"] = change["k"]
        else:
            for key in RATING_ROW_KEYS:
                updated.pop(key, None)
        annotated_rows.append(updated)
    updated_results = update_result_rows(results, annotated_rows)
    if isinstance(updated_results, dict):
        updated_results["rating"] = {
            "system": "RER",
            "game": game,
            "sof": int(round(sof)),
            "participants": len(changes),
            "changes": changes,
        }
    return updated_results


def clear_rating_annotations(results: dict | list | None) -> dict | list | None:
    rows = result_rows(results)
    if rows:
        clean_rows: list[dict] = []
        for row in rows:
            updated = dict(row)
            for key in RATING_ROW_KEYS:
                updated.pop(key, None)
            if is_crew_row(updated):
                updated["drivers"] = [
                    {key: value for key, value in driver.items() if key not in CREW_DRIVER_RATING_KEYS} if isinstance(driver, dict) else driver
                    for driver in updated["drivers"]
                ]
            clean_rows.append(updated)
        updated_results = update_result_rows(results, clean_rows)
    elif isinstance(results, dict):
        updated_results = dict(results)
    else:
        updated_results = results
    if isinstance(updated_results, dict):
        updated_results.pop("rating", None)
    return updated_results


async def restore_race_rating(session: AsyncSession, race: Race) -> None:
    if not race.rating_applied or not isinstance(race.results, dict):
        return
    rating_meta = race.results.get("rating", {})
    game = rating_game(rating_meta.get("game") if isinstance(rating_meta, dict) else race.game)
    changes = rating_meta.get("changes", []) if isinstance(rating_meta, dict) else []
    if not isinstance(changes, list) or not changes:
        race.rating_applied = False
        return
    user_ids = [int(change["user_id"]) for change in changes if change.get("user_id") is not None]
    users = {user.id: user for user in (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()} if user_ids else {}
    for change in changes:
        user = users.get(int(change.get("user_id") or 0))
        if user is None:
            continue
        set_user_game_rating(user, game, float(change.get("old_rating", DEFAULT_RATING)), int(change.get("race_count_before", 0)))
    race.results = clear_rating_annotations(race.results)
    race.rating_applied = False


async def get_rating_change_coefficient(session: AsyncSession) -> float:
    setting = await session.get(AppSetting, SYSTEM_SETTINGS_KEY)
    value = setting.value if setting is not None and isinstance(setting.value, dict) else {}
    try:
        return max(
            0.01,
            min(
                10.0,
                float(
                    value.get(
                        "rating_change_coefficient",
                        value.get("sr_change_coefficient", DEFAULT_RATING_CHANGE_COEFFICIENT),
                    )
                ),
            ),
        )
    except (TypeError, ValueError):
        return DEFAULT_RATING_CHANGE_COEFFICIENT


async def apply_race_rating(
    session: AsyncSession,
    race: Race,
    rating_change_coefficient: float | None = None,
) -> None:
    await restore_race_rating(session, race)
    if not race.is_official:
        return
    game = rating_game(race.game)
    crew_rows = crew_rating_source_rows(race.results)
    if crew_rows:
        await apply_crew_race_rating(session, race, crew_rows, game, rating_change_coefficient)
        return
    rows = rating_source_rows(race.results)
    user_ids = [int(row["user_id"]) for row in rows if row.get("user_id") is not None]
    if len(user_ids) < 2:
        return
    users = {user.id: user for user in (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()}
    coefficient = rating_change_coefficient if rating_change_coefficient is not None else await get_rating_change_coefficient(session)
    changes, sof, classes = build_class_rating_changes(build_rating_changes, rows, users, game, coefficient)
    if not changes:
        return
    for change in changes:
        user = users.get(int(change["user_id"]))
        if user is None:
            continue
        set_user_game_rating(user, game, change["new_rating"], int(change["race_count_after"]))
    race.results = add_class_ratings(annotate_rating_rows(race.results, changes, sof, game), classes)
    race.rating_applied = True


async def apply_crew_race_rating(
    session: AsyncSession,
    race: Race,
    crew_rows: list[dict],
    game: str,
    rating_change_coefficient: float | None = None,
) -> None:
    user_ids = {int(driver["user_id"]) for row in crew_rows for driver in crew_row_drivers(row)}
    if not user_ids:
        return
    users = {user.id: user for user in (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()}
    coefficient = rating_change_coefficient if rating_change_coefficient is not None else await get_rating_change_coefficient(session)
    changes, sof, classes = build_class_rating_changes(build_crew_rating_changes, crew_rows, users, game, coefficient)
    if not changes:
        return
    for change in changes:
        user = users.get(int(change["user_id"]))
        if user is None:
            continue
        set_user_game_rating(user, game, change["new_rating"], int(change["race_count_after"]))
    race.results = add_class_ratings(annotate_crew_rating_rows(race.results, changes, sof, game), classes)
    race.rating_applied = True


async def recalculate_all_ratings(session: AsyncSession) -> None:
    await recalculate_all_sr(session)
    users = list((await session.scalars(select(User))).all())
    for user in users:
        if user.exclude_from_rer:
            continue
        reset_ratings_for_recalculation(user)
    # Excluded pilots keep their rating as it is: replaying a change on top of it would add it again.
    pending = pending_manual_adjustments([user for user in users if not user.exclude_from_rer], RACE_GAMES)

    races = list(
        (
            await session.scalars(
                select(Race)
                .where(Race.status == RaceStatus.finished, Race.results.is_not(None))
                .order_by(Race.datetime_start.asc(), Race.id.asc())
            )
        ).all()
    )
    rating_change_coefficient = await get_rating_change_coefficient(session)
    for race in races:
        apply_manual_adjustments(pending, before=race.datetime_start)
        race.results = clear_rating_annotations(race.results)
        race.rating_applied = False
        await recalculate_race_results(session, race)
        await apply_race_rating(session, race, rating_change_coefficient)
    apply_manual_adjustments(pending)


def recalculate_results(results: dict | list | None, penalties: list[Penalty]) -> dict | list | None:
    if results is None:
        return None

    active_time_penalties: dict[int, float] = {}
    active_sr_penalties: dict[int, float] = {}
    disqualified_ids: set[int] = set()
    for penalty in penalties:
        if penalty.status not in APPLIED_PENALTY_STATUSES:
            continue
        target_id = penalty.target_id
        time_value = penalty_time_ms(penalty)
        sr_value = penalty_sr_value(penalty)
        if penalty.penalty_type == PenaltyType.dq:
            disqualified_ids.add(target_id)
        if time_value > 0:
            active_time_penalties[target_id] = active_time_penalties.get(target_id, 0) + time_value
        if sr_value > 0:
            active_sr_penalties[target_id] = active_sr_penalties.get(target_id, 0) + sr_value

    def apply_to_row(row: dict) -> dict:
        if is_crew_row(row):
            # A penalty to any driver of a crew costs the crew's car its time or its result.
            penalized_ids = [int(driver["user_id"]) for driver in crew_row_drivers(row)]
        elif row.get("user_id") is not None:
            penalized_ids = [int(row["user_id"])]
        else:
            return row
        updated = dict(row)
        base_ms = updated.get("finish_ms")
        time_penalty = sum(active_time_penalties.get(user_id, 0) for user_id in penalized_ids)
        sr_penalty = sum(active_sr_penalties.get(user_id, 0) for user_id in penalized_ids)
        updated["time_penalty_ms"] = time_penalty
        updated["sr_penalty"] = sr_penalty
        # Apart from the file's own "disqualified", so that a canceled penalty leaves no trace.
        updated.pop("steward_dq", None)
        if disqualified_ids.intersection(penalized_ids):
            updated["steward_dq"] = True
        if isinstance(base_ms, (int, float)):
            updated["adjusted_finish_ms"] = base_ms + time_penalty
        return updated

    if isinstance(results, list):
        rows = [apply_to_row(item) if isinstance(item, dict) else item for item in results]
        return recalculate_positions(rows) if all(isinstance(item, dict) for item in rows) else rows
    if isinstance(results, dict) and isinstance(results.get("rows"), list):
        updated = dict(results)
        rows = [apply_to_row(item) if isinstance(item, dict) else item for item in results["rows"]]
        updated["rows"] = recalculate_positions(rows, has_classes(results)) if all(isinstance(item, dict) for item in rows) else rows
        return updated
    return results


async def recalculate_race_results(session: AsyncSession, race: Race) -> None:
    penalties = list((await session.scalars(select(Penalty).where(Penalty.race_id == race.id))).all())
    race.results = recalculate_results(race.results, penalties)


async def get_sr_per_race(session: AsyncSession) -> float:
    setting = await session.get(AppSetting, SYSTEM_SETTINGS_KEY)
    value = setting.value if setting is not None and isinstance(setting.value, dict) else {}
    try:
        return max(0.0, min(100.0, float(value.get("sr_per_race", value.get("sr_finish_bonus", SR_FINISH_BONUS)))))
    except (TypeError, ValueError):
        return SR_FINISH_BONUS


async def recalculate_all_sr(session: AsyncSession) -> None:
    """Rebuild SR from the configured per-race amount and finished results."""
    users = list((await session.scalars(select(User))).all())
    for user in users:
        user.sr = DEFAULT_SR
    pending = pending_manual_adjustments(users, (SR_TARGET,))

    penalties = list((await session.scalars(select(Penalty))).all())
    for penalty in penalties:
        penalty.is_applied = False
        penalty.sr_applied_value = 0

    races = list(
        (
            await session.scalars(
                select(Race)
                .where(Race.status == RaceStatus.finished, Race.results.is_not(None))
                .order_by(Race.datetime_start.asc(), Race.id.asc())
            )
        ).all()
    )
    for race in races:
        apply_manual_adjustments(pending, before=race.datetime_start)
        race.results = set_sr_bonus_meta(race.results, None)
        await recalculate_race_results(session, race)
        await apply_sr_penalties(session, race)
    apply_manual_adjustments(pending)


async def restore_race_sr_bonus(session: AsyncSession, race: Race) -> None:
    meta = sr_bonus_meta(race.results)
    changes = meta.get("changes", []) if meta else []
    if not isinstance(changes, list) or not changes:
        race.results = set_sr_bonus_meta(race.results, None)
        return
    user_ids = [int(change["user_id"]) for change in changes if change.get("user_id") is not None]
    users = {user.id: user for user in (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()} if user_ids else {}
    for change in changes:
        user = users.get(int(change.get("user_id") or 0))
        if user is None:
            continue
        applied_value = float(change.get("applied_value") or 0)
        user.sr = clamp_sr(float(user.sr or 0) - applied_value)
    race.results = set_sr_bonus_meta(race.results, None)


async def award_race_sr_bonus(session: AsyncSession, race: Race) -> None:
    if race.status != RaceStatus.finished or race.results is None:
        return
    user_ids = sr_bonus_user_ids(race.results)
    if not user_ids:
        race.results = set_sr_bonus_meta(race.results, None)
        return
    users = {user.id: user for user in (await session.scalars(select(User).where(User.id.in_(user_ids)))).all()}
    bonus_value = await get_sr_per_race(session)
    changes: list[dict] = []
    for user_id in user_ids:
        user = users.get(user_id)
        if user is None:
            continue
        old_sr = clamp_sr(float(user.sr or 0))
        applied_value = min(bonus_value, max(0, MAX_SR - old_sr))
        new_sr = clamp_sr(old_sr + applied_value)
        user.sr = new_sr
        changes.append(
            {
                "user_id": user_id,
                "old_sr": old_sr,
                "new_sr": new_sr,
                "bonus_value": round(bonus_value, 3),
                "applied_value": round(applied_value, 3),
            }
        )
    race.results = set_sr_bonus_meta(
        race.results,
        {
            "system": "SR",
            "bonus_value": round(bonus_value, 3),
            "participants": len(changes),
            "changes": changes,
        },
    )


async def apply_race_sr_bonus(session: AsyncSession, race: Race) -> None:
    await restore_race_sr_bonus(session, race)
    await award_race_sr_bonus(session, race)


async def apply_sr_penalty(session: AsyncSession, penalty: Penalty) -> None:
    if penalty.status not in APPLIED_PENALTY_STATUSES or penalty.is_applied:
        return
    penalty_value = penalty_sr_value(penalty)
    if penalty_value <= 0:
        return
    target = await session.get(User, penalty.target_id)
    if target is None:
        return
    current_sr = float(target.sr)
    applied_value = min(penalty_value, max(0, current_sr - MIN_SR))
    target.sr = clamp_sr(current_sr - applied_value)
    penalty.sr_applied_value = applied_value
    penalty.is_applied = True


async def apply_sr_penalties(session: AsyncSession, race: Race) -> None:
    await restore_race_sr_bonus(session, race)
    penalties = (
        await session.scalars(
            select(Penalty).where(
                Penalty.race_id == race.id,
                Penalty.sr_penalty_value > 0,
                Penalty.status.in_(APPLIED_PENALTY_STATUSES),
                Penalty.is_applied.is_(False),
            )
        )
    ).all()
    for penalty in penalties:
        await apply_sr_penalty(session, penalty)
    await award_race_sr_bonus(session, race)


async def restore_sr_penalty(session: AsyncSession, penalty: Penalty) -> None:
    if not penalty.is_applied:
        return
    target = await session.get(User, penalty.target_id)
    if target is not None:
        applied_value = float(penalty.sr_applied_value or 0)
        target.sr = clamp_sr(float(target.sr) + applied_value)
    penalty.sr_applied_value = 0
    penalty.is_applied = False
