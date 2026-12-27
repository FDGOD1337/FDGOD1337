"""StockHold desktop. Run with Python 3.11+ including Tk."""

import argparse
import os
import tkinter as tk
from queue import Empty, Queue
from threading import Thread
from tkinter import messagebox, simpledialog, ttk

from transport import Client, ClientError, order_lines

BG, INK, MUTED = "#f3f6f9", "#12263b", "#52677c"
TEAL, LIGHT, STROKE, WARN = "#007967", "#e2f5f0", "#d8e1e8", "#a14412"
STATUS = {"reserved": "В резерве", "cancelled": "Отменён", "shipped": "Отгружен"}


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
    return view


class Dashboard:
    def __init__(self, root, demo=False):
        self.root = root
        root.title("StockHold · Управление резервами")
        root.configure(bg=BG)
        root.geometry("1100x740")
        root.minsize(820, 580)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=3)
        root.rowconfigure(3, weight=2)
        self.inventory, self.orders = [], {}
        self.client, self.busy = None, False
        self.key = "" if demo else os.environ.get("STOCKHOLD_OPERATOR_KEY", "").strip()
        self.demo = not self.key
        self.mode = tk.StringVar(value="Демо" if self.demo else "Склад")
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.zoom = tk.StringVar(value="100%")
        self.metric = [tk.StringVar(value="—") for _ in range(4)]
        self.status = tk.StringVar()
        self.message = tk.StringVar()
        self.resize()
        self.header()
        self.summary()
        self.tables()
        self.note = ttk.Label(root, textvariable=self.message, style="Note.TLabel")
        self.note.grid(row=4, sticky="ew", padx=24, pady=(10, 12))
        root.bind("<F5>", lambda _: self.refresh())
        root.bind("<Control-n>", lambda _: self.new())
        root.bind("<Control-0>", self.reset_size)
        if self.demo:
            from sample import snapshot

            self.render(*snapshot())
            self.message.set(
                "Демонстрационные данные   ·   Нажмите «Войти», чтобы подключиться к локальному серверу"
            )
        self.enabled()

    def reset_size(self, event):
        self.zoom.set("100%")
        self.resize()

    def resize(self, *_):
        scale = int(self.zoom.get()[:-1]) / 100
        family = "Segoe UI" if os.name == "nt" else "Noto Sans"

        def font(px, weight="normal"):
            return family, -round(px * scale), weight

        style = self.style.configure
        style(".", font=font(14), background="white", foreground=INK)
        style("Title.TLabel", font=font(21, "bold"))
        style("Section.TLabel", font=font(17, "bold"), background=BG)
        style("Caption.TLabel", foreground=MUTED, font=font(13))
        style("Note.TLabel", foreground=MUTED, background=BG, font=font(13))
        style("Total.TLabel", font=font(24, "bold"))
        style(
            "TButton",
            padding=(11, 6),
            font=font(13, "bold"),
            borderwidth=1,
            bordercolor=STROKE,
            lightcolor="white",
            darkcolor="white",
        )
        self.style.map(
            "TButton", background=[("active", LIGHT)], foreground=[("disabled", "#7d8d9b")]
        )
        style(
            "New.TButton",
            background=TEAL,
            foreground="white",
            bordercolor=TEAL,
            darkcolor=TEAL,
            lightcolor=TEAL,
        )
        self.style.map(
            "New.TButton",
            background=[("disabled", "#7a9997"), ("active", "#005e52")],
            foreground=[("disabled", "white")],
        )
        style("TCombobox", padding=5, arrowsize=13, bordercolor=STROKE)
        self.style.map("TCombobox", fieldbackground=[("readonly", "white")])
        style("Treeview", rowheight=round(32 * scale), borderwidth=0, fieldbackground="white")
        style(
            "Treeview.Heading",
            foreground=MUTED,
            background="#eaf0f5",
            borderwidth=0,
            font=font(13, "bold"),
            padding=(6, 7),
        )
        self.style.map(
            "Treeview", background=[("selected", LIGHT)], foreground=[("selected", TEAL)]
        )

    def header(self):
        bar = tk.Frame(self.root, bg="white", padx=24, pady=13)
        bar.grid(row=0, sticky="ew")
        mark = tk.Canvas(bar, width=36, height=36, bg=TEAL, highlightthickness=0)
        mark.pack(side="left", padx=(0, 10))
        mark.create_polygon(
            18, 6, 29, 12, 29, 24, 18, 30, 7, 24, 7, 12, outline="white", fill="", width=2
        )
        mark.create_line(7, 12, 18, 18, 29, 12, fill="white", width=2)
        mark.create_line(18, 18, 18, 30, fill="white", width=2)
        ttk.Label(bar, text="StockHold", style="Title.TLabel").pack(side="left")
        ttk.Label(
            bar,
            textvariable=self.mode,
            style="Caption.TLabel",
            background=LIGHT,
            foreground=TEAL,
            padding=(10, 4),
        ).pack(side="left", padx=14)
        self.add = ttk.Button(bar, text="+  Новый резерв", command=self.new, style="New.TButton")
        self.add.pack(side="right")
        self.reload = ttk.Button(bar, text="Обновить", command=self.refresh)
        self.reload.pack(side="right", padx=8)
        self.login = ttk.Button(bar, text="Войти", command=self.sign_in)
        self.login.pack(side="right")
        zoom = ttk.Combobox(
            bar,
            width=6,
            state="readonly",
            textvariable=self.zoom,
            values=("85%", "100%", "110%", "125%"),
        )
        zoom.pack(side="right", padx=12)
        zoom.bind("<<ComboboxSelected>>", self.resize)

    def summary(self):
        row = tk.Frame(self.root, bg=STROKE)
        row.grid(row=1, sticky="ew", padx=24, pady=(18, 0))
        for i, caption in enumerate(
            ("На складе, шт.", "В резерве, шт.", "Доступно, шт.", "Активные заказы")
        ):
            row.columnconfigure(i, weight=1, uniform="metric")
            block = tk.Frame(row, bg="white", padx=16, pady=9)
            block.grid(row=0, column=i, sticky="ew", padx=(1, int(i == 3)), pady=1)
            ttk.Label(block, text=caption, style="Caption.TLabel").pack(anchor="w")
            ttk.Label(
                block,
                textvariable=self.metric[i],
                style="Total.TLabel",
                foreground=TEAL if i == 2 else INK,
            ).pack(anchor="w")

    def tables(self):
        stock = tk.Frame(self.root, bg=BG)
        stock.grid(row=2, sticky="nsew", padx=24, pady=(14, 0))
        title = tk.Frame(stock, bg=BG)
        title.pack(fill="x", pady=(0, 8))
        ttk.Label(title, text="Остатки", style="Section.TLabel").pack(side="left")
        ttk.Label(title, textvariable=self.status, style="Note.TLabel").pack(side="right")
        self.stock = table(
            stock,
            [
                ("sku", "Артикул", 116, "w"),
                ("name", "Товар", 330, "w"),
                ("total", "На складе", 120, "center"),
                ("reserved", "В резерве", 125, "center"),
                ("available", "Доступно", 126, "center"),
            ],
            5,
        )
        orders = tk.Frame(self.root, bg=BG)
        orders.grid(row=3, sticky="nsew", padx=24, pady=(14, 0))
        controls = tk.Frame(orders, bg=BG)
        controls.pack(fill="x", pady=(0, 8))
        ttk.Label(controls, text="Заказы", style="Section.TLabel").pack(side="left")
        self.ship = ttk.Button(controls, text="Отгрузить", command=lambda: self.finish("ship"))
        self.ship.pack(side="right")
        self.cancel = ttk.Button(
            controls, text="Снять резерв", command=lambda: self.finish("cancel")
        )
        self.cancel.pack(side="right", padx=8)
        self.listing = table(
            orders,
            [
                ("order", "Номер", 136, "w"),
                ("lines", "Состав заказа", 445, "w"),
                ("status", "Статус", 154, "w"),
                ("count", "Всего, шт.", 120, "center"),
            ],
            3,
        )
        self.listing.bind("<<TreeviewSelect>>", lambda _: self.enabled())
        self.listing.bind("<Return>", self.details)
        self.listing.bind("<Double-1>", self.details)

    def selected(self):
        return self.orders.get(next(iter(self.listing.selection()), None))

    def details(self, event):
        order = self.selected()
        if order:
            messagebox.showinfo(
                order["order_id"],
                STATUS[order["status"]]
                + "\n\n"
                + "\n".join(f"{r['sku']}  ×  {r['quantity']}" for r in order["lines"]),
            )

    def render(self, inventory, orders):
        self.inventory, self.orders = inventory, {r["order_id"]: r for r in orders}
        self.stock.delete(*self.stock.get_children())
        self.listing.delete(*self.listing.get_children())
        totals = [
            sum(p[field] for p in inventory) for field in ("on_hand", "reserved", "available")
        ]
        totals.append(sum(r["status"] == "reserved" for r in orders))
        for value, number in zip(self.metric, totals, strict=True):
            value.set(f"{number:,}".replace(",", " "))
        self.status.set(f"Позиций в каталоге  ·  {len(inventory)}" if inventory else "Склад пуст")
        for i, item in enumerate(inventory):
            tags = ["odd"] if i % 2 else []
            if not item["available"]:
                tags.append("empty")
            self.stock.insert(
                "",
                "end",
                tags=tags,
                values=(
                    item["sku"],
                    item["name"],
                    item["on_hand"],
                    item["reserved"],
                    item["available"],
                ),
            )
        for i, order in enumerate(orders):
            lines = order["lines"]
            state, key = order["status"], order["order_id"]
            summary = "    ·    ".join(f"{r['sku']} × {r['quantity']}" for r in lines)
            self.listing.insert(
                "",
                "end",
                iid=key,
                tags=(state, "odd" if i % 2 else "even"),
                values=(key, summary, STATUS[state], sum(r["quantity"] for r in lines)),
            )
        if orders:
            self.listing.selection_set(orders[0]["order_id"])

    def enabled(self):
        can_use = not self.busy and not self.demo
        active = self.selected()
        self.login.configure(state="disabled" if self.busy else "normal")
        self.reload.configure(state="normal" if can_use else "disabled")
        self.add.configure(
            state="normal" if can_use and self.client and self.inventory else "disabled"
        )
        for action in (self.ship, self.cancel):
            allowed = can_use and self.client and active and active["status"] == "reserved"
            action.configure(state="normal" if allowed else "disabled")

    def sign_in(self):
        value = simpledialog.askstring(
            "Подключение", "Ключ оператора для 127.0.0.1:8000", show="*", parent=self.root
        )
        if value:
            self.key = value.strip()
            self.demo = False
            self.mode.set("Склад")
            self.refresh()

    def refresh(self, mutation=None):
        if self.busy or self.demo:
            return
        if not self.key:
            self.sign_in()
            return
        self.busy = True
        self.enabled()
        self.message.set("Сохраняю изменения…" if mutation else "Обновляю остатки и заказы…")
        result = Queue()

        def request():
            try:
                connection = Client(self.key)
                notice = ""
                if mutation:
                    try:
                        order = mutation(connection)
                        notice = f"Заказ {order['order_id']} — {STATUS[order['status']].lower()}"
                    except ClientError as exc:
                        notice = str(exc)
                result.put((connection, connection.snapshot(), notice))
            except ClientError as exc:
                result.put((None, None, str(exc)))
            except Exception:
                result.put((None, None, "Не удалось прочитать ответ сервера."))

        def poll():
            try:
                connection, data, notice = result.get_nowait()
            except Empty:
                self.root.after(60, poll)
                return
            self.client, self.busy = connection, False
            if connection:
                self.render(*data)
                self.login.configure(text="Сменить ключ")
                self.note.configure(foreground=MUTED)
                hint = "F5   Обновить     ·     Ctrl+N   Создать резерв     ·     Enter   Состав заказа"
                self.message.set(notice or (hint if self.orders else "Заказов пока нет"))
            else:
                self.render([], [])
                self.login.configure(text="Войти")
                self.note.configure(foreground=WARN)
                self.status.set("Нет данных")
                for value in self.metric:
                    value.set("—")
                self.message.set(notice + (" Перед повтором проверьте заказ." if mutation else ""))
            self.enabled()

        Thread(target=request, daemon=True).start()
        self.root.after(60, poll)

    def new(self):
        if self.demo or self.busy or not self.client or not self.inventory:
            return
        form = ReserveDialog(self.root, self.inventory)
        if form.result:
            self.refresh(lambda api: api.reserve(form.result))

    def finish(self, action):
        order = self.selected()
        if not order or order["status"] != "reserved":
            return
        title = "Отгрузить заказ" if action == "ship" else "Снять резерв"
        key = order["order_id"]
        lines = "\n".join(f"{r['sku']}  ×  {r['quantity']}" for r in order["lines"])
        if messagebox.askyesno(title, f"{title} {key}?\n\n{lines}", default="no"):
            self.refresh(lambda api: api.finish(key, action))


class ReserveDialog(simpledialog.Dialog):
    def __init__(self, parent, inventory):
        self.inventory, self.fields = inventory, {}
        super().__init__(parent, "Новый резерв")

    def body(self, parent):
        ttk.Label(parent, text="Номер заказа  ·  Например, WEB-108").pack(fill="x", pady=(8, 3))
        self.key = ttk.Entry(parent)
        self.key.pack(fill="x")
        ttk.Label(parent, text="Количество по позициям", style="Caption.TLabel").pack(
            fill="x", pady=(16, 5)
        )
        box = tk.Canvas(
            parent,
            width=570,
            height=min(365, 42 * len(self.inventory)),
            highlightthickness=0,
            bg="white",
        )
        scroll = ttk.Scrollbar(parent, command=box.yview)
        scroll.pack(side="right", fill="y")
        box.pack(fill="both", expand=True)
        box.configure(yscrollcommand=scroll.set)
        rows = ttk.Frame(box)
        window = box.create_window(0, 0, window=rows, anchor="nw")
        box.bind("<Configure>", lambda e: box.itemconfigure(window, width=e.width))
        rows.bind("<Configure>", lambda _: box.configure(scrollregion=box.bbox("all")))
        for i, item in enumerate(self.inventory):
            sku = item["sku"]
            ttk.Label(rows, text=f"{sku}    {item['name']}", width=34, anchor="w").grid(
                row=i, column=0, sticky="ew", padx=5
            )
            ttk.Label(rows, text=f"из {item['available']}", style="Caption.TLabel").grid(
                row=i, column=2, padx=4
            )
            field = ttk.Entry(rows, width=8)
            field.grid(row=i, column=1, pady=6)
            field.bind("<FocusIn>", lambda e: self.reveal(box, e.widget, rows))
            self.fields[sku] = field
        rows.columnconfigure(0, weight=1)
        return self.key

    @staticmethod
    def reveal(box, field, rows):
        y = field.winfo_y()
        if not box.canvasy(0) <= y < box.canvasy(box.winfo_height() - field.winfo_height()):
            box.yview_moveto(y / max(1, rows.winfo_height()))

    def buttonbox(self):
        row = ttk.Frame(self)
        row.pack(pady=10)
        ttk.Button(row, text="Отмена", command=self.cancel).pack(side="left", padx=8)
        ttk.Button(row, text="Создать резерв", style="New.TButton", command=self.ok).pack(
            side="left"
        )
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def validate(self):
        try:
            self.result = order_lines(
                self.key.get().strip().upper(),
                {sku: entry.get().strip() for sku, entry in self.fields.items()},
            )
        except ClientError as error:
            messagebox.showwarning("Проверьте данные", str(error), parent=self)
            return False
        return True


def main():
    parser = argparse.ArgumentParser(description="Окно управления резервами StockHold")
    parser.add_argument("--demo", action="store_true", help="Открыть пример без сервера")
    parser.add_argument("--self-test", action="store_true", help="Проверить запуск окна")
    args = parser.parse_args()
    root = tk.Tk()
    dashboard = Dashboard(root, args.demo or args.self_test)
    if args.self_test:
        root.update()
        if [m.get() for m in dashboard.metric] != ["49", "8", "41", "2"]:
            raise RuntimeError("Неверный расчёт остатков")
        if len(dashboard.stock.get_children()) != 6 or not dashboard.selected():
            raise RuntimeError("Ошибка загрузки таблиц")
        root.destroy()
        return
    if not dashboard.demo:
        root.after(100, dashboard.refresh)
    root.mainloop()


if __name__ == "__main__":
    main()
