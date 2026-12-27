# Илья Карпов · автоматизация для бизнеса

Могу разово обработать файлы или разработать программу для регулярной работы, от сверки прайсов до учёта занятий. Ниже шесть примеров на вымышленных данных. Чтобы посмотреть результаты, устанавливать программы не нужно.

[Профиль](https://github.com/FDGOD1337) · [Описать задачу публично](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml)

[Складские резервы](#зарезервировать-товар-для-заказа) · [Сверка прайсов](#сверить-прайс-поставщика-с-каталогом) · [Акты Word](#подготовить-акты-из-таблицы) · [Фотографии](#привести-фотографии-к-одному-размеру) · [Имена файлов](#переименовать-файлы-по-правилам-каталога) · [Занятия и оплаты](#вести-расписание-и-оплаты-занятий)

Оконные программы для Windows x64 можно посмотреть без установки Python. В четырёх утилитах нажмите «Проверить на примере» и выберите папку. В TutorCRM при первом запуске открывается демонстрационная база.

[Проверка загрузок](https://github.com/FDGOD1337/FDGOD1337/actions/runs/52159569434) скачивает все шесть EXE без авторизации, сверяет контрольные суммы и проверяет содержимое примеров. Программы не подписаны сертификатом Windows Authenticode.

## Зарезервировать товар для заказа

В интернет-магазине и на складе видят один и тот же микрофон. Пока заказ `WEB-108` в резерве, на полке ещё есть один микрофон, но свободных для продажи уже нет. При отмене товар снова можно продать. При отгрузке со склада спишется одна единица.

Если в заказ входит ещё и кабель, которого нет на складе, резерв не создаётся целиком. Повторное нажатие «Отгрузить» не спишет один и тот же заказ дважды.

<a href="https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold">
  <img src="https://raw.githubusercontent.com/FDGOD1337/FDGOD1337/main/stockhold/docs/desktop.png" alt="Окно сотрудника склада с остатками и составом заказа WEB-108" width="850">
</a>

**[Скачать StockHold.exe](https://github.com/FDGOD1337/FDGOD1337/releases/download/stockhold-v1.2.0/StockHold.exe)** · [Как запустить сервер](https://github.com/FDGOD1337/FDGOD1337/tree/main/stockhold) · [Примеры для подключения магазина](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/api.md)

[Запись работы программы за 18 секунд](media/stockhold.gif). Откройте EXE, снимите резерв с заказа `WEB-108`, подтвердите предложенный новый заказ и отгрузите его. В демонстрационном режиме изменения исчезнут после закрытия окна.

Чтобы сохранить свои заказы, запустите сервер. В [окне заказа](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/reserve.png) можно задать срок ожидания оплаты, например 15 минут. Когда срок истечёт, фоновый процесс освободит товар. Активные резервы можно [найти по номеру](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/filtered.png).

Кнопка «Сверить остатки» показывает, где цифры на складе расходятся с документами. В [примере отчёта](https://github.com/FDGOD1337/FDGOD1337/blob/main/stockhold/docs/audit-mismatch.png) у стоек на одну единицу меньше, чем по документам, а в резерве числятся два лишних кабеля. Программа оставляет исправление за сотрудником. Подключение к конкретному магазину или 1С согласуем отдельно.

## Сверить прайс поставщика с каталогом

В [каталоге Excel](https://github.com/FDGOD1337/excelmaster/raw/main/demo/catalog.xlsx) шесть товаров. В [новом прайсе](https://github.com/FDGOD1337/excelmaster/blob/main/demo/supplier.csv) восемь строк, включая повторный артикул и цену «по запросу». В такой ситуации важно сохранить старые цены там, где поставщик прислал противоречивые данные.

| Артикул | В каталоге | В прайсе | В готовом файле |
| --- | ---: | ---: | --- |
| 0017 | 2 500 ₽ | 2 750 ₽ | 2 750 ₽, артикул сохранён с нулями |
| AU-02 | 990 ₽ | 790 ₽ | 790 ₽ |
| HD-10 | 650 ₽ | 590 ₽ и 690 ₽ | 650 ₽, обе цены вынесены на проверку |
| MIC-4 | 6 700 ₽ | По запросу | 6 700 ₽, нужна проверка |

В отчёте изменились две цены. На листе «На проверку» остались шесть исходных строк. Оригиналы можно сверить с отчётом.

<a href="https://github.com/FDGOD1337/excelmaster">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/excelmaster/main/docs/dark.png">
    <img alt="Сверка каталога и прайса до сохранения в Excel" src="https://raw.githubusercontent.com/FDGOD1337/excelmaster/main/docs/light.png" width="850">
  </picture>
</a>

**[Скачать готовый отчёт XLSX](https://github.com/FDGOD1337/excelmaster/raw/main/demo/report.xlsx)** · [ExcelMaster](https://github.com/FDGOD1337/excelmaster) · [Скачать ExcelMaster.exe](https://github.com/FDGOD1337/excelmaster/releases/latest/download/ExcelMaster.exe)

## Подготовить акты из таблицы

В [таблице CSV](https://github.com/FDGOD1337/docflow/blob/main/examples/data.csv) три строки. Из каждого набора данных получается отдельный документ Word. В первом акте на месте поля `{{amount}}` стоит 2600. Если два документа получили одинаковый номер или имя последнего акта уже занято, программа остановится до сохранения партии. Если не закрыта кавычка в CSV, в сообщении будет номер строки.

<a href="https://github.com/FDGOD1337/docflow">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/docflow/main/docs/dark.png">
    <img alt="Имена трёх актов и текст первого документа" src="https://raw.githubusercontent.com/FDGOD1337/docflow/main/docs/light.png" width="850">
  </picture>
</a>

**[Сравнить шаблон](https://github.com/FDGOD1337/docflow/raw/main/examples/template.docx) и [заполненный акт](https://github.com/FDGOD1337/docflow/raw/main/examples/DEMO-001.docx)** · [DocFlow](https://github.com/FDGOD1337/docflow) · [Скачать DocFlow.exe](https://github.com/FDGOD1337/docflow/releases/latest/download/DocFlow.exe)

## Привести фотографии к одному размеру

Для карточек товара нужны квадратные PNG. Снимок 1600 × 800 помещается на белый холст 1000 × 1000 с полями от 80 пикселей. Изображение займёт 840 × 420 пикселей без обрезки. Если из 25 файлов один повреждён, остальные 24 можно получить сразу. Имя проблемного файла и причину ошибки видно в CSV.

<a href="https://github.com/FDGOD1337/photobatch">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/photobatch/main/docs/dark.png">
    <img alt="До и после обработки фотографии на квадратном холсте" src="https://raw.githubusercontent.com/FDGOD1337/photobatch/main/docs/light.png" width="850">
  </picture>
</a>

**[Сравнить до и после](https://github.com/FDGOD1337/photobatch/blob/main/preview.png)** · [PhotoBatch](https://github.com/FDGOD1337/photobatch) · [Скачать PhotoBatch.exe](https://github.com/FDGOD1337/photobatch/releases/latest/download/PhotoBatch.exe)

## Переименовать файлы по правилам каталога

Перед изменением имён можно посмотреть план. Например, `camera-01.png` станет `product_0101.png`. Если имя занято, программа сообщит о конфликте. Нумерация следует порядку имён в предпросмотре. Числа сравниваются как текст, поэтому `10.jpg` идёт раньше `2.jpg`. Программа записывает план в CSV до начала работы. Для первой проверки используйте копии файлов на диске NTFS.

<a href="https://github.com/FDGOD1337/filepilot">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/filepilot/main/docs/dark.png">
    <img alt="План переименования шести файлов с исходными и новыми именами" src="https://raw.githubusercontent.com/FDGOD1337/filepilot/main/docs/light.png" width="850">
  </picture>
</a>

**[Посмотреть пример журнала](https://github.com/FDGOD1337/filepilot/blob/main/demo/rename_log.csv)** · [FilePilot](https://github.com/FDGOD1337/filepilot) · [Скачать FilePilot.exe](https://github.com/FDGOD1337/filepilot/releases/latest/download/FilePilot.exe)

## Вести расписание и оплаты занятий

В [календаре TutorCRM](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/month.png) репетитор видит расписание на месяц. Если ученик просит перенести один урок, остальные встречи серии остаются на своих местах. Стоимость можно задать за занятие или [рассчитать по часовой ставке](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/hourly.png).

**Сколько осталось получить за декабрь?** На вымышленных данных ниже репетитор провёл три занятия за 3 ч 30 мин. Начислено 4 000 ₽, поступило 3 000 ₽. В строке «Лев А.» видно, откуда взялся долг в 1 000 ₽. За урок стоимостью 1 500 ₽ ученик заплатил 500 ₽.

В расписании осталось пять уроков на 6 000 ₽. Вместе с уже проведёнными это даёт прогноз 10 000 ₽ за декабрь. Если занятие отменится, его стоимость уйдёт из прогноза.

Если остаток поступит в январе, он попадёт в январские поступления и погасит долг за декабрьский урок. Ошибку в сумме или дате можно [исправить в платежах](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/payments.png). Данные хранятся на компьютере репетитора.

<a href="https://github.com/FDGOD1337/tutorcrm">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/FDGOD1337/tutorcrm/main/docs/period-dark.png">
    <img alt="Начисления, поступления и прогноз по ученикам за месяц на вымышленных данных" src="https://raw.githubusercontent.com/FDGOD1337/tutorcrm/main/docs/period.png" width="850">
  </picture>
</a>

**[Скачать отчёт Excel](https://github.com/FDGOD1337/tutorcrm/raw/main/docs/TutorCRM-example.xlsx)** · [Скачать TutorCRM.exe](https://github.com/FDGOD1337/tutorcrm/releases/latest/download/TutorCRM.exe) · [Релиз](https://github.com/FDGOD1337/tutorcrm/releases/latest) · [Пример расписания в веб-версии](https://github.com/FDGOD1337/tutorcrm/blob/main/docs/schedule.png) · [TutorCRM](https://github.com/FDGOD1337/tutorcrm)

## Как оценить вашу задачу

Достаточно описать исходные файлы, примерный объём и желаемый результат на двух-трёх вымышленных строках. Полезно добавить один спорный случай, например повторный артикул. По нему договоримся, что программа должна сделать и как будем проверять результат.

Если вы нашли меня на бирже, напишите в чате заказа. На GitHub можно [оставить публичную заявку](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=project.yml). Не публикуйте персональные данные, рабочие файлы и ключи доступа.

Уже попробовали программу? [Оставьте отзыв](https://github.com/FDGOD1337/FDGOD1337/issues/new?template=feedback.yml). Особенно полезны примеры того, где пришлось что-то доделывать вручную.
