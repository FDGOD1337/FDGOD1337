# Илья Карпов · Python-разработчик

Разрабатываю серверные API и приложения для Windows. Ищу позицию **Junior Python Developer** и беру заказы по автоматизации. Учусь на факультете КНиИТ СГУ.

**Python · FastAPI · Django · PostgreSQL · SQLite · Docker · GitHub Actions**

**[Код и 128 тестов](https://github.com/FDGOD1337/FDGOD1337/blob/main/ENGINEERING.md)** · **[Примеры для заказчиков](https://github.com/FDGOD1337/FDGOD1337/blob/main/SERVICES.md)** · [Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml)

## [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) · резервирование товаров

На складе остался один микрофон. Восемь покупателей одновременно оформляют заказ. В [проверке через HTTP](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/race.py) один запрос получает `201`, остальные семь — `409`. После отмены товар снова доступен.

Реализовал REST API на FastAPI, блокировку строк в PostgreSQL и защиту от повторного списания. Два процесса сервера работают с одной базой. Для оператора склада сделал отдельное окно.

[Код транзакций](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/service.py) · [Параллельные тесты](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_concurrency.py) · [Проверка в Docker](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52151341591) · [Клиент Windows и сервер](https://github.com/FDGOD1337/FDGOD1337/releases/tag/stockhold-v1.0.0)

<a href="https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold">
  <img src="https://raw.githubusercontent.com/FDGOD1337/FDGOD1337/main/stockhold/docs/desktop.png" width="830" alt="StockHold. Микрофон MIC-01 уже в резерве заказа WEB-108, доступный остаток равен нулю.">
</a>

## [TutorCRM](https://github.com/FDGOD1337/tutorcrm) · расписание и учёт оплат

В демонстрационной базе у репетитора три декабрьских занятия на **4 000 ₽**, а поступило **3 000 ₽**. Из [истории ученика](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/history.png) видно, что Лев внёс 500 ₽ за урок стоимостью 1 500 ₽. Если он доплатит в январе, долг за декабрь закроется, а платёж попадёт в январские поступления.

[Итоги за месяц](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/period.png) · [Календарь](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/month.png) · [Отчёт Excel](https://github.com/FDGOD1337/tutorcrm/raw/main/docs/TutorCRM-example.xlsx) · [Версия для Windows](https://github.com/FDGOD1337/tutorcrm/releases/latest) · [Исходный код API](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/api.py)

Окно PySide6 и локальный API используют [общие правила работы с SQLite](https://github.com/FDGOD1337/tutorcrm/blob/main/tutorcrm/storage.py). При долге 1 200 ₽ из двух одновременных платежей по 800 ₽ программа примет только один. [Тест проверяет ответы API и остаток в 400 ₽](https://github.com/FDGOD1337/tutorcrm/blob/79d3c8dfe272e70194588b4f1ffbda4bdb09f31d/tests/test_api.py#L133-L154).

## Автоматизация для Windows

| Проект | Что проверяю на демонстрационных данных | Результат |
| --- | --- | --- |
| [ExcelMaster](https://github.com/FDGOD1337/excelmaster) | Два прайса по 10 000 строк. После 5 000 обновлений сверяю каждый артикул и цену | [Пример XLSX](https://github.com/FDGOD1337/excelmaster/raw/main/demo/report.xlsx) |
| [DocFlow](https://github.com/FDGOD1337/docflow) | Заполняю 100 актов из CSV и сверяю текст и таблицу в каждом DOCX | [Шаблон](https://github.com/FDGOD1337/docflow/raw/main/examples/template.docx) → [Акт](https://github.com/FDGOD1337/docflow/raw/main/examples/DEMO-001.docx) |
| [PhotoBatch](https://github.com/FDGOD1337/photobatch) | Из 25 файлов получаю 24 квадратных PNG и запись о повреждённом JPEG в отчёте | [До и после](https://github.com/FDGOD1337/photobatch/blob/main/preview.png) |
| [FilePilot](https://github.com/FDGOD1337/filepilot) | Дважды переименовываю 500 файлов и сверяю содержимое с планом и журналом | [Пример CSV](https://github.com/FDGOD1337/filepilot/blob/main/demo/rename_log.csv) |

Оконные клиенты для Windows можно посмотреть без браузера и установки Python. Для работы StockHold с заказами нужен сервер. [Проверки на Windows и Linux](https://github.com/FDGOD1337/FDGOD1337/blob/main/ENGINEERING.md#проверки-на-windows-и-linux) · [Как повторить проверки](https://github.com/FDGOD1337/FDGOD1337/blob/main/ENGINEERING.md)

**Django** · В учебном [Блогикуме](https://github.com/FDGOD1337/django-sprint4) реализовал [отложенную публикацию, проверку прав автора и подсчёт комментариев через ORM](https://github.com/FDGOD1337/django-sprint4/blob/f5c321a7e07177f712bb9e428b3d180efea29054/blogicum/blog/views.py#L17-L40).

## Связь

[Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml) · [Обсудить задачу](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml) · [Оставить отзыв](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=feedback.yml)

Формы GitHub публичные. Для личной переписки ответьте на мой отклик на площадке, где мы познакомились.
