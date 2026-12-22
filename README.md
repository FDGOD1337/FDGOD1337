# Илья Карпов · Python-разработчик

Разрабатываю веб-приложения и автоматизирую работу с таблицами, документами и фотографиями товаров. Учусь на факультете компьютерных наук и информационных технологий СГУ. Открыт к заказам и предложениям на позицию младшего Python-разработчика.

**Python · FastAPI · Django · SQLite · REST API · GitHub Actions**

## [TutorCRM](https://github.com/FDGOD1337/tutorcrm) — расписание и оплаты репетитора

Можно поставить два урока встык, но занять одно время дважды нельзя. Если за занятие стоимостью 1 500 ₽ внесли 500 ₽, остаток 1 000 ₽ появится в списке долгов. В деморежиме можно проверить оба сценария на вымышленных данных.

**[Скачать TutorCRM.exe](https://github.com/FDGOD1337/tutorcrm/releases/latest/download/TutorCRM.exe)** · [Версия и SHA-256](https://github.com/FDGOD1337/tutorcrm/releases/latest)

[Экран расписания](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/schedule.png) · [Мобильный вид](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/phone.png) · [Правила учёта](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/storage.py) · [Проверка одновременных запросов](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_api.py)

## Автоматизация

| Проект | Что делает | Пример результата | Windows x64 |
| --- | --- | --- | --- |
| [ExcelMaster](https://github.com/FDGOD1337/excelmaster) | Сверяет два прайса, обновляет цены по артикулу и выносит дубли на отдельный лист | [Скачать отчёт Excel](https://github.com/FDGOD1337/excelmaster/raw/main/demo/report.xlsx) | [ExcelMaster.exe](https://github.com/FDGOD1337/excelmaster/releases/latest/download/ExcelMaster.exe) |
| [DocFlow](https://github.com/FDGOD1337/docflow) | Заполняет акты Word из CSV с сохранением таблиц и колонтитулов | [Шаблон](https://github.com/FDGOD1337/docflow/raw/main/examples/template.docx) · [Готовый акт](https://github.com/FDGOD1337/docflow/raw/main/examples/DEMO-001.docx) | [DocFlow.exe](https://github.com/FDGOD1337/docflow/releases/latest/download/DocFlow.exe) |
| [PhotoBatch](https://github.com/FDGOD1337/photobatch) | Приводит фотографии к единому размеру без обрезки и растягивания | [До и после](https://github.com/FDGOD1337/photobatch/blob/main/preview.png) | [PhotoBatch.exe](https://github.com/FDGOD1337/photobatch/releases/latest/download/PhotoBatch.exe) |
| [FilePilot](https://github.com/FDGOD1337/filepilot) | Показывает план переименования файлов, проверяет конфликты и сохраняет журнал | [Пример CSV](https://github.com/FDGOD1337/filepilot/blob/main/demo/rename_log.csv) | [FilePilot.exe](https://github.com/FDGOD1337/filepilot/releases/latest/download/FilePilot.exe) |

Программы для Windows запускаются без установки Python. Контрольные суммы SHA-256 доступны в разделе Releases каждого проекта. Цифровой подписи у сборок нет.

## Как проверяется код

- **ExcelMaster.** [Проверка на двух файлах по 10 000 строк](https://github.com/FDGOD1337/excelmaster/blob/main/check_volume.py) заново открывает готовую книгу и сверяет каждый артикул и цену.
- **TutorCRM.** [Браузерный тест](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/browser_smoke.py) добавляет ученика, проверяет конфликт времени и проводит оплату на тестовой базе.
- **Блогикум.** В [учебном проекте на Django](https://github.com/FDGOD1337/django-sprint4) можно посмотреть [права авторов, отложенную публикацию и запросы к базе](https://github.com/FDGOD1337/django-sprint4/blob/main/blogicum/blog/views.py).

## Связь

[Задать вопрос о проекте или обсудить задачу](https://github.com/FDGOD1337/FDGOD1337/issues/new). Обсуждение публичное. Для примера достаточно нескольких вымышленных строк и описания желаемого результата.
