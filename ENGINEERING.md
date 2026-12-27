# Как я проверяю свои Python-проекты

[Илья Карпов](https://github.com/FDGOD1337) · [Готовые файлы и скриншоты](SERVICES.md) · [Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml)

## StockHold · два заказа на один остаток

В [отчёте Medusa №17032](https://github.com/medusajs/medusa/issues/17032) один товар попал в корзину и поштучно, и в упаковках. На складе 10 единиц. Один покупатель резервирует 5, второму нужны 3 отдельные единицы и 2 упаковки по 2. При проверке строк по отдельности и 3, и 4 помещаются в оставшиеся 5. Для всего заказа нужно 7.

В [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) магазин передаёт количество в штуках. [Модель заказа](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/models.py) суммирует одинаковые SKU до обращения к базе. Сервер берёт блокировки PostgreSQL в порядке артикулов, сверяет суммарную потребность с доступными остатками и записывает весь заказ вместе с событием. При нехватке откатывается вся операция.

| Что может случиться | Как проверяю решение |
| --- | --- |
| Два процесса получают заказы на последний товар | [Восемь HTTP-клиентов](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/race.py) одновременно обращаются к серверу. После единственного успешного резерва проверяют остаток и отмену |
| Ответ потерялся, магазин повторил запрос | Один `order_id` с тем же составом возвращает существующий результат. [Проверяю одно событие при четырёх запросах](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_concurrency.py) |
| Запись журнала прервалась после изменения остатка | [Тест с ошибкой БД](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_api.py) проверяет, что заказ не появился и товар остался доступен |
| Оператор одновременно нажал «Отгрузить» и «Снять резерв» в разных окнах | [Блокировка заказа](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/service.py) допускает одно завершение. Проигравший запрос получает конфликт |

В [GitHub Actions](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52151341591) сервер и PostgreSQL запускаются через Docker Compose. После перезапуска API проверка на последнюю единицу повторяется. Код проверок разделён на 20 серверных и 5 клиентских тестов. Сборка Windows дополнительно запускает самопроверку EXE.

[Схема БД](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/sql/001_inventory.sql) · [Примеры запросов](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/api.md) · [Воспроизвести локально](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) · [Скачать сборку](https://github.com/FDGOD1337/FDGOD1337/releases/tag/stockhold-v1.0.0)

## TutorCRM · два одновременных платежа

За занятие осталось получить 1 200 ₽. В двух окнах одновременно внесли по 800 ₽. Если оба запроса сначала прочитают долг, а потом запишут платежи, в базе может оказаться переплата.

В [слое доступа к SQLite](https://github.com/FDGOD1337/tutorcrm/blob/79d3c8dfe272e70194588b4f1ffbda4bdb09f31d/tutorcrm/storage.py#L60-L71) я открываю транзакцию `BEGIN IMMEDIATE` до чтения остатка. Пока один запрос проверяет и записывает платёж, второй ждёт. После первой записи [проверка суммы](https://github.com/FDGOD1337/tutorcrm/blob/79d3c8dfe272e70194588b4f1ffbda4bdb09f31d/tutorcrm/storage.py#L119-L134) видит уже 400 ₽ и отклоняет второй платёж.

[Тест с двумя потоками](https://github.com/FDGOD1337/tutorcrm/blob/79d3c8dfe272e70194588b4f1ffbda4bdb09f31d/tests/test_api.py#L133-L154) синхронизирует запросы через `Barrier` и проверяет ответы `201 Created` и `409 Conflict`. Затем он заново читает остаток через API. Защита срабатывает при превышении остатка. Два одинаковых платежа, которые вместе укладываются в стоимость урока, допустимы.

[Окно PySide6](https://github.com/FDGOD1337/tutorcrm/blob/main/desktop.py) обращается к [операциям с базой](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/desk.py) напрямую. [FastAPI](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/api.py) нужен для отдельного локального веб-интерфейса. Оба варианта рассчитаны на одного репетитора.

### Как воспроизвести

В чистом виртуальном окружении с Python 3.12 из корня [TutorCRM](https://github.com/FDGOD1337/tutorcrm) выполните команды. Проверки создают временные базы.

```bash
python -m pip install -r requirements-dev.txt
python -m unittest -v tests.test_api.TutorTests.test_parallel_payment
python -m unittest -v tests.test_periods.PeriodTests.test_cancelled_lesson_and_late_payment_in_excel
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

## Откуда взялись сценарии

Для нескольких проверок я взял ситуации из отзывов и обсуждений **других программ**. Для каждого случая зафиксировал поведение своего приложения на вымышленных данных.

| Источник | Какое решение проверяю |
| --- | --- |
| [Отзывы о ЯРепетиторе в App Store](https://apps.apple.com/ru/app/ярепетитор-расписание-оплаты/id1569638746?platform=iphone&see-all=reviews) · учёт отмен в прогнозе | [TutorCRM](https://github.com/FDGOD1337/tutorcrm/blob/79d3c8dfe272e70194588b4f1ffbda4bdb09f31d/tests/test_periods.py#L25-L53) исключает отменённый урок из прогноза. Погашение старого долга учитывается по дате платежа. |
| [Обсуждение Excel в Microsoft Community](https://techcommunity.microsoft.com/discussions/excelgeneral/removal-question-with-two-values-maybe-macros-question/2669485/replies/2669511) · несколько цен у одного кода | В обсуждении требовалась максимальная цена. Для [сверки каталога](https://github.com/FDGOD1337/excelmaster/blob/14d79d33a69b9cabba147512dbf8d3d0afd77740/test_app.py#L77-L105) я выбрал сохранение старой цены до проверки дублей. |
| [Обсуждение PowerRename](https://github.com/microsoft/PowerToys/issues/9873) · нумерация по имени или в порядке выделения | [FilePilot](https://github.com/FDGOD1337/filepilot/blob/22c079eac8fb436639b6f5ce7ad25e5e466b8d3d/test_app.py#L18-L36) сортирует имена как текст. `10.jpg` идёт перед `2.jpg`. Проверяю соответствие плана, CSV и содержимого файлов после каждого из двух переименований. |

## Проверки на Windows и Linux

Ссылки в последнем столбце ведут на конкретные запуски GitHub Actions. В таблице каждый тест учтён один раз независимо от числа операционных систем и версий Python.

| Проект | Что проверяется | Тесты |
| --- | --- | ---: |
| [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) | Резервы в PostgreSQL, права доступа, откаты, параллельные запросы и клиент | [25](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52151341591) |
| [TutorCRM](https://github.com/FDGOD1337/tutorcrm) | Конкурирующие запросы, расписание, архив, восстановление базы, отчёты | [52](https://github.com/FDGOD1337/tutorcrm/actions/runs/52149321455) |
| [ExcelMaster](https://github.com/FDGOD1337/excelmaster) | Импорт двух форматов, точность цен, исключение дублей, сохранность артикулов | [19](https://github.com/FDGOD1337/excelmaster/actions/runs/52149343158) |
| [DocFlow](https://github.com/FDGOD1337/docflow) | [Чтение 100 готовых актов и конфликт имени последнего файла](https://github.com/FDGOD1337/docflow/blob/a2c2ee00fb913004d4e5d20ebb467ff719666d12/test_app.py#L28-L59) | [11](https://github.com/FDGOD1337/docflow/actions/runs/52149343315) |
| [PhotoBatch](https://github.com/FDGOD1337/photobatch) | [Поля и размер 24 PNG, повреждённый JPEG и сохранность оригиналов](https://github.com/FDGOD1337/photobatch/blob/8510011cdb50744c8716114cc28bfcd3f83faa89/test_app.py#L22-L51) | [11](https://github.com/FDGOD1337/photobatch/actions/runs/52149308925) |
| [FilePilot](https://github.com/FDGOD1337/filepilot) | Два прохода по 500 файлам, [сбой и конфликт при откате](https://github.com/FDGOD1337/filepilot/blob/22c079eac8fb436639b6f5ce7ad25e5e466b8d3d/test_app.py#L79-L108) | [10](https://github.com/FDGOD1337/filepilot/actions/runs/52149299828) |

Для StockHold используйте [отдельные команды сервера и клиента](stockhold/docs/api.md#разработка). В остальных проектах полный набор запускается командой `python -m unittest -v` из его корня после установки зависимостей. В FilePilot для тестов достаточно стандартной библиотеки Python и файловой системы с жёсткими ссылками.

Для публикации Windows-версий использую отдельный процесс. Например, [сборка TutorCRM](https://github.com/FDGOD1337/tutorcrm/actions/runs/50962520364) проверяет настройки и действия в интерфейсе, запускает упакованный EXE на временных данных и проверяет происхождение файла. В [релизе](https://github.com/FDGOD1337/tutorcrm/releases/latest) доступны EXE и контрольная сумма SHA-256. Сертификат Windows Authenticode не используется.

[К профилю](https://github.com/FDGOD1337) · [Оставить отзыв о программе](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=feedback.yml)
