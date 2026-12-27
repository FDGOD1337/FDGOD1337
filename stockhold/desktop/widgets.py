"""Read-only warehouse dialogs and Tk table styles."""

import tkinter as tk
from datetime import datetime
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import simpledialog, ttk

from transport import AUDIT_FIELDS, AUDIT_PAGE, ClientError

BG, INK, MUTED = "#f3f6f9", "#12263b", "#52677c"
TEAL, LIGHT, STROKE, WARN = "#007967", "#e2f5f0", "#d8e1e8", "#a14412"
STATUS = {
    "reserved": "В резерве",
    "cancelled": "Отменён",
    "shipped": "Отгружен",
    "expired": "Истёк",
}


def table(parent, columns, height):
    frame = tk.Frame(parent, bg="white", highlightbackground=STROKE, highlightthickness=1)
    frame.pack(fill="both", expand=True)
    view = ttk.Treeview(
        frame, columns=[c[0] for c in columns], show="headings", selectmode="browse", height=height
    )
    scroll = ttk.Scrollbar(frame, command=view.yview)
    scroll.pack(side="right", fill="y")
    view.configure(yscrollcommand=scroll.set)
    view.pack(fill="both", expand=True)
    for key, title, width, align in columns:
        view.heading(key, text=title, anchor=align)
        view.column(key, width=width, minwidth=60, anchor=align)
    view.tag_configure("odd", background="#f7fafc")
    view.tag_configure("reserved", foreground=TEAL)
    view.tag_configure("cancelled", foreground=MUTED)
    view.tag_configure("empty", foreground=WARN)
    view.tag_configure("expired", foreground=WARN)
    return view


ALL = "Все статусы"


def visible_orders(orders, query, status):
    number = query.strip().upper()
    return [
        order
        for order in orders
        if number in order["order_id"] and (status == ALL or STATUS[order["status"]] == status)
    ]


def local_time(value):
    """Only display absolute timestamps supplied with a timezone by the server."""
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is not None:
            return stamp.astimezone().strftime("%d.%m.%Y в %H:%M:%S")
    except (ValueError, OverflowError, OSError, TypeError):
        pass
    return "Время неизвестно"


class OrderDetails(simpledialog.Dialog):
    def __init__(self, root, order, inventory, confirm=None):
        self.order = order
        self.names = {item["sku"]: item["name"] for item in inventory}
        self.confirm = confirm
        super().__init__(root, confirm or "Состав заказа")

    def body(self, parent):
        self.configure(background="white")
        parent.configure(background="white", padx=16, pady=10)
        self.order_id = self.order["order_id"]
        title = f"{self.confirm}?" if self.confirm else STATUS[self.order["status"]]
        ttk.Label(parent, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(parent, text=f"Заказ {self.order_id}", wraplength=520).pack(
            anchor="w", pady=(4, 12)
        )
        deadline = self.order.get("expires_at")
        when = "Бессрочно" if deadline is None else local_time(deadline)
        ttk.Label(
            parent, text=f"Срок резерва   ·   {when}", style="Hint.TLabel", padding=(10, 7)
        ).pack(fill="x")
        if deadline:
            ttk.Label(parent, text="Местное время компьютера", style="Caption.TLabel").pack(
                anchor="w", pady=(4, 0)
            )
        lines = self.order["lines"]
        heading = f"Состав заказа   ·   {sum(line['quantity'] for line in lines)} шт."
        ttk.Label(parent, text=heading, style="Caption.TLabel").pack(anchor="w", pady=(16, 6))
        area = ttk.Frame(parent)
        area.pack(fill="both", expand=True)
        text = tk.Text(
            area,
            width=58,
            height=min(8, max(4, len(lines) * 2)),
            wrap="word",
            background=BG,
            foreground=INK,
            font=ttk.Style(self).lookup(".", "font"),
            padx=10,
            pady=8,
            bd=0,
            highlightthickness=0,
            spacing3=4,
        )
        scroll = ttk.Scrollbar(area, command=text.yview)
        scroll.pack(side="right", fill="y")
        text.configure(yscrollcommand=scroll.set)
        text.pack(fill="both", expand=True)
        text.insert(
            "1.0",
            "\n".join(
                f"{row['sku']}   ×   {row['quantity']}     {self.names.get(row['sku'], '')}"
                for row in lines
            ),
        )
        text.configure(state="disabled")

    def buttonbox(self):
        row = ttk.Frame(self)
        row.pack(pady=(0, 15))
        close = ttk.Button(row, text="Отмена" if self.confirm else "Закрыть", command=self.cancel)
        close.pack(side="left", padx=8)
        if self.confirm:
            ttk.Button(row, text=self.confirm, command=self.ok, style="New.TButton").pack(
                side="left"
            )
        self.bind("<Escape>", self.cancel)
        self.bind("<Return>", self.cancel)

    def apply(self):
        self.result = True


def discrepancy_text(row):
    changes = []
    for field, caption in (("on_hand", "на складе"), ("reserved", "в резерве")):
        delta = row[field] - row["expected_" + field]
        if delta:
            changes.append(f"{caption} {delta:+d} шт.")
    return "   ·   ".join([row["sku"], *changes])


class AuditDialog(simpledialog.Dialog):
    """Fetch one page at a time without blocking the window or mutating stock."""

    def __init__(self, root, client):
        self.client = client
        self.pending = None
        self.offset = 0
        super().__init__(root, "Сверка остатков")

    def body(self, parent):
        self.configure(background="white")
        parent.configure(background="white", padx=14, pady=10)
        ttk.Label(parent, text="Сверка остатков", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            parent,
            text="Сравниваем склад с поставками, отгрузками и активными заказами. Данные не меняются.",
            style="Caption.TLabel",
            wraplength=735,
        ).pack(anchor="w", pady=(4, 14))
        self.banner = ttk.Label(parent, style="Hint.TLabel", padding=(10, 7), wraplength=735)
        self.banner.pack(fill="x", pady=(0, 10))
        self.report = table(
            parent,
            [
                ("sku", "Артикул", 174, "w"),
                ("on_hand", "На складе", 124, "center"),
                ("expected_on_hand", "По документам", 164, "center"),
                ("reserved", "В резерве", 132, "center"),
                ("expected_reserved", "По заказам", 145, "center"),
            ],
            6,
        )
        self.empty = ttk.Label(self.report, style="Caption.TLabel", justify="center")
        self.note = ttk.Label(parent, style="Caption.TLabel", wraplength=735)
        self.note.pack(fill="x", pady=(6, 0))
        self.report.bind("<<TreeviewSelect>>", self.show_difference)

    def show_difference(self, _event):
        current = self.report.selection()
        if current:
            row = self.rows[self.report.index(current[0])]
            self.note.configure(text=discrepancy_text(row))

    def buttonbox(self):
        row = ttk.Frame(self)
        row.pack(padx=20, pady=(0, 14), fill="x")
        self.back = ttk.Button(
            row, text="Назад", command=lambda: self.load(self.offset - AUDIT_PAGE)
        )
        self.back.pack(side="left")
        self.next = ttk.Button(
            row, text="Далее", command=lambda: self.load(self.offset + AUDIT_PAGE)
        )
        self.next.pack(side="left", padx=6)
        ttk.Button(row, text="Закрыть", command=self.cancel).pack(side="right")
        self.refresh = ttk.Button(
            row, text="Повторить сверку", command=lambda: self.load(0), style="New.TButton"
        )
        self.refresh.pack(side="right", padx=6)
        self.bind("<Escape>", self.cancel)
        self.load(0)

    def load(self, offset):
        client = self.client
        result = SimpleQueue()
        self.report.delete(*self.report.get_children())
        self.empty.place_forget()
        self.note.configure(text="Сверка доступна только для чтения.")
        self.banner.configure(text="Читаю документы склада…", foreground=TEAL, background=LIGHT)
        for button in (self.back, self.next, self.refresh):
            button.configure(state="disabled")

        def fetch():
            try:
                result.put((client.audit_page(offset), None))
            except ClientError as error:
                result.put(([], str(error)))
            except Exception:
                result.put(([], "Не удалось прочитать отчёт. Повторите сверку."))

        def poll():
            try:
                rows, error = result.get_nowait()
            except Empty:
                self.pending = self.after(60, poll)
                return
            self.pending = None
            self.offset = offset
            self.rows = rows
            self.refresh.configure(state="normal")
            if offset:
                self.back.configure(state="normal")
            if error is not None:
                self.banner.configure(text=error, foreground=WARN, background="#fff3dc")
            elif rows:
                self.banner.configure(
                    text=f"Расхождения   ·   строки {offset + 1}–{offset + len(rows)}",
                    foreground=WARN,
                    background="#fff3dc",
                )
                for index, row in enumerate(rows):
                    self.report.insert(
                        "",
                        "end",
                        tags=("odd",) if index % 2 else (),
                        values=(row["sku"], *(row[key] for key in AUDIT_FIELDS)),
                    )
                self.report.selection_set(self.report.get_children()[0])
                if len(rows) == AUDIT_PAGE:
                    self.next.configure(state="normal")
            elif offset:
                self.banner.configure(
                    text="Больше расхождений нет. Вернитесь на предыдущую страницу."
                )
            else:
                self.banner.configure(
                    text="Расхождений нет. Остатки и резервы сходятся с документами."
                )
                self.empty.configure(
                    text="Остаток на складе = поставки − отгрузки\nВ резерве = сумма позиций активных заказов"
                )
                self.empty.place(relx=0.5, rely=0.55, anchor="center")

        Thread(target=fetch, daemon=True).start()
        self.pending = self.after(60, poll)

    def destroy(self):
        if self.pending is not None:
            self.after_cancel(self.pending)
        super().destroy()
