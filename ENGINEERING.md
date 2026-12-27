# Как я проверяю свои Python-проекты

[Илья Карпов](https://github.com/FDGOD1337) · [Готовые файлы и скриншоты](SERVICES.md) · [Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml)

[Резюме PDF](Ilya-Karpov-Python.pdf) · [Проверки на Windows и Linux](#проверки-на-windows-и-linux) · [Исправления с примерами](#исправления-с-примерами)

## StockHold · два заказа на один остаток

В [отчёте Medusa №17032](https://github.com/medusajs/medusa/issues/17032) один товар попал в корзину и поштучно, и в упаковках. На складе 10 единиц. Один покупатель резервирует 5, второму нужны 3 отдельные единицы и 2 упаковки по 2. При проверке строк по отдельности и 3, и 4 помещаются в оставшиеся 5. Для всего заказа нужно 7.

В [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) магазин передаёт количество в штуках. [Модель заказа](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/models.py) суммирует одинаковые SKU до обращения к базе. Сервер берёт блокировки PostgreSQL в порядке артикулов, сверяет суммарную потребность с доступными остатками и записывает весь заказ вместе с событием. При нехватке откатывается вся операция.

| Что может случиться | Как проверяю решение |
| --- | --- |
| Два процесса получают заказы на последний товар | [Восемь HTTP-клиентов](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/race.py) одновременно обращаются к серверу. После единственного успешного резерва проверяют остаток и отмену |
| Ответ потерялся, магазин повторил запрос | Один `order_id` с тем же составом и сроком возвращает существующий результат. [Проверяю одно событие при четырёх запросах](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_concurrency.py) |
| Запись журнала прервалась после изменения остатка | [Тест с ошибкой БД](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_api.py) проверяет, что заказ не появился и товар остался доступен |
| Оператор одновременно нажал «Отгрузить» и «Снять резерв» в разных окнах | [Блокировка заказа](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/service.py) допускает одно завершение. Проигравший запрос получает конфликт |
| Пока окно загружало остатки, другой покупатель сделал заказ | [Два соединения](stockhold/tests/test_warehouse.py) воспроизводят покупку между двумя чтениями. В `REPEATABLE READ` виден единый снимок склада и заказов |
| Резерв просрочен, фоновый процесс остановлен | Отгрузка проверяет срок по часам БД. После запуска [обработчик](stockhold/stockhold/expiry.py) освобождает товар. Занятые строки он пропускает через `SKIP LOCKED` |
| Ручное изменение остатка прошло ограничения БД | [Сверка SQL](stockhold/stockhold/reports.py) пересчитывает остатки по поставкам и отгрузкам и показывает расхождения без правок данных |

В [прогоне StockHold 1.2.0](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52158368352) два процесса API, PostgreSQL и фоновый обработчик работают в Docker Compose. Сначала восемь клиентов соревнуются за один товар. Затем отдельный заказ истекает через секунду. После перезапуска сервера проверка читает сохранённый номер первого заказа, его статус и оба события до повторной загрузки демонстрационных данных.

```text
8 requests | 1 x HTTP 201 | 7 x HTTP 409 | 0 available
Reservation cancelled | 1 available
HTTP 409 | reserved -> expired | 1 available | audit clean
```

[36 тестов сервера и HTTP-сценариев](stockhold/tests) выполняются с pytest. Ещё [14 тестов](stockhold/desktop/test_transport.py) проверяют клиент. Упакованный EXE отдельно проходит отмену, новый резерв и отгрузку.

[Схема БД](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/sql/001_inventory.sql) · [Примеры запросов](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/api.md) · [Воспроизвести локально](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) · [Скачать сборку](https://github.com/FDGOD1337/FDGOD1337/releases/tag/stockhold-v1.2.0)

### Сколько раз сервер подключается к PostgreSQL

В версии 1.1.0 у каждого HTTP-запроса было своё подключение. В [версии 1.2.0](https://github.com/FDGOD1337/FDGOD1337/pull/1) каждый процесс API берёт соединения из собственного пула. В [сравнении на GitHub Actions](https://github.com/FDGOD1337/FDGOD1337/releases/download/stockhold-v1.2.0/pool-comparison.txt) обе версии обработали по 366 запросов. PostgreSQL зарегистрировал **366 новых соединений в первом случае и 10 во втором**. В обоих случаях приняты 32 заказа, отгружены 24, отменены 8. При сверке остатки совпали с документами.

Счётчик `pg_stat_database.sessions` показывает, сколько соединений открылось за время теста. По нему нельзя судить о скорости обработки запросов. [Методика и команды](stockhold/docs/measurement.md) объясняют, почему в локальном повторе получилось 13 соединений. [Тесты пула](stockhold/tests/test_connections.py) проверяют возврат соединения после ошибки и ответ `503` при перегрузке.

## Блогикум · сколько запросов нужно для одной страницы

Наивная загрузка ленты может обращаться к базе за автором и комментариями для каждой записи. В [запросе Django ORM](https://github.com/FDGOD1337/django-sprint4/blob/main/blogicum/blog/views.py#L15-L45) я загружаю автора, категорию и место через `select_related`, а число комментариев считаю через `annotate` и `Count`.

[Интеграционный тест](https://github.com/FDGOD1337/django-sprint4/blob/main/tests/test_feed.py) выполняет HTTP-запрос гостя с отрисовкой шаблона. В наборе из 10 постов есть публикации с нулём, одним и двумя комментариями. Тест проверяет счётчики и ровно два обращения к БД при одной и десяти публикациях. Отдельно проверяю, что 11 постов с одинаковой датой распределяются по двум страницам без повторов.

[Сравнительный тест](https://github.com/FDGOD1337/django-sprint4/blob/main/tests/test_feed.py#L113-L137) отключает только `select_related`. Без него шаблон догружает три связи для каждого поста. На десяти записях получается 2 + 3 × 10 = **32 SQL-запроса**. С ним остаются два запроса, один для пагинации и один для содержимого страницы. Тест сравнивает HTML побайтно [на SQLite и PostgreSQL 16](https://github.com/FDGOD1337/django-sprint4/actions/runs/52158515372).

## TutorCRM · два одновременных платежа

За занятие осталось получить 1 200 ₽. В двух окнах одновременно внесли по 800 ₽. Если оба запроса сначала прочитают долг, а потом запишут платежи, в базе может оказаться переплата.

В [слое доступа к SQLite](https://github.com/FDGOD1337/tutorcrm/blob/05bdbc8209016153d87bde3e8d1880a3a40149bf/tutorcrm/storage.py#L63-L74) я открываю транзакцию `BEGIN IMMEDIATE` до чтения остатка. Пока один запрос проверяет и записывает платёж, второй ждёт. После первой записи [проверка суммы](https://github.com/FDGOD1337/tutorcrm/blob/05bdbc8209016153d87bde3e8d1880a3a40149bf/tutorcrm/storage.py#L123-L136) видит уже 400 ₽ и отклоняет второй платёж.

[Тест с двумя потоками](https://github.com/FDGOD1337/tutorcrm/blob/05bdbc8209016153d87bde3e8d1880a3a40149bf/tests/test_api.py#L134-L154) синхронизирует запросы через `Barrier` и проверяет ответы `201 Created` и `409 Conflict`. Затем он заново читает остаток через API.

**Если пропал ответ на платёж в 200 ₽**, повторная отправка укладывается в долг. Проверки остатка уже мало. В [версии 2.5.0](https://github.com/FDGOD1337/tutorcrm/pull/1) веб-форма сохраняет один `Idempotency-Key` до завершения операции. В одной транзакции SQLite [сохраняю платёж и его ключ](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/storage.py#L139-L162). Повтор с тем же ключом, уроком и суммой возвращает тот же номер платежа. Для новой оплаты на ту же сумму открывается новая форма.

[Тесты API](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_payment_retries.py) проверяют повтор после перезапуска, исправление и удаление платежа. [Тест интерфейса](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/browser_smoke.py) обрывает ответ уже после записи. При повторной отправке из долга в 1 000 ₽ вычитаются только 200 ₽.

[Окно PySide6](https://github.com/FDGOD1337/tutorcrm/blob/main/desktop.py) обращается к [операциям с базой](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/desk.py) напрямую. [FastAPI](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/api.py) нужен для отдельного локального веб-интерфейса. Оба варианта рассчитаны на одного репетитора.

### Как воспроизвести

В чистом виртуальном окружении с Python 3.12 из корня [TutorCRM](https://github.com/FDGOD1337/tutorcrm) выполните команды. Проверки создают временные базы.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest -v tests.test_api.TutorTests.test_parallel_payment
python -m unittest -v tests.test_periods.PeriodTests.test_cancelled_lesson_and_late_payment_in_excel
python -m unittest -v tests.test_payment_retries
```

Вторая проверка проходит от записи уроков и платежей до чтения готовой книги Excel. За декабрьский урок стоимостью 1 500 ₽ внесли 500 ₽ сразу и 1 000 ₽ в январе. Из двух январских уроков по 1 500 ₽ один отменили.

| Период | Начислено за уроки | Поступило денег | Текущий долг | Прогноз с учётом планов |
| --- | ---: | ---: | ---: | ---: |
| Декабрь | 1 500 ₽ | 500 ₽ | 0 ₽ | 1 500 ₽ |
| Январь | 0 ₽ | 1 000 ₽ | 0 ₽ | 1 500 ₽ |

[Расчёт за период](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/periods.py) и [выгрузка](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/workbook.py) используют один набор данных. В таблице выше долг показан после январской доплаты.

## ExcelMaster · одна лишняя запятая

В CSV с разделителем `;` может встретиться заголовок `Название, цвет`. Если определять формат только по наличию запятой, артикул и цена могут оказаться в одном поле.

[Разбор заголовка](https://github.com/FDGOD1337/excelmaster/blob/14d79d33a69b9cabba147512dbf8d3d0afd77740/app.py#L15-L32) пробует три разделителя и оставляет тот, при котором находятся оба обязательных столбца. При неоднозначности программа просит проверить заголовки. Дальше [правила сверки](https://github.com/FDGOD1337/excelmaster/blob/main/reconcile.py) работают со строковыми артикулами и ценами `Decimal`.

[Тест на двух CSV](https://github.com/FDGOD1337/excelmaster/blob/14d79d33a69b9cabba147512dbf8d3d0afd77740/test_app.py#L77-L91) совмещает запятую в заголовке, цену `2750,50` и два похожих артикула. В готовом XLSX у `0017` появляется новая цена. У `17` остаётся 650 ₽, потому что поставщик указал и 590 ₽, и 690 ₽.

В корне [ExcelMaster](https://github.com/FDGOD1337/excelmaster) можно повторить проверку и отдельно прогнать два файла по 10 000 строк.

```bash
python -m pip install -r requirements.txt
python -m unittest -v test_app.Integration.test_conflicting_prices_and_similar_skus_in_export
python check_volume.py
```

[Проверка объёма](https://github.com/FDGOD1337/excelmaster/blob/main/check_volume.py) открывает полученный XLSX и сравнивает с ожидаемыми значениями все 10 000 артикулов и цен. В этом наборе должны измениться ровно 5 000 цен.

## Исправления с примерами

- **[ExcelMaster, изменение №2](https://github.com/FDGOD1337/excelmaster/pull/2)**. В файле шесть товаров, но выгрузившая его программа указала диапазон только до третьей строки. Прежний импорт читал два товара. Теперь он проходит по фактическим строкам и замечает формулы даже за границей заявленного диапазона.
- **[DocFlow, изменение №1](https://github.com/FDGOD1337/docflow/pull/1)**. Если после закрывающей кавычки были лишние цифры, из `"1200"345` в акт попадало `1200345`. Строгий разбор CSV останавливает партию до записи. Другой тест открывает готовый DOCX и проверяет название с кавычками и запятой.

## Откуда взялись сценарии

Для нескольких проверок я взял ситуации из отзывов и обсуждений **других программ**. Для каждого случая зафиксировал поведение своего приложения на вымышленных данных.

| Источник | Какое решение проверяю |
| --- | --- |
| [Отзывы о ЯРепетиторе в App Store](https://apps.apple.com/ru/app/ярепетитор-расписание-оплаты/id1569638746?platform=iphone&see-all=reviews) · учёт отмен в прогнозе | [TutorCRM](https://github.com/FDGOD1337/tutorcrm/blob/05bdbc8209016153d87bde3e8d1880a3a40149bf/tests/test_periods.py#L25-L53) исключает отменённый урок из прогноза. Погашение старого долга учитывается по дате платежа. |
| [Обсуждение Excel в Microsoft Community](https://techcommunity.microsoft.com/discussions/excelgeneral/removal-question-with-two-values-maybe-macros-question/2669485/replies/2669511) · несколько цен у одного кода | В обсуждении требовалась максимальная цена. Для [сверки каталога](https://github.com/FDGOD1337/excelmaster/blob/14d79d33a69b9cabba147512dbf8d3d0afd77740/test_app.py#L77-L105) я выбрал сохранение старой цены до проверки дублей. |
| [Обсуждение PowerRename](https://github.com/microsoft/PowerToys/issues/9873) · нумерация по имени или в порядке выделения | [FilePilot](https://github.com/FDGOD1337/filepilot/blob/22c079eac8fb436639b6f5ce7ad25e5e466b8d3d/test_app.py#L18-L36) сортирует имена как текст. `10.jpg` идёт перед `2.jpg`. Проверяю соответствие плана, CSV и содержимого файлов после каждого из двух переименований. |

## Проверки на Windows и Linux

В семи проектах **203 теста**, в том числе 26 из исходного набора курса Django. Ссылки в последнем столбце ведут на конкретные запуски GitHub Actions. В таблице каждый тест учтён один раз независимо от числа операционных систем и версий Python. Проверки Windows-сборок в число тестов не входят.

| Проект | Что проверяется | Тесты |
| --- | --- | ---: |
| [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) | Резервы в PostgreSQL, права доступа, откаты, параллельные запросы и клиент | [50](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52158368352) |
| [Блогикум](https://github.com/FDGOD1337/django-sprint4) | 26 проверок учебного проекта и 8 дополнительных проверок ленты, прав и числа SQL-запросов | [34](https://github.com/FDGOD1337/django-sprint4/actions/runs/52158515372) |
| [TutorCRM](https://github.com/FDGOD1337/tutorcrm) | Повтор платежа, конкурирующие запросы, расписание, архив, восстановление базы, отчёты | [62](https://github.com/FDGOD1337/tutorcrm/actions/runs/52157596280) |
| [ExcelMaster](https://github.com/FDGOD1337/excelmaster) | Импорт двух форматов, точность цен, исключение дублей, сохранность артикулов | [22](https://github.com/FDGOD1337/excelmaster/actions/runs/52154571605) |
| [DocFlow](https://github.com/FDGOD1337/docflow) | [Чтение 100 готовых актов и конфликт имени последнего файла](https://github.com/FDGOD1337/docflow/blob/main/test_app.py#L29-L60) | [14](https://github.com/FDGOD1337/docflow/actions/runs/52157121855) |
| [PhotoBatch](https://github.com/FDGOD1337/photobatch) | [Поля и размер 24 PNG, повреждённый JPEG и сохранность оригиналов](https://github.com/FDGOD1337/photobatch/blob/8510011cdb50744c8716114cc28bfcd3f83faa89/test_app.py#L22-L51) | [11](https://github.com/FDGOD1337/photobatch/actions/runs/52157152156) |
| [FilePilot](https://github.com/FDGOD1337/filepilot) | Два прохода по 500 файлам, [сбой и конфликт при откате](https://github.com/FDGOD1337/filepilot/blob/22c079eac8fb436639b6f5ce7ad25e5e466b8d3d/test_app.py#L79-L108) | [10](https://github.com/FDGOD1337/filepilot/actions/runs/52149299828) |

Для StockHold используйте [отдельные команды сервера и клиента](stockhold/docs/api.md#разработка). В [Блогикуме](https://github.com/FDGOD1337/django-sprint4) выполните `python -m pytest`. В остальных проектах полный набор запускается командой `python -m unittest -v` из его корня после установки зависимостей. В FilePilot для тестов достаточно стандартной библиотеки Python и файловой системы с жёсткими ссылками.

После изменения страницы для заказчиков [отдельный скрипт](https://github.com/FDGOD1337/FDGOD1337/blob/main/.github/check_downloads.py) скачивает опубликованные файлы без авторизации. Он проверяет поля в акте по исходному CSV, цены в каталоге, итоговый долг, журнал переименований и PNG. Для шести EXE, архива сервера, отчёта и схемы OpenAPI сверяет SHA-256 с файлами релизов. [Результат проверки](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52159569434).

Для публикации Windows-версий использую отдельный процесс. Например, [сборка TutorCRM](https://github.com/FDGOD1337/tutorcrm/actions/runs/52157596573) проверяет настройки и действия в интерфейсе, запускает упакованный EXE на временных данных и проверяет происхождение файла. В [релизе](https://github.com/FDGOD1337/tutorcrm/releases/latest) доступны EXE и контрольная сумма SHA-256. Сертификат Windows Authenticode не используется.

[К профилю](https://github.com/FDGOD1337) · [Оставить отзыв о программе](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=feedback.yml)
