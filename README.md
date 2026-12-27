# Илья Карпов · Python-разработчик

Ищу позицию **Junior Python Developer**. Пишу API на FastAPI и Django, работаю с PostgreSQL и SQLite. Для заказчиков автоматизирую сверку прайсов, подготовку документов и обработку файлов. Учусь на факультете КНиИТ СГУ.

**[Резюме (PDF)](https://github.com/FDGOD1337/FDGOD1337/blob/main/Ilya-Karpov-Python.pdf)** · [Код и тесты](https://github.com/FDGOD1337/FDGOD1337/blob/main/ENGINEERING.md) · [Для заказчиков](https://github.com/FDGOD1337/FDGOD1337/blob/main/SERVICES.md) · [Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml)

## [StockHold](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) · восемь заказов на последний микрофон

Два процесса FastAPI принимают восемь заказов одновременно. **Один покупатель получает резерв, семь — отказ.** После отмены микрофон снова доступен. [Результат проверки в Docker](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52158368352) можно посмотреть без установки.

В PostgreSQL блокирую товары в порядке артикулов и записываю весь заказ одной транзакцией. Повтор запроса не удваивает резерв. С пулом соединений в [тесте на 366 HTTP-запросах](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/measurement.md) сервер открыл **10 новых соединений вместо 366**. [Протокол замера](https://github.com/FDGOD1337/FDGOD1337/releases/download/stockhold-v1.2.0/pool-comparison.txt).

[Транзакции](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/stockhold/service.py) · [Тесты на PostgreSQL](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/tests/test_warehouse.py) · [Контракт API](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/api.md) · [Релиз с сервером](https://github.com/FDGOD1337/FDGOD1337/releases/tag/stockhold-v1.2.0)

<a href="https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold">
  <img src="https://raw.githubusercontent.com/FDGOD1337/FDGOD1337/main/media/stockhold.gif" width="760" alt="Сотрудник склада снимает резерв WEB-108, оформляет WEB-109 и отгружает микрофон. Остаток уменьшается с 49 до 48 единиц.">
</a>

[Попробовать на Windows x64 (.exe)](https://github.com/FDGOD1337/FDGOD1337/releases/download/stockhold-v1.2.0/StockHold.exe) · В демо можно отменить резерв и отгрузить товар без установки сервера.

## [Блогикум](https://github.com/FDGOD1337/django-sprint4) · два SQL-запроса на страницу

В учебном проекте на Django сделал ленту с отложенными публикациями и правами авторов. Для страницы из десяти постов без `select_related` понадобилось **32 SQL-запроса**, с ним — **два**. Тест на PostgreSQL и SQLite сравнивает HTML обеих страниц до последнего байта.

[Код Django ORM](https://github.com/FDGOD1337/django-sprint4/blob/main/blogicum/blog/views.py#L15-L45) · [Как измеряю запросы в pytest](https://github.com/FDGOD1337/django-sprint4/blob/main/tests/test_feed.py#L113-L137) · [Результаты тестов](https://github.com/FDGOD1337/django-sprint4/actions/runs/52158515372)

## [TutorCRM](https://github.com/FDGOD1337/tutorcrm) · оплата занятий без переплат

Репетитору должны 1 200 ₽. Если в двух окнах одновременно отправить через API по 800 ₽, приложение учтёт один платёж. Остаток долга составит **400 ₽**. Если ответ потеряется, [повтор с тем же ключом](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_payment_retries.py#L39-L63) вернёт тот же номер платежа. Сумма долга уменьшится только один раз.

[Тест двух платежей](https://github.com/FDGOD1337/tutorcrm/blob/main/tests/test_api.py#L134-L154) · [Календарь](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/month.png) · [Итоги за месяц](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/period.png) · [Приложение для Windows](https://github.com/FDGOD1337/tutorcrm/releases/latest)

## Автоматизация для бизнеса

- [ExcelMaster](https://github.com/FDGOD1337/excelmaster) проверен на двух прайсах по 10 000 строк. Спорные цены видны в [примере отчёта Excel](https://github.com/FDGOD1337/excelmaster/raw/main/demo/report.xlsx).
- [DocFlow](https://github.com/FDGOD1337/docflow) заполняет акты из CSV. В тесте проверяю содержимое всех 100 документов. Сравните [шаблон](https://github.com/FDGOD1337/docflow/raw/main/examples/template.docx) и [готовый документ Word](https://github.com/FDGOD1337/docflow/raw/main/examples/DEMO-001.docx).
- [PhotoBatch](https://github.com/FDGOD1337/photobatch) в тесте готовит для каталога 24 фотографии из 25. Повреждённый файл попадает в отчёт. [До и после](https://github.com/FDGOD1337/photobatch/blob/main/preview.png).
- [FilePilot](https://github.com/FDGOD1337/filepilot) проверен на двух проходах по 500 файлам. В [примере журнала CSV на 12 файлов](https://github.com/FDGOD1337/filepilot/blob/main/demo/rename_log.csv) видны исходные и новые имена.

Для каждой задачи есть [исходные данные, результат и версия для Windows](https://github.com/FDGOD1337/FDGOD1337/blob/main/SERVICES.md). В примерах использую вымышленные данные.

## Связь

Для личной переписки ответьте на мой отклик на площадке. Формы GitHub публичные.

[Предложить вакансию](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=job.yml) · [Обсудить задачу](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml) · [Оставить отзыв](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=feedback.yml)
