# iRacing: контракт API

Описывает, что бэкенд отдаёт и принимает для iRacing. Все пути ниже начинаются с `/api`.
Имена и ID в примерах вымышленные.

## 1. Ошибки

Новые ошибки приходят с машинным кодом рядом с `detail`:

```json
{
  "detail": "iRacing Customer ID is not linked",
  "code": "iracing_id_required",
  "params": { "missing_user_ids": [12], "pending_user_ids": [] }
}
```

- `detail`: английская строка, как у остальных ошибок. Старый фронт покажет её как есть.
- `code`: по нему фронт выбирает перевод.
- `params`: данные для текста, всегда объект (может быть пустым).

Ошибки проверки полей (422) остаются обычными ошибками FastAPI: `detail` это массив.

## 2. iRacing ID в профиле

### Поля

| Где | Поле | Кто видит |
|---|---|---|
| `GET /auth/me`, `PATCH /users/me`, `GET /users/admin`, ответ входа | `iracing_id: string \| null` | владелец, админ |
| там же | `pending_profile_changes.iracing_id: string \| null` | владелец, админ |
| `GET /users/moderation/pending` | `iracing_id` (действующий) и `pending_profile_changes.iracing_id` (заявка) | модерация |
| там же | `iracing_id_taken: boolean`: номер из заявки уже подтверждён у другого пилота, одобрение вернёт 409 | модерация |

В публичных ответах (`/users/pilots`, `/users/{id}`, участники гонок, результаты) поля нет.

### Как узнать, может ли пилот записаться

| `iracing_id` | `pending_profile_changes.iracing_id` | Состояние |
|---|---|---|
| есть | любое | записаться можно, в том числе пока новая заявка ждёт модерации |
| `null` | строка | «заявка на модерации», записаться нельзя |
| `null` | нет ключа | «ID не указан», записаться нельзя |

### `PATCH /users/me` (3/мин)

```json
{ "iracing_id": "123456" }
```

- Строка из 1-12 цифр, без ведущего нуля.
- `null` или `""`: удалить ID. Если подтверждённого ID нет, это отзывает заявку сразу, без модерации.
- Для админа значение применяется сразу, для остальных попадает в `pending_profile_changes`.
- Заявки теперь **объединяются**: правка ника не стирает заявку на ID и наоборот. Поле, возвращённое к текущему значению, из заявки уходит. Если в заявке ничего не осталось, `pending_profile_changes` становится `null`.

Ответ (фрагмент):

```json
{
  "id": 12,
  "iracing_id": null,
  "pending_profile_changes": { "nickname": "Newname", "iracing_id": "123456" }
}
```

Удаление подтверждённого ID выглядит в заявке как `"iracing_id": null` (ключ есть, значение `null`).

Ошибка: 409 `iracing_id_taken`, если ID подтверждён у другого пилота или ждёт модерации в чужой заявке.

### Модерация

`POST /users/{id}/approve` и `POST /users/{id}/reject` работают как раньше и решают **всю** заявку целиком.
При одобрении ID проверяется ещё раз: 409 `iracing_id_taken`, заявка остаётся в очереди.

Элемент `GET /users/moderation/pending` (фрагмент):

```json
{
  "id": 12,
  "nickname": "Oldname",
  "iracing_id": "111111",
  "iracing_id_taken": false,
  "pending_profile_changes": { "iracing_id": "123456" }
}
```

### Админ: `PATCH /users/{id}` (60/мин)

Принимает `iracing_id` (строка или `null`) от любого админа, применяет сразу. 409 `iracing_id_taken` при занятом ID.
Правка других полей заявку пилота на ID не стирает.

## 3. Запись на гонку

Проверка действует для отдельных гонок с `game == "iRacing"`. На чемпионаты и их этапы она **не** распространяется.

| Эндпоинт | Кого проверяет |
|---|---|
| `POST /races/{id}/register` | самого пилота |
| `POST /races/{id}/registrations/{user_id}` | записываемого пилота |
| `POST /races/{id}/crews` | создателя и всех приглашённых |
| `POST /crews/{id}/invitations` | приглашённого |
| `POST /crew-members/{id}/accept` | самого пилота |
| `POST /races/{id}/crews/manual` | всех членов экипажа |
| `POST /crews/{id}/staff/members` | добавляемого |

Ошибки, 403:

| `code` | Когда |
|---|---|
| `iracing_id_required` | хотя бы у одного пилота ID не указан |
| `iracing_id_pending` | у всех, кому не хватает ID, заявка на модерации |

`params`: `{"missing_user_ids": [..], "pending_user_ids": [..]}`. Записи, сделанные раньше, не удаляются.

## 4. Импорт результатов

Права: модератор и выше (как у остальных загрузок). Формат запроса: `multipart/form-data`.

| Эндпоинт | Лимит | Что делает |
|---|---|---|
| `POST /races/{id}/results/iracing/preview` | 20/мин | ничего не пишет, отдаёт предпросмотр |
| `POST /races/{id}/results/iracing` | 10/мин | применяет, отдаёт гонку как `GET /races/{id}` |

Поля формы:

- `file`: JSON-файл iRacing, до 10 МБ. Не больше 50 сессий, 500 машин, 2000 пилотов и 10 000 кругов, иначе 400 `iracing_invalid_field`.
- `links`: необязательная строка с JSON, ручные связи. Предпросмотр принимает их тоже, чтобы показать таблицу с учётом правок.

```json
{
  "pilots": [{ "cust_id": 123456, "user_id": 12 }, { "cust_id": 654321, "user_id": 16, "race_only": true }],
  "crews": [{ "row_id": -5001, "crew_id": 7 }, { "row_id": -5002, "crew_id": null }]
}
```

- `pilots`: связать пилота из файла с аккаунтом. При применении ID **сохраняется в аккаунт** как подтверждённый.
- `pilots[].race_only`: `true` связывает **только на эту гонку**, по умолчанию `false`. Номер и заявка в профиле не меняются, поэтому другой номер у пилота не мешает (`iracing_link_conflict` не бывает), рейтинг начисляется как обычно. Связь не запоминается: при повторной загрузке файла её надо передать снова, иначе гонщик останется без профиля.
- `crews`: только для экипажных гонок. `crew_id: null` означает «это не экипаж сайта».

Применение заново разбирает файл. Повторная загрузка заменяет прошлые результаты, штрафы гонки сохраняются.

### Ответ предпросмотра

```json
{
  "subsession_id": 70000001,
  "track": "Sebring International Raceway",
  "track_config": "International",
  "start_time": "2026-11-28T09:00:00Z",
  "duration_ms": 10873245,
  "is_crew_event": true,
  "classes": [{ "class_id": 2708, "class_name": "GT3 Class", "cars": 2 }],
  "rows": [
    {
      "row_id": -5001,
      "name": "Example Racing",
      "car_model": "Porsche 911 GT3 R (992)",
      "class_id": 2708,
      "class_name": "GT3 Class",
      "position": 1,
      "overall_position": 1,
      "lap_count": 88,
      "finish_ms": 10873245,
      "best_lap_ms": 120198,
      "reason_out": "Running",
      "disqualified": false,
      "unrated_reason": null,
      "crew": { "id": 7, "name": "Example crew" },
      "crew_match": "auto",
      "drivers": [
        {
          "cust_id": 123456,
          "name": "Test Pilot",
          "laps": 60,
          "best_lap_ms": 120198,
          "match": "iracing_id",
          "registered": true,
          "unrated_reason": null,
          "user": { "id": 12, "login": "test", "nickname": "Test", "first_name": "Test", "last_name": "Pilot", "pilot_number": 7 }
        }
      ]
    }
  ],
  "missing": [{ "user_id": 15, "crew_id": null, "name": "Absent Pilot" }],
  "pilot_candidates": [{ "user_id": 16, "name": "Old Entry", "crew_id": null, "iracing_id": "777777" }],
  "crew_candidates": [{ "crew_id": 7, "name": "Example crew" }],
  "warnings": [{ "code": "track_mismatch", "params": { "file_track": "Sebring International Raceway", "race_track": "Monza" } }]
}
```

- `row_id`: строка файла. Для командного файла это `team_id` iRacing (бывает отрицательным), для одиночного `cust_id`.
- `drivers[].user`: `null`, если аккаунт не найден. Кроме полей из примера есть остальные поля краткой карточки пилота.
- `drivers[].match`: `"iracing_id"`, `"manual"` или `null`.
- `crew_match`: `"auto"`, `"manual"` или `null`.
- `pilot_candidates`: с кем можно связать вручную (записан на гонку, в файле не найден). `iracing_id`: номер из профиля, а если его нет, из заявки, иначе `null`. Если он есть и не равен `cust_id` гонщика, связать можно только с `race_only: true`.
- `crew_candidates`: все экипажи гонки, в личной гонке пусто.
- `missing`: записаны, но в файле их нет. В личной гонке заполнен `user_id`, в экипажной `crew_id`.
- `position` и `finish_ms` в предпросмотре без учёта штрафов сайта.

### Предупреждения (применить можно)

| `code` | `params` |
|---|---|
| `driver_not_linked` | `row_id`, `cust_id`, `name` |
| `driver_not_registered` | `row_id`, `cust_id`, `user_id` |
| `track_mismatch` | `file_track`, `race_track` |
| `duration_mismatch` | `file_minutes`, `race_minutes` (только если на сайте заданы начало и конец гонки) |
| `subsession_already_loaded` | `race_id`, `race_name` |
| `crew_conflict` | `row_id`, `crew_ids`: в одной машине пилоты разных экипажей |
| `crew_in_two_cars` | `crew_id`, `row_ids`: экипаж достался машине, где его пилотов больше |

### Ошибки импорта

| HTTP | `code` | `params` |
|---|---|---|
| 400 | `iracing_wrong_game` | |
| 400 | `iracing_championship_not_supported` | |
| 400 | `iracing_team_event_not_supported` | |
| 413 | `iracing_file_too_large` | `max_mb` |
| 400 | `iracing_invalid_json` | |
| 400 | `iracing_wrong_type` | файл не `event_result` |
| 400 | `iracing_invalid_field` | `field`: путь, например `data.session_results[2].results[0].laps_complete` |
| 400 | `iracing_no_race_session` | |
| 400 | `iracing_multiple_races` | `count` |
| 400 | `iracing_duplicate_driver` | `cust_id` |
| 400 | `iracing_team_file_in_solo_race` | `row_ids`: машины, где ехали двое и больше |
| 400 | `iracing_invalid_links` | |
| 400 | `iracing_link_unknown_driver` | `cust_id` |
| 400 | `iracing_link_not_registered` | `user_id` |
| 409 | `iracing_link_conflict` | `cust_id`, `user_id`, `iracing_id`: у аккаунта уже другой ID (или другая заявка). Связать на одну гонку: `race_only: true` |
| 409 | `iracing_pilot_twice` | `cust_id`, `user_id`, `iracing_id`: связь с `race_only`, но пилот уже есть в файле под своим номером |
| 409 | `iracing_id_taken` | `iracing_id`: номер подтверждён у другого пилота. Без `race_only` ещё и если он в чужой заявке |
| 400 | `iracing_link_unknown_car` | `row_id` |
| 400 | `iracing_link_unknown_crew` | `crew_id` |
| 409 | `iracing_crew_twice` | `crew_id` |

## 5. Результаты

`results.format`: `"iracing"` или `"iracing_crew"`.

```json
{
  "format": "iracing",
  "track": "Sebring",
  "qualification_enabled": true,
  "iracing": { "subsession_id": 70000001, "license_category": "Sports Car" },
  "classes": [{ "class_id": 2708, "class_name": "GT3 Class" }],
  "rows": [
    {
      "source": "iracing",
      "user_id": 12,
      "driver_name": "Test Pilot",
      "car_model": "Porsche 911 GT3 R (992)",
      "class_id": 2708,
      "class_name": "GT3 Class",
      "position": 2,
      "class_position": 2,
      "overall_position": 9,
      "lap_count": 87,
      "laps_down": 1,
      "gap_ms": null,
      "finish_ms": 10873347,
      "adjusted_finish_ms": 10878347,
      "time_estimated": true,
      "best_lap_ms": 120860,
      "qualification_position": 3,
      "qualification_best_lap_ms": 120317
    }
  ],
  "rating": {
    "system": "RER", "game": "iRacing", "sof": 1050, "participants": 12, "changes": [],
    "classes": [{ "class_id": 2708, "class_name": "GT3 Class", "sof": 1050, "participants": 12 }]
  }
}
```

### Новые поля строки

| Поле | Смысл |
|---|---|
| `position` | место **в классе**, с учётом штрафов. У `missing` пусто |
| `class_position` | то же, что `position` |
| `overall_position` | место в общем зачёте из файла iRacing, штрафы сайта его не меняют |
| `class_id`, `class_name` | класс. У `missing` `null` |
| `time_estimated` | `true`: `finish_ms` посчитан по среднему кругу. Показывать как примерное |
| `gap_ms` | отставание от лидера класса, если круги равны, иначе `null` |
| `laps_down` | отставание от лидера класса в кругах, `0` на круге лидера. `null` у DQ, без кругов и `missing` |
| `disqualified` | `true` у DQ, иначе ключа нет. `finish_ms` пустой |
| `unrated_reason` | почему строка не идёт в рейтинг. Ключа нет, если строка учтена |
| `status` | `"missing"`: записан, но в файле его нет |

Строки идут по классам: сначала класс, чья машина выше всех, внутри по `position`. Если класс один, вид как у обычной гонки.
В самом низу класса стоят машины без кругов, затем DQ. `missing` всегда последние.

### `unrated_reason`

| Код | Где | Смысл |
|---|---|---|
| `not_linked` | строка, `drivers[]` | пилот не привязан к аккаунту |
| `not_registered` | строка, `drivers[]` | аккаунт есть, но на гонку (в экипаж) не записан |
| `no_laps` | строка | у машины 0 кругов |
| `no_crew` | строка экипажной гонки | машина не сопоставлена с экипажем сайта |

Неучтённые строки занимают место в таблице, но не дают рейтинг, SR, медали и не попадают в фанатское голосование.

### Экипажи

Строка это машина: `crew_id`, `crew_name` и `drivers[]` с `user_id`, `driver_name`, `laps`, `best_lap_ms`, `qualification_best_lap_ms` и, если нужно, `unrated_reason`. У машины без экипажа сайта `crew_id: null`.

### Рейтинг

Если рейтинг не менялся (гонка неофициальная или нет класса хотя бы с двумя учтёнными участниками), ключа `results.rating` нет, как и у остальных игр. Если он есть, у импорта iRacing в нём есть `rating.classes`. Если классов несколько, `rating.sof` равен `null`: SoF смотреть по классам. Класс с одним участником рейтинг не меняет и в `rating.classes` не попадает.

### Последние заезды в профиле

В `recent_results[]` из `GET /users/{id}/analytics` есть `class_name` (строка или `null`; заполнен у импорта iRacing и у [мультикласса AC](ac-multiclass-api.md)) и `is_multiclass` (`true`, если в гонке больше одного класса). `position` там это место в классе.

### iRating и лицензия в профиле

`GET /users/{id}/analytics` отдаёт ключ `iracing`. Он `null`, если учтённых гонок iRacing с этими данными нет.

```json
{
  "irating": 2450,
  "license_class": "A",
  "safety_rating": 3.41,
  "license_category": "Sports Car",
  "recorded_at": "2026-12-20T18:00:00Z",
  "history": [{ "race_id": 7, "race_name": "Example", "recorded_at": "2026-12-20T18:00:00Z", "irating": 2450, "license_category": "Sports Car" }]
}
```

- Значения из файла, на момент после гонки, у каждого пилота экипажа свои. Верхние поля из последней гонки, где есть хоть что-то из них. Дата это начало гонки на сайте.
- `irating`: `int` или `null`. `license_class`: `"R"`, `"D"`, `"C"`, `"B"`, `"A"`, `"P"` или `null`; `safety_rating` пуст только вместе с ним. `license_category`: строка или `null`.
- `history`: от старых к новым, последние 30 гонок, без записей с пустым `irating`. У iRacing свой iRating в каждой категории, поэтому категория есть и у каждой записи: гонки разных категорий не стоит соединять одной линией.
- Гонки с `unrated_reason` не учитываются. Связь с `race_only` не учитывается тоже: в файле рейтинг другого номера.
- Гонки, загруженные до появления этого ключа, данных не имеют: файл на сайте не хранится, его надо загрузить ещё раз.

Те же `irating`, `license_class` и `safety_rating` лежат в `results` гонки: в `iracing` строки личной гонки или `drivers[]` экипажа (ключа нет, если нет данных или аккаунта). Категория лежит в `results.iracing.license_category`.

## 6. Штрафы

`POST /penalties` для гонки iRacing принимает **время или DQ**, без SR:

```json
{ "race_id": 5, "target_id": 12, "penalty_type": "time", "penalty_value": 5000, "time_penalty_ms": 5000, "description": "Cut track" }
```

- DQ: `"penalty_type": "dq", "penalty_value": 0`. Работает во всех играх, вне iRacing к нему можно добавить `sr_penalty_value`. В строке результата появляется `steward_dq: true` (иначе ключа нет): последнее место, без медали и очков чемпионата, RER как за последнее место. После отмены штрафа всё возвращается. `disqualified` остаётся отметкой из файла.
- `sr_penalty_value` не передавать или передать `0`.
- Иначе 400 `iracing_time_penalty_only`.
- Для остальных игр, кроме DQ, всё как раньше: нужны и время, и SR, тип всегда `combined`.
- В ответах `penalty_type: "time"`, `sr_penalty_value: 0`.
- Штраф двигает пилота только среди тех, у кого столько же кругов. В экипаже он ложится на машину.

## 7. Что не изменилось

Ручной ввод (`/results`, `/results/manual`, `/results/crews/manual`) для iRacing работает как раньше. У таких результатов новых полей из раздела 5 нет.
