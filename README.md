# Сервис учёта театрального реквизита (TheaterProps)

Приложение для учёта, выдачи, бронирования и инвентаризации
театрального реквизита. Консольная версия (ПР3) дополнена
веб-интерфейсом на Django (ПР5), переведена на систему
шаблонов Django (ПР6), получила слой реляционного хранения
данных SQLite (ПР7) и переведена на Django ORM (ПР9):
сущности описаны моделями, структура базы управляется
миграциями, представления получают данные через ORM.
Доменные классы ПР3 и SQL-слой ПР7 сохранены как
предыдущие реализации предметной области.

## Назначение

Информационная система предназначена для автоматизации учёта,
контроля перемещений и инвентаризации театрального реквизита,
бутафории, костюмов и декораций. Проект решает проблему хаоса
на складах, исключает утерю ценных предметов и оптимизирует
процесс подготовки к спектаклям и репетициям.

## Целевая аудитория

* **Заведующие постановочной частью (завпосты)** — контроль
  готовности материальной базы к спектаклям.
* **Заведующие складами и реквизиторы** — оперативный учёт,
  выдача и приёмка предметов.
* **Режиссёры и помощники режиссёров** — поиск и бронирование
  предметов под конкретные постановки.
* **Администрация театра** — инвентаризация и контроль
  имуществом.

## Классы предметной области

Сущности реализованы классами пакета `models`; импорт —
из пакета: `from models import Prop, Location, ...`

| Класс | Атрибуты | Методы |
|---|---|---|
| **Prop** — предмет | id, inventory_number, name, category, condition, status, location (ссылка на Location), created_at | `mark_issued()`, `mark_returned()`, `mark_lost()`, `mark_in_repair()`, `mark_repaired()`, `write_off()`, `is_bookable()`, `needs_repair()`, `matches()`, `from_data()`, `to_data()`, `__str__()` |
| **Location** — локация | id, name | `from_data()`, `to_data()`, `__str__()` |
| **Employee** — сотрудник | id, full_name, position | `from_data()`, `to_data()`, `__str__()` |
| **Production** — постановка | id, title, director, premiere_date | `from_data()`, `to_data()`, `__str__()` |
| **Movement** — запись журнала | id, prop, movement_type, location, employee, purpose, moved_at | `from_data()`, `to_data()`, `__str__()` |
| **Reservation** — бронирование | id, prop, date, production, reserved_at, is_cancelled, reserved_by (сотрудник, оформивший бронь) | `cancel()`, `from_data()`, `to_data()`, `__str__()` |

Ключевые принципы модели:

* **Статус предмета меняют только его методы** `mark_issued()`,
  `mark_returned()`, `mark_lost()`, `mark_in_repair()`,
  `mark_repaired()`, `write_off()`: объект сам охраняет
  допустимые переходы состояний (выдать не со склада нельзя —
  `ValueError`; списать выданный — тоже). Полная схема
  переходов — в docstring модуля `models/props.py`.
* **Отмена брони — состояние, а не удаление**: `cancel()`
  устанавливает `is_cancelled`; запись остаётся в коллекции
  (история бронирований) и перестаёт блокировать предмет.
* **Бронь помнит оформителя**: `reserved_by` — сотрудник,
  который оформил бронирование; поле необязательное.
* **`@classmethod` `from_data()`** у всех классов — восстановление
  объекта из JSON; **`@staticmethod` `Prop.validate_status()`** —
  проверка значения без данных объекта.

## Взаимодействие объектов

* `Movement` хранит ссылки на `Prop`, `Location`, `Employee`;
  `Reservation` — на `Prop`, `Production` и `Employee`
  (оформитель); `Prop` — на `Location`. Данные связанных
  объектов доступны напрямую: `movement.prop.name`,
  `reservation.production.title`, `reservation.reserved_by.full_name`.
* В JSON связи хранятся идентификаторами (`prop_id`,
  `production_id`); преобразование объект ↔ данные выполняется
  методами `from_data()` / `to_data()` в модуле storage.
* Функции коллекций (поиск, фильтрация, сортировка, создание
  и отмена) — обычные функции модулей; методами становятся
  только операции над конкретным объектом.
* Полиморфизм без наследования: `__str__` определён у всех
  классов — списки и журнал печатаются единообразно;
  `find_by_id()` — generic-функция (typing.Protocol), работающая
  с любым классом с атрибутом id.

## Возможности

* **Каталогизация:** добавление предметов с контролем
  уникальности инвентарного номера; фильтры по категории
  и статусу; поиск по подстроке; сортировка.
* **Перемещения:** выдача реквизита сотруднику; возврат
  с фиксацией состояния; журнал событий (выдача, возврат,
  утеря, списание, в ремонт, из ремонта).
* **Бронирование:** проверка доступности на дату; создание
  и отмена броней; фиксация оформителя брони; предупреждение
  о бронях при выдаче предмета; отменённые записи
  сохраняются в истории.
* **Ремонт и списание:** отправка предмета в ремонт
  (только со склада), возврат из ремонта с переоценкой
  состояния, безвозвратное списание с подтверждением.
* **Инвентаризация:** сверка наличия по локации; отметка
  утерянных с записью в журнал; отчёт в JSON.
* **Статистика:** распределения по статусам, категориям
  и локациям.
* **Репертуар и справочники:** постановки, локации, сотрудники.
* **Пользователи (ПР14):** пользовательская модель на базе
  AbstractUser; регистрация, вход и выход, профиль, смена
  и восстановление пароля по письму (файловый почтовый
  бэкенд); брони принадлежат владельцу: чужие записи
  недоступны даже по прямому адресу; роли через группы
  и разрешения Django.

## Веб-интерфейс (ПР5–ПР6)

Веб-версия построена на Django 5.2: три Django-приложения
(`homepage`, `props`, `reservations`), маршрутизация двух
уровней (urls.py проекта -> urls.py приложений),
view-функции и собственная страница 404 (handler404).

После ПР6 HTML формируется системой шаблонов Django:
view-функции подготавливают данные и передают их в шаблоны
через контекст (`render(request, "...", context)`).
Генерация HTML в Python-коде не используется; функция
`page()` из ПР5 удалена.

Данные загружаются средствами Django ORM (ПР9): представления
обращаются к моделям (`Prop.objects.filter(...)`,
`Reservation.objects.select_related(...)`) и передают
результаты в шаблоны через контекст. Карточки предмета
и брони тоже работают на ORM (`get_object_or_404`);
JSON-хранилище и доменные классы ПР3 используются
консольной версией и сохранены как предыдущая реализация
предметной области.

### Django Template Language

* **Базовый шаблон** `templates/base.html` — общая структура
  страницы: подключение Bootstrap 5.3 (CDN), собственного CSS,
  логотипа и JavaScript, подвал с текущим годом. Дочерние
  шаблоны наследуют его через `{% extends "base.html" %}` и
  переопределяют блоки `{% block title %}` и
  `{% block content %}`.
* **Включаемые шаблоны** (`{% include %}`):
  `templates/includes/navigation.html` (общая навигация),
  `props/includes/prop_card.html` (карточка предмета),
  `props/includes/prop_status.html` (статус предмета),
  `reservations/includes/reservation_status.html`
  (статус брони).
* **Циклы и условия**: списки строятся `{% for %}` с веткой
  `{% empty %}` для пустых коллекций; статусы и ситуации
  «объект не найден» обрабатываются `{% if %}`/{% elif %}`.
* **Именованные URL и пространства имён**: маршруты имён
  `homepage:index`, `props:props`, `props:prop_detail`,
  `reservations:reservations`, `reservations:reservation_detail`
  (пространства имён заданы `app_name`); все ссылки в шаблонах
  формируются тегом `{% url %}`, жёстких адресов нет.
* **Фильтры шаблонов**: количество элементов `{{ props|length }}`,
  значение по умолчанию `{{ prop.name|default:"Без названия" }}`,
  форматирование дат `{{ reservation.date|date:"d.m.Y" }}`.

### Статические файлы

Статика приложения homepage подключается через
`{% load static %}` и `{% static %}`:

* `homepage/static/homepage/css/style.css` — собственные стили
  проекта (карточки реквизита, статусные бейджи, логотип,
  подвал, активный пункт навигации);
* `homepage/static/homepage/img/logo.png` — логотип в шапке;
* `homepage/static/homepage/js/main.js` — текущий год в подвале
  и подсветка активного пункта навигации.

Bootstrap 5.3 сохранён для базовой вёрстки; собственный CSS
отвечает за оформление элементов проекта.

### Страницы

| URL | Страница | Представление |
|---|---|---|
| `/` | главная: описание и навигация | `homepage.views.IndexView` (TemplateView, ПР13) |
| `/props/` | список реквизита из ORM с поиском по названию и инвентарному номеру (`?q=`, icontains) | `props.views.props()` (FBV) |
| `/props/available/` | поиск свободного реквизита на дату: `exclude()` по подзапросу активных броней и по статусам; проверка корректности даты | `props.views.available()` (FBV) |
| `/props/movements/` | журнал перемещений из ORM: `select_related` предмета, локации и сотрудника | `props.views.movements()` (FBV) |
| `/props/<slug>/` | карточка предмета по slug: статус, локация, свободность на сегодня, ближайшая бронь | `props.views.PropDetailView` (DetailView, ПР13) |
| `/props/<slug>/photo/` | загрузка и замена фото предмета | `props.views.prop_photo()` (FBV, ПР11) |
| `/reservations/` | активные брони **текущего пользователя** из ORM с фильтрацией (`?date=`, `?prop=`, `?production=`), сортировкой (`?sort=`) и пагинацией (5 на страницу); доступ только авторизованным | `reservations.views.ReservationListView` (ListView + LoginRequiredMixin, ПР13/ПР14) |
| `/reservations/statistics/` | статистика: `annotate(Count(..., filter=Q(...)))` по предметам + сводный `aggregate` | `reservations.views.statistics()` (FBV) |
| `/reservations/create/` | создание брони через ReservationForm; владелец назначается сервером автоматически | `reservations.views.ReservationCreateView` (CreateView + LoginRequiredMixin, ПР13/ПР14) |
| `/reservations/<int:reservation_id>/edit/` | редактирование активной брони её владельцем | `reservations.views.ReservationUpdateView` (UpdateView + LoginRequiredMixin, ПР13/ПР14) |
| `/reservations/<int:reservation_id>/cancel/` | отмена брони владельцем (только POST, `@login_required`) | `reservations.views.reservation_cancel()` (FBV, ПР11/ПР14) |
| `/reservations/<int:reservation_id>/` | карточка брони владельца: предмет, дата, постановка, оформитель (`select_related`) | `reservations.views.ReservationDetailView` (DetailView + LoginRequiredMixin, ПР13/ПР14) |
| `/users/login/` | вход пользователя (форма `AuthenticationForm` с русскими подписями, поле `next`) | `django.contrib.auth.views.LoginView` (ПР14) |
| `/users/logout/` | выход из системы (только POST, форма с CSRF в навигации) | `django.contrib.auth.views.LogoutView` (ПР14) |
| `/users/register/` | регистрация: `CustomUserCreationForm` (логин, имя, обязательная почта, пароль с валидаторами) | `users.views.RegisterView` (CreateView, ПР14) |
| `/users/register-done/` | страница успешной регистрации со ссылкой на вход | `users.views.RegisterDoneView` (TemplateView, ПР14) |
| `/users/profile/` | профиль: логин (только чтение), редактирование имени и почты; доступ авторизованным | `users.views.ProfileUpdateView` (UpdateView + LoginRequiredMixin, ПР14) |
| `/users/password-change/` и `/done/` | смена пароля авторизованным (старый пароль + новый дважды) | `PasswordChangeView`, `PasswordChangeDoneView` (ПР14) |
| `/users/password-reset/…` | восстановление пароля по письму из `sent_emails/` (запрос → письмо со ссылкой → новый пароль) | `PasswordResetView` и связанные (ПР14) |
| любой неизвестный адрес | страница «404 — страница не найдена» | `homepage.views.page_not_found()` |

Брони и их карточки/формы открыты только владельцу: чужая
запись по прямой ссылке не находится в наборе, ограниченном
`get_queryset()` (фильтр по `request.user`), и Django
возвращает 404. Гость при обращении к любому адресу броней
перенаправляется на `/users/login/?next=…`. Страницы главной,
реквизита, журнала и статистики доступны всем.


Если предмет или бронирование с указанным идентификатором
не найдены, DetailView и get_object_or_404() возвращают ответ 404
(собственная страница `404.html`).

## База данных

Начиная с ПР9 Django работает с базой `db.sqlite3`, указанной
в `DATABASES`: таблицы создаются миграциями из моделей,
данные переносятся из базы ПР7 скриптом ORM-переноса.
Исходная база ПР7 `data/theatre_props.sqlite` сохраняется
как источник данных и не изменяется.

### Модели Django (ПР9)

Модели описаны в приложениях `props` и `reservations`
и соответствуют таблицам ПР7; структура базы управляется
миграциями (`props/migrations/`, `reservations/migrations/`).

| Модель | Поля | Связи и параметры |
|---|---|---|
| `props.Location` | name | — |
| `props.Prop` | inventory_number (unique), name, category, condition (help_text), status (choices, default «на складе», help_text), created_at, slug (unique, editable=False), bookable (GeneratedField, db_persist) | `location` — FK на Location, `on_delete=PROTECT`, `related_name="props"`, null/blank (локация может быть не указана) |
| `props.Movement` | movement_type, purpose, moved_at | `prop` — FK на Prop (PROTECT); `location`, `employee` — необязательные FK (PROTECT, null/blank) |
| `reservations.Production` | title, director, premiere_date | — |
| `reservations.Employee` | full_name, position | — |
| `reservations.Reservation` | reservation_date (DateField, help_text), reserved_at (DateTimeField), status (TextChoices ACTIVE/CANCELLED/COMPLETED, default ACTIVE) | `prop`, `production` — FK (PROTECT); `reserved_by` — FK на Employee (PROTECT, null/blank); обратные связи: `prop.reservations`, `production.reservations`, `employee.reservations` |

Методы моделей: `Prop.is_bookable()` (не утерян и не
списан), `Prop.is_available_on(date)` (свободен на дату —
отменённые и завершённые брони не блокируют),
`Prop.save()` (формирует slug новому предмету),
`Prop.get_absolute_url()` (адрес страницы по slug),
`Reservation.cancel()` (записывает статус CANCELLED).
У `Reservation` определён набор запросов
`ReservationQuerySet` — `active()`, `cancelled()`,
`completed()`, `for_date()` — и менеджер
`ReservationManager` (`Manager.from_queryset`); связанные
менеджеры наследуют методы QuerySet, поэтому работает
`prop.reservations.active()`. Вычисляемое поле
`Prop.bookable` (GeneratedField, db_persist=True)
вычисляется СУБД по статусу. У всех моделей определены
`__str__()`, `Meta.ordering` и русские `verbose_name`;
модели зарегистрированы в админ-зоне (`/admin/`).

### Перенос данных из базы ПР7

| Файл | Назначение |
|---|---|
| `db/inspect_source_db.py` | инспекция исходной базы: таблицы, столбцы, счётчики (только чтение) |
| `db/import_sqlite_to_orm.py` | перенос шести таблиц в базу Django: `update_or_create()` с сохранением идентификаторов, `transaction.atomic()`, преобразование ISO-строк в date/datetime |

Перенос выполняется после миграций и безопасен при
повторном запуске:

```
python manage.py migrate
python db/import_sqlite_to_orm.py
```

Порядок переноса — по внешним ключам: справочники
(локации, постановки, сотрудники), затем предметы, брони
и журнал. Ожидаемые счётчики после переноса: 5 локаций,
5 постановок, 3 сотрудника, 7 предметов, 4 брони, 5 записей
журнала.

### Предыдущая реализация (ПР7, сохранена)

SQL-слой ПР7 сохранен в проекте как предыдущая реализация
предметной области и используется для сверки результатов:

| Файл | Назначение |
|---|---|
| `sql/schema.sql` | CREATE TABLE IF NOT EXISTS всех шести таблиц |
| `sql/queries.sql` | 14 проверенных SQL-запросов с комментариями |
| `db/database.py` | `get_connection()`: соединение sqlite3 + `PRAGMA foreign_keys = ON` |
| `db/import_json.py` | перенос data/*.json в data/theatre_props.sqlite: применяет схему, `executemany()`, параметры `?`, commit/rollback; запуск `python -m db.import_json` |

Обе базы не коммитятся (`*.sqlite` в .gitignore):
`data/theatre_props.sqlite` создаётся командой
`python -m db.import_json` (повторный запуск безопасен),
`db.sqlite3` — миграциями и скриптом переноса.

### SQL-запросы ПР7 (сохранены)

`sql/queries.sql` содержит 14 запросов: выборки списков
(реквизит, постановки), фильтрация WHERE — по статусу,
по состоянию с несколькими условиями, поиск по подстроке
LIKE; JOIN и LEFT JOIN — активные брони с предметами,
постановками и оформителями, журнал перемещений; подзапрос
NOT IN — свободный реквизит на дату (аналог
`is_prop_available()` из ПР3); агрегаты COUNT; группировка
GROUP BY — предметы по статусам, брони по предметам;
HAVING — предметы с числом броней больше порогового;
ORDER BY и LIMIT — последние записи журнала.

### Получение данных через Django ORM (ПР9)

Представления получают данные только средствами ORM.
Основные выражения проекта (файлы `props/views.py`
и `reservations/views.py`):

| Приём | Где используется |
|---|---|
| `Prop.objects.all()` / `order_by("name")` | список реквизита |
| `filter(Q(name__icontains=...) | Q(inventory_number__icontains=...))` | поиск на списке реквизита (`?q=`) |
| `Prop.objects.select_related("location")` + `get_object_or_404(slug=...)` | карточка предмета по URL-идентификатору |
| `prop.is_available_on(date)` — обратная связь `prop.reservations.active().filter(...).exists()` | свободность на сегодня |
| `filter(reservation_date__gte=today).order_by("reservation_date", "id").first()` | ближайшая бронь на карточке |
| `Reservation.objects.active().filter(reservation_date=d).values_list("prop_id", flat=True)` | подзапрос занятых предметов |
| `Prop.objects.exclude(pk__in=busy_ids).exclude(status__in=[...])` | поиск свободного реквизита на дату |
| `Movement.objects.select_related("prop", "location", "employee").order_by("-moved_at", "-id")` | журнал перемещений |
| `Reservation.objects.active()` | активные брони (метод менеджера: только статус ACTIVE) |
| `filter(reservation_date=d)`, `filter(prop_id=...)`, `filter(production_id=...)` | фильтры списка броней (GET-параметры) |
| `annotate(prop_name=F("prop__name"), production_title=F("production__title"))` + `values(...)` | названия связанных моделей в списке броней |
| `order_by(sort_fields.get(sort, "reservation_date"), "id")` | сортировка по разрешённому полю |
| `Paginator(queryset, 5)` + `get_page(request.GET.get("page"))` | пагинация списка броней |
| `Reservation.objects.select_related("prop", "production", "reserved_by")` | карточка брони |
| `Prop.objects.annotate(reservations_count=Count("reservations", filter=Q(reservations__status=Reservation.Status.ACTIVE)))` + `values(...)` | статистика по предметам (аналог LEFT JOIN + GROUP BY) |
| `Reservation.objects.aggregate(total_reservations=Count("id"), active/cancelled/completed=Count("id", filter=Q(status=...)))` | сводная статистика по статусам |

Некорректные параметры запроса обрабатываются: несуществующие
идентификаторы — `get_object_or_404()` (404), неверная дата —
сообщение «Укажите корректную дату», некорректный номер
страницы — `get_page()` возвращает первую страницу,
пустые результаты — блоки `{% empty %}` шаблонов.
Фильтрация по внешним ключам выполняется без ручного
JOIN; пользовательские значения не подставляются
в `order_by()` напрямую — только через словарь
допустимых полей.

## Административная панель и данные через ORM (ПР10)

### Админ-зона

Все шесть моделей зарегистрированы по одному разу
(@admin.register + классы ModelAdmin). Для каждой настроены
list_display, list_display_links, search_fields,
list_filter, ordering, list_per_page, readonly_fields;
список броней и журнал используют list_select_related
(связанные объекты одним запросом вместо N+1), у броней
настроены date_hierarchy и autocomplete_fields.

| Класс | Особенности |
|---|---|
| `PropAdmin` | list_editable (condition редактируется в списке); активные брони считаются аннотацией `Count("reservations", filter=Q(...))` в `get_queryset()` — один SQL-запрос на весь список; столбец-ссылка на страницу предмета через `get_absolute_url()` |
| `ReservationAdmin` | поиск по связанным полям (`prop__name`, `production__title`); столбец статуса предмета `@admin.display`; массовые действия «Отменить выбранные брони» (метод `cancel()` модели) и «Вернуть в активные» (один `queryset.update()`), сообщения `message_user` |
| карточки предметов, локаций, постановок, сотрудников | TabularInline: брони и перемещения на карточке предмета, предметы и перемещения локации, брони под постановку, брони и перемещения сотрудника; `extra=0`, `can_delete=False` |

Локализация: `AppConfig.verbose_name` («Реквизит»,
«Бронирования») указаны явно в INSTALLED_APPS;
поля получили help_text (миграции метаданных);
`LANGUAGE_CODE = 'ru-ru'`, `TIME_ZONE = 'Europe/Moscow'`.
Для входа в панель: `python manage.py createsuperuser`
(учётная запись Django — не модель Employee предметной
области).

### Статусы бронирований (TextChoices)

Булево поле `is_cancelled` заменено полем `status`
(`models.TextChoices`: ACTIVE, CANCELLED, COMPLETED).
Три миграции по порядку методички: схема добавляет поле,
миграция данных переносит значения из is_cancelled,
затем старое поле удаляется. Список броней показывает
только активные (`Reservation.objects.active()`);
доступность предмета на дату учитывает только активные
брони — отменённые и завершённые не блокируют;
статистика считает броней каждого статуса.

### Slug, get_absolute_url и вычисляемое поле

Страница предмета открывается по URL-идентификатору:
`/props/kandeliabr-bronzovyi-1/`. Slug формируется
моделью (`save()`) транслитерацией названия (Unidecode)
с суффиксом первичного ключа — предметы с одинаковыми
названиями получают уникальные адреса. Миграции: добавление
поля (blank), заполнение существующих записей, включение
unique. Ссылки в шаблонах — `{{ prop.get_absolute_url }}`;
маршрут — `<slug:slug>/`. Поле `bookable`
(GeneratedField, db_persist=True) вычисляется базой данных
по статусу предмета и не редактируется вручную.

### Контекстный процессор и Django Debug Toolbar

`props/context_processors.py` передаёт во все шаблоны
`site_name` и `props_count`; в навигации отображается
счётчик предметов. Django Debug Toolbar подключена
(пакет `django-debug-toolbar`, приложение и middleware,
маршрут `__debug__/` только при DEBUG, INTERNAL_IPS) —
на страницах анализируются SQL-запросы ORM,
проверяется отсутствие N+1.

### Формы Django (ПР11)

Пользовательский ввод обрабатывается формами Django,
описанными отдельно от представлений.

| Форма | Назначение | Особенности |
|---|---|---|
| `reservations.ReservationFilterForm` (forms.Form) | фильтрация списка броней | поля date, prop, production, sort с именами прежних GET-параметров; page остаётся вне формы; значения фильтров берутся из cleaned_data только после is_valid(); некорректные параметры показывают сообщение и не применяются |
| `reservations.ReservationForm` (ModelForm) | создание и редактирование брони | поля prop, production, reserved_by, reservation_date; статус не входит в форму — начальное ACTIVE задаёт модель; clean_prop() запрещает бронь утерянного/списанного предмета (bookable); clean_reservation_date() запрещает задним числом при создании; при редактировании — instance, прошедшая дата исторической записи допустима |
| `props.PropPhotoForm` (ModelForm) | загрузка и замена фото предмета | только поле photo; ImageField проверяет изображение; форма отправляется с enctype="multipart/form-data", представление передаёт request.FILES |

Проверка занятости предмета (активная бронь на ту же дату)
выполняется в представлениях после form.is_valid(): через
`Reservation.objects.active().filter(...).exists()`, при
редактировании — с `exclude(pk=...)`, чтобы запись не
конфликтовала сама с собой. Служебное поле reserved_at
задаёт сервер через `save(commit=False)`.

Отмена брони — POST-запрос (`require_POST`) с csrf_token
на маршруте `/reservations/<id>/cancel/`: вызывается метод
модели `cancel()` (статус CANCELLED, запись сохраняется
в истории); прямой GET-запрос возвращает 405. Создание
и редактирование: `/reservations/create/`,
`/reservations/<id>/edit/`, фото: `/props/<slug>/photo/`.

Медиафайлы: `MEDIA_URL` и `MEDIA_ROOT` (каталог media/,
исключён из репозитория); раздача подключена при DEBUG.
Для ImageField требуется Pillow.

### Классовые представления CBV (ПР13)

Основные представления переведены на классовую основу
с сохранением функциональности: маршруты, шаблоны, формы,
проверки и контекст шаблонов не изменились.

| Класс | База | Настройки |
|---|---|---|
| `reservations.ReservationListView` | `ListView` | `get_queryset()`: форма фильтрации ПР11, annotate + values, сортировка; пагинация `paginate_by = 5` из примеси; `paginate_queryset()` сохраняет мягкий откат get_page() на некорректном номере страницы; `get_context_data()`: форма, ошибка, прежнее имя `reservations` для объекта Page |
| `reservations.ReservationDetailView` | `DetailView` | `pk_url_kwarg = "reservation_id"` (прежний параметр маршрута); `get_queryset()` со `select_related`; динамический заголовок через примесь |
| `reservations.ReservationCreateView` | `CreateView` | `form_class = ReservationForm`; `get_initial()` подставляет сегодняшнюю дату; `form_valid()` проверяет правила предметной области и задаёт reserved_at; `success_url = reverse_lazy()` |
| `reservations.ReservationUpdateView` | `UpdateView` | `get_queryset()` возвращает `active()` — отменённая/завершённая бронь даёт 404; проверка занятости исключает саму запись; форма заполнена instance |
| `props.PropDetailView` | `DetailView` | выборка объекта по slug (`slug_field`/`slug_url_kwarg`); дополнительный контекст: доступность на сегодня, ближайшая бронь |
| `homepage.views.IndexView` | `TemplateView` | статичная страница: `template_name` и заголовок из примеси, без обращения к моделям |

Повторяющиеся операции вынесены в примесь
`theaterprops.utils.DataMixin`: заголовок страницы (`title_page`
попадает в контекст через `extra_context`), пагинация
по умолчанию (`paginate_by = 5`), метод `get_mixin_context()`
для динамических заголовков вида «Бронирование №5».
Примесь подключается первой в списке наследования
(MRO): `class ReservationListView(DataMixin, ListView)`.

Представления `reservation_cancel` и `statistics` остались
функциональными: отмена — POST-операция со сменой статуса
(DeleteView выполнял бы удаление, запрещённое правилами
предметной области), статистика — страница агрегатов,
а не список объектов одной модели.

Пагинация работает как раньше: ссылки навигации формируются
шаблоном `{% querystring %}` и сохраняют параметры фильтрации
при переходе между страницами.

### Пользователи и разграничение доступа (ПР14)

Пользовательская подсистема построена на встроенных
механизмах Django без сторонних пакетов.

| Компонент | Реализация |
|---|---|
| Пользовательская модель | `users.models.User(AbstractUser)` — стандартные поля аутентификации по наследованию + поле `name` (имя для отображения), `REQUIRED_FIELDS = ['email', 'name']`; подключена настройкой `AUTH_USER_MODEL = 'users.User'` |
| Связь броней с пользователем | `Reservation.user` — `ForeignKey(settings.AUTH_USER_MODEL, on_delete=PROTECT, related_name='reservations', null=True)`: исторические брони переноса ПР9 сохраняются без владельца, новые брони получают владельца автоматически |
| Админ-зона | `CustomUserAdmin(UserAdmin)`: столбцы и поиск по `name`, секция «Дополнительная информация» в `fieldsets`/`add_fieldsets`, инлайн броней пользователя |
| Вход/выход | `LoginView`/`LogoutView` на маршрутах `users:login`/`users:logout`; форма `LoginForm(AuthenticationForm)` с русскими подписями; выход — POST-форма с CSRF (Django 5.2); навигация показывает имя пользователя, ссылку «Войти» или кнопку «Выйти» |
| Регистрация | `CustomUserCreationForm(UserCreationForm)` + `RegisterView(CreateView)`; обязательная почта, порядок полей `field_order`; пароль хешируется `set_password()`; после регистрации — страница `register_done` |
| Профиль | `UserProfileForm(ModelForm)` — редактируются только `name` и `email`; `ProfileUpdateView(LoginRequiredMixin, UpdateView)`, `get_object()` возвращает `request.user`: логин не изменяется, чужие данные недоступны |
| Смена пароля | `PasswordChangeView`/`PasswordChangeDoneView` на `/users/password-change/…` |
| Восстановление пароля | `PasswordResetView` и связанные представления; письмо формируется шаблонами `password_reset_email.html` и `password_reset_subject.txt`, ссылка содержит `uidb64` и `token`; токен проверяется `PasswordResetTokenGenerator` (временная метка, контрольная сумма, привязка к паролю) и становится недействительным после смены пароля |
| Электронная почта | файловый бэкенд: `EMAIL_BACKEND = filebased`, каталог `sent_emails/` (gitignored), `DEFAULT_FROM_EMAIL`; в тестах — бэкенд `locmem` |
| Ограничение доступа | `LoginRequiredMixin` у CBV броней, `@login_required` у POST-отмены (внешний, над `@require_POST`); `get_queryset()` фильтрует записи по `request.user` — чужая бронь даёт 404; владелец новой брони назначается в `form_valid()` на сервере |
| Роли и разрешения | `Meta.permissions`: `reservations.cancel_reservation` (создаётся миграцией `AlterModelOptions`); группа «Менеджеры бронирований» с разрешениями `view_reservation`/`change_reservation`; контекстный процессор `users.context_processors.navigation_context` передаёт `is_manager`, навигация показывает бейдж «Менеджер» |

Порядок наследования классов: `class ReservationListView(
LoginRequiredMixin, DataMixin, ListView)` — примеси стоят
перед базовым классом в MRO. Адреса аутентификации настроены
в `settings.py`: `LOGIN_URL = 'users:login'`,
`LOGIN_REDIRECT_URL` и `LOGOUT_REDIRECT_URL` ведут на главную.

Переход на пользовательскую модель (после применения
коммитов ПР14 база создаётся заново — штатный путь смены
`AUTH_USER_MODEL` в середине разработки):

```
cp db.sqlite3 ~/db_backup.sqlite3      # резервная копия
git rm --cached db.sqlite3             # вывод файла из репозитория
rm db.sqlite3                          # база старой модели
python manage.py migrate               # схема заново (users.User)
python manage.py createsuperuser
python db/import_sqlite_to_orm.py      # перенос каталога ПР7 (опционально)
git commit -m "ПР14: переход на пользовательскую модель"   # контрольная точка
```

Исторические брони переносятся без владельца (`user = NULL`)
и остаются в статистике и админ-зоне; новые брони создаются
авторизованными пользователями через сайт.

## Структура проекта

| Файл / каталог | Назначение |
|---|---|
| manage.py | команда управления Django-проектом |
| theaterprops/ | пакет настроек Django-проекта (settings, urls, asgi, wsgi) |
| theaterprops/utils.py | примесь DataMixin классовых представлений: заголовки, пагинация, контекст (ПР13) |
| templates/ | шаблоны уровня проекта: base.html, 404.html, includes/navigation.html |
| templates/registration/ | шаблоны подсистемы пользователей (ПР14): вход, регистрация, подтверждение, профиль, смена и восстановление пароля, письмо восстановления |
| homepage/ | Django-приложение: главная страница и 404 (шаблоны, static) |
| props/ | Django-приложение: модели Location, Prop, Movement + страницы реквизита |
| props/migrations/ | миграции моделей props (структура таблиц, slug, GeneratedField) |
| props/context_processors.py | контекстный процессор: site_name и props_count во всех шаблонах (ПР10) |
| props/forms.py | форма загрузки фото предмета PropPhotoForm (ПР11) |
| reservations/ | Django-приложение: модели Production, Employee, Reservation + страницы броней |
| reservations/forms.py | формы: фильтрация списка ReservationFilterForm и бронь ReservationForm (ПР11) |
| reservations/migrations/ | миграции моделей reservations |
| users/ | Django-приложение пользователей (ПР14): модель User(AbstractUser), формы, представления, маршруты, админ-зона, контекстный процессор |
| users/migrations/ | миграция пользовательской модели (0001_initial) |
| sql/ | SQL-файлы ПР7 (сохранены): schema.sql, queries.sql |
| db/ | database.py и import_json.py (ПР7, сохранены); inspect_source_db.py и import_sqlite_to_orm.py (перенос в базу Django, ПР9) |
| main.py | Точка запуска консольной версии: меню и диалоги |
| models/ | Пакет классов предметной области |
| models/props.py | Класс Prop + функции каталога |
| models/movements.py | Класс Movement + выдача/возврат |
| models/reservations.py | Класс Reservation + функции брони |
| models/productions.py | Класс Production + репертуар |
| models/locations.py | Класс Location + справочник |
| models/employees.py | Класс Employee + справочник |
| storage.py | Загрузка/сохранение JSON (объекты ↔ данные) |
| utils.py | Безопасный ввод, generic-поиск, идентификаторы |
| inventory.py | Инвентаризация и отчёты |
| stats.py | Статистика каталога |
| conftest.py | Конфигурация pytest |
| pytest.ini | Настройки pytest-django (DJANGO_SETTINGS_MODULE) |
| setup.cfg | Настройки flake8 |
| requirements.txt | Django 5.2, Unidecode, Pillow, django-debug-toolbar, pytest, pytest-django, flake8 |
| data/ | JSON-данные приложения, база ПР7 data/theatre_props.sqlite и её резервная копия (создаются скриптами, gitignored) |
| reports/ | Отчёты инвентаризаций (gitignored) |
| media/ | Медиафайлы пользователей: фото предметов (ПР11, gitignored) |
| tests/ | Автоматические тесты pytest (274 теста: предметная модель ПР3, ORM, страницы, админ-элементы ПР10, формы ПР11, страницы на CBV ПР13, пользователи и разграничение доступа ПР14) |

## Формат хранения данных

Основное хранилище с ПР9 — база Django `db.sqlite3`
(см. раздел «База данных»): модели, миграции и перенос
из базы ПР7. Исходные данные ПР1–ПР6 сохраняются в JSON-файлах каталога
`data/`: `props.json`, `locations.json`, `employees.json`,
`movements.json`, `reservations.json`, `productions.json`.
Записи содержат идентификаторы связанных объектов (`prop_id`,
`location_id`, `reserved_by_id` и т.д.); даты — в ISO-формате;
у бронирований хранятся состояние `is_cancelled`
(при переносе в базу Django преобразуется в статус
`status`: active/cancelled) и оформитель
`reserved_by_id`. Журнал перемещений ведёт события шести типов:
выдача, возврат, утеря, списание, в ремонт, из ремонта.
При запуске консольной версии записи преобразуются в объекты
с восстановлением ссылок; битая ссылка или пропущенное поле
прерывают запуск с понятным сообщением. После изменений
JSON-данных обновление обеих баз повторяется двумя
командами: `python -m db.import_json` (база ПР7) и
`python db/import_sqlite_to_orm.py` (база Django) —
оба скрипта безопасны при повторном запуске.

## Требования

* Python 3.10+;
* Django 5.2 — веб-фреймворк и ORM;
* Django Template Language — шаблоны страниц;
* Unidecode — транслитерация названий в slug;
* django-debug-toolbar — анализ SQL-запросов (только
  отладка, при DEBUG = True);
* HTML5, CSS3 (собственный style.css) и Bootstrap 5.3 —
  оформление веб-страниц;
* JavaScript (main.js) — небольшое клиентское поведение;
* pytest, pytest-django, flake8.

Установка зависимостей:

```
pip install -r requirements.txt
```

## Запуск приложения

Подготовка базы (первый запуск и после изменений
JSON-данных):

```
pip install -r requirements.txt
python -m db.import_json            # база ПР7 из data/*.json (источник)
python manage.py migrate            # таблицы Django в db.sqlite3 (users.User)
python manage.py createsuperuser    # учётная запись администратора
python db/import_sqlite_to_orm.py   # перенос данных ПР7 в базу Django
```

С ПР14 база данных хранится вне репозитория (`db.sqlite3`
в `.gitignore`): пользовательская модель требует пересоздания
схемы (см. раздел «Пользователи и разграничение доступа»).
Письма файлового почтового бэкенда сохраняются в каталоге
`sent_emails/` (gitignored) — по ним проверяется
восстановление пароля без реального SMTP-сервера.

Веб-версия (Django):

```
python manage.py runserver
```

После запуска открыть в браузере:

```
http://127.0.0.1:8000/
```

Админ-зона: `/admin/` (создание суперпользователя —
`python manage.py createsuperuser`; учётная запись Django
отличается от модели Employee предметной области). В админ-зоне
управляются учётные записи (`CustomUserAdmin`), группы
(«Менеджеры бронирований») и разрешения.
Django Debug Toolbar отображается на страницах при
DEBUG = True с локального адреса (INTERNAL_IPS).

Консольная версия (сохранена с ПР3, работает на
JSON-данных):

```
python main.py
```

## Запуск тестов

```
pytest
```

## Проверка качества кода

```
flake8
```

## План развития

1. **Этап 1 (ПР1–ПР2, выполнен):** консольное приложение —
   функции, коллекции, JSON-хранение.
2. **Этап 2 (ПР3, выполнен):** объектная модель — шесть
   классов, ссылки между объектами, состояния.
3. **Этап 3 (ПР5–ПР12):** веб-приложение на Django.
   ПР5 выполнен: Django-проект и три приложения,
   маршрутизация, view-функции, страницы на данных JSON,
   Bootstrap 5.3, обработка 404. ПР6 выполнен: перевод
   веб-части на Django-шаблоны — base.html и наследование,
   include-фрагменты, контекст, именованные URL с
   пространствами имён, фильтры шаблонов, статические
   файлы (CSS, логотип, JavaScript), отказ от page().
   ПР7 выполнен: слой SQLite — база data/theatre_props.sqlite,
   схема sql/schema.sql (6 таблиц, первичные и внешние
   ключи), перенос данных db/import_json.py, 14 запросов
   в sql/queries.sql; страницы списка реквизита, активных
   броней, поиска свободного реквизита, журнала перемещений
   и статистики получают данные из SQLite (sqlite3.Row,
   параметризованные запросы ?).
   ПР9 выполнен: переход на Django ORM — модели шести
   сущностей в приложениях props и reservations
   (ForeignKey, on_delete=PROTECT, related_name),
   миграции, перенос данных из базы ПР7 скриптом
   db/import_sqlite_to_orm.py, представления переведены
   на ORM; добавлены поиск реквизита (?q=), фильтрация
   броней (?date=, ?prop=, ?production=), сортировка
   (?sort= по словарю допустимых полей) и пагинация
   списка броней (Paginator, 5 на страницу, {% querystring %});
   регистрация приложений в INSTALLED_APPS и админ-зона.
   ПР10 выполнен: административная панель — ModelAdmin
   для шести моделей (столбцы, поиск по связанным полям,
   фильтры, сортировка, list_per_page, list_editable,
   readonly_fields), TabularInline в карточках связанных
   объектов, массовые действия броней, аннотация активных
   броней против N+1, list_select_related; локализация
   (AppConfig.verbose_name, help_text); статусы броней
   через TextChoices с миграцией данных вместо is_cancelled;
   менеджер ReservationQuerySet (active/cancelled/
   completed/for_date); страница предмета по slug с
   get_absolute_url() и миграцией заполнения; вычисляемое
   поле GeneratedField (bookable); контекстный процессор
   (site_name, props_count); Django Debug Toolbar для
   анализа SQL-запросов.
   ПР11 выполнен: формы Django — фильтрация броней через
   ReservationFilterForm (GET, cleaned_data, сообщения
   об ошибках), создание и редактирование брони через
   ReservationForm (ModelForm, instance, save(commit=False)
   для служебного reserved_at), проверка занятости предмета
   в представлениях (active().filter().exists(), exclude(pk)),
   clean-методы формы (bookable, прошедшая дата), отмена
   брони POST-запросом с require_POST и csrf_token
   (метод cancel(), запись сохраняется), загрузка фото
   предмета (ImageField, Pillow, MEDIA_ROOT, request.FILES,
   enctype="multipart/form-data"); 28 новых тестов форм.
   ПР14 выполнен: пользовательская подсистема — модель
   User(AbstractUser) с полем name и AUTH_USER_MODEL,
   связь броней с пользователем, вход/выход на LoginView/
   LogoutView, регистрация через UserCreationForm с
   обязательной почтой и страницей подтверждения, профиль
   (ModelForm, только name/email, get_object() = request.user),
   смена и восстановление пароля (письмо файлового бэкенда
   с uidb64/token), разграничение доступа (LoginRequiredMixin,
   @login_required, фильтр выборки по request.user,
   серверное назначение владельца), группа «Менеджеры
   бронирований», пользовательское разрешение
   cancel_reservation и контекстный процессор is_manager;
   68 новых тестов пользователей и доступа.
   Далее: API.
4. **Этап 4:** контейнеризация и CI/CD.
