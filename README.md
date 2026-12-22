# Илья Карпов · Python-разработчик

Пишу программы для Windows и веб-приложения на Python. Автоматизирую сверку прайсов, подготовку документов и обработку фотографий товаров. Для частных репетиторов разработал [TutorCRM](https://github.com/FDGOD1337/tutorcrm) с календарём занятий и учётом оплат.

Учусь на факультете КНиИТ СГУ. Открыт к заказам и предложениям на позицию младшего Python-разработчика.

**[Примеры задач и готовые результаты](https://github.com/FDGOD1337/FDGOD1337/blob/main/SERVICES.md)** · [Описать задачу публично](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml)

## Автоматизация для Windows

Все пять программ запускаются двойным кликом на Windows x64. Работают локально без браузера и установки Python. В каждой программе `F1` открывает справку, а `Ctrl+,` — [настройки](https://github.com/FDGOD1337/excelmaster/blob/main/docs/settings.png). Можно выбрать светлую, тёмную или системную тему.

В [примере сверки прайсов](https://github.com/FDGOD1337/excelmaster#пример-из-магазина-оборудования) поставщик прислал две цены на один кабель. ExcelMaster сохранил прежнюю цену и вынес обе строки на проверку. У двух других товаров цены обновились.

<a href="https://github.com/FDGOD1337/excelmaster">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/excelmaster/main/docs/dark.png">
    <img alt="ExcelMaster · цены до и после сверки, новые товары и строки на проверку" src="https://raw.githubusercontent.com/FDGOD1337/excelmaster/main/docs/light.png" width="850">
  </picture>
</a>

| Проект | Что делает | Пример результата | Windows x64 |
| --- | --- | --- | --- |
| [ExcelMaster](https://github.com/FDGOD1337/excelmaster) | Сверяет два прайса, обновляет цены по артикулу и выносит дубли на отдельный лист | [Скачать отчёт Excel](https://github.com/FDGOD1337/excelmaster/raw/main/demo/report.xlsx) | [ExcelMaster.exe](https://github.com/FDGOD1337/excelmaster/releases/latest/download/ExcelMaster.exe) |
| [DocFlow](https://github.com/FDGOD1337/docflow) | Заполняет акты Word из CSV с сохранением таблиц и колонтитулов | [Шаблон](https://github.com/FDGOD1337/docflow/raw/main/examples/template.docx) · [Готовый акт](https://github.com/FDGOD1337/docflow/raw/main/examples/DEMO-001.docx) | [DocFlow.exe](https://github.com/FDGOD1337/docflow/releases/latest/download/DocFlow.exe) |
| [PhotoBatch](https://github.com/FDGOD1337/photobatch) | Приводит фотографии к единому размеру без обрезки и растягивания | [До и после](https://github.com/FDGOD1337/photobatch/blob/main/preview.png) | [PhotoBatch.exe](https://github.com/FDGOD1337/photobatch/releases/latest/download/PhotoBatch.exe) |
| [FilePilot](https://github.com/FDGOD1337/filepilot) | Показывает план переименования файлов, проверяет конфликты и сохраняет журнал | [Пример CSV](https://github.com/FDGOD1337/filepilot/blob/main/demo/rename_log.csv) | [FilePilot.exe](https://github.com/FDGOD1337/filepilot/releases/latest/download/FilePilot.exe) |

Чтобы попробовать любую из четырёх утилит, нажмите «Проверить на примере» и выберите папку. Программа создаст тестовые файлы в отдельной папке и покажет результат до сохранения.

## [TutorCRM](https://github.com/FDGOD1337/tutorcrm) — расписание и оплаты репетитора

В [TutorCRM 2.4.1 для Windows](https://github.com/FDGOD1337/tutorcrm/releases/tag/v2.4.1) у каждого ученика свой цвет в календаре. Если один урок из еженедельной серии перенесли, репетитор меняет только его. При ставке 1 200 ₽ в час программа сама [рассчитает 1 800 ₽ за 90 минут](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/hourly.png).

Правый клик по занятию открывает меню действий. Отменённый урок остаётся в истории, а последнее удаление можно [отменить](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/undo.png). Программа не даст удалить урок с платежами.

<a href="https://github.com/FDGOD1337/tutorcrm">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/tutorcrm/main/docs/month-dark.png">
    <img alt="TutorCRM · расписание на декабрь, цвет каждого занятия соответствует ученику" src="https://raw.githubusercontent.com/FDGOD1337/tutorcrm/main/docs/month.png" width="850">
  </picture>
</a>

[Расписание на день](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/actions.png) · [История ученика](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/history.png) · [Итоги за месяц](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/period.png) · [Настройки занятий](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/settings.png)

**[Скачать TutorCRM.exe](https://github.com/FDGOD1337/tutorcrm/releases/latest/download/TutorCRM.exe)** · [Скачать пример отчёта Excel](https://github.com/FDGOD1337/tutorcrm/raw/main/docs/TutorCRM-example.xlsx) · [Версия и SHA-256](https://github.com/FDGOD1337/tutorcrm/releases/latest)

[Расписание в веб-версии](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/schedule.png) · [Мобильный вид веб-версии](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/phone.png) · [Правила учёта](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/storage.py) · [Проверка одновременных запросов](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_api.py)

## Стек и тесты

**Python · PySide6 (Qt) · FastAPI · Django · SQLite · REST API · GitHub Actions**

- **ExcelMaster.** [Проверка на двух файлах по 10 000 строк](https://github.com/FDGOD1337/excelmaster/blob/main/check_volume.py) заново открывает готовую книгу и сверяет каждый артикул и цену.
- **TutorCRM.** [Проверка интерфейса](https://github.com/FDGOD1337/tutorcrm/blob/main/check_actions.py) воспроизводит правый клик по другой строке, удаление и возврат урока. [Тесты SQLite](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_deletion.py) проверяют защиту оплаченных занятий. [GitHub Actions](https://github.com/FDGOD1337/tutorcrm/actions/runs/50962520364) запускает собранный EXE.
- **Блогикум.** В [учебном проекте на Django](https://github.com/FDGOD1337/django-sprint4) можно посмотреть [права авторов, отложенную публикацию и запросы к базе](https://github.com/FDGOD1337/django-sprint4/blob/main/blogicum/blog/views.py).

Все пять программ собираются в GitHub Actions. Перед публикацией запускается готовый EXE и проверяется его происхождение. Команда для проверки через GitHub CLI указана в README каждого проекта. Контрольные суммы SHA-256 доступны в релизах. Сертификат Windows Authenticode не используется.

## Связь

[Описать задачу на GitHub](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml). Заявка будет публичной. Используйте вымышленные примеры без личных данных и рабочих файлов. Если мы познакомились на бирже, напишите в чате заказа.
