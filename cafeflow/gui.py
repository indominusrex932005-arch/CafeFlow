import secrets
import threading
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from . import __version__
from .demo import MAX_RANDOM_ORDERS, make_demo
from .experiments import compare, export_experiment, report_text, timestamp
from .scheduling import ALGORITHMS, simulate
from .storage import integer, export_input, export_result
from .models import Order
from .visuals import COLORS, timeline, gantt_svg
from .operations_gui import OperationsUI

BG = "#F5F3EE"
PAPER = "#FFFFFF"
INK = "#253A33"
MUTED = "#69756F"
GREEN = "#23654D"
PALE = "#EAF2EC"
LINE = "#DDDCD4"
GOLD = "#B1854D"


def label(parent, text, size=10, color=INK, bold=False, bg=PAPER, **kw):
    return tk.Label(parent, text=text, fg=color, bg=bg,
                    font=("Segoe UI", size, "bold" if bold else "normal"), **kw)


class App:
    def __init__(self, root, store):
        self.root, self.store = root, store
        self.result = None
        self.experiment = None
        self.revision = 0
        self.calculating = False
        self.random_count = tk.StringVar(value="300")
        self.random_seed = tk.StringVar(value="")
        self.current = "Tổng quan"
        self.pages, self.nav = {}, {}
        self.status = tk.StringVar(value="Sẵn sàng · Dữ liệu được lưu tự động trên máy này.")
        root.title("CafeFlow 2.0 • Vận hành và thực nghiệm quán cà phê")
        root.geometry("1280x820")
        root.minsize(1120, 740)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.configure_styles()
        self.build_shell()
        self.build_home()
        self.build_menu()
        self.build_orders()
        self.build_simulation()
        self.build_experiments()
        self.build_gantt()
        self.build_charts()
        self.build_progress()
        self.operations_ui = OperationsUI(self)
        self.refresh()
        self.show("Thu ngân")

    def configure_styles(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure("TFrame", background=PAPER)
        s.configure("TLabel", background=PAPER, foreground=INK, font=("Segoe UI", 10))
        s.configure("TButton", font=("Segoe UI", 10), padding=(12, 8), background=PALE, foreground=INK, borderwidth=0)
        s.map("TButton", background=[("active", "#D9E7DC")])
        s.configure("Primary.TButton", background=GREEN, foreground="white")
        s.map("Primary.TButton", background=[("active", "#194F3B"), ("disabled", "#9AAD9F")])
        s.configure("TEntry", padding=7, fieldbackground="white", foreground=INK)
        s.configure("TCombobox", padding=6, fieldbackground="white", foreground=INK)
        s.configure("TSpinbox", padding=6, foreground=INK)
        s.configure("Treeview", font=("Segoe UI", 10), rowheight=33,
                    background=PAPER, fieldbackground=PAPER, foreground=INK, borderwidth=0)
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background=PALE,
                    foreground=INK, padding=(8, 10), relief="flat")
        s.map("Treeview", background=[("selected", "#CDE1D3")], foreground=[("selected", INK)])
        s.configure("TCheckbutton", background=PAPER, font=("Segoe UI", 10), foreground=INK)
        s.configure("Vertical.TScrollbar", background=PALE, troughcolor=BG, borderwidth=0)

    def build_shell(self):
        sidebar = tk.Frame(self.root, bg=INK, width=210)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        label(sidebar, "cafe / flow", 22, "white", True, INK).pack(anchor="w", padx=24, pady=(22, 0))
        label(sidebar, "VẬN HÀNH VÀ THỰC NGHIỆM", 8, "#B8CDBF", bg=INK).pack(anchor="w", padx=24, pady=(4, 18))
        for name in ["Thu ngân", "Quầy pha chế", "Theo dõi ca", "Tổng quan", "Menu đồ uống", "Đơn hàng", "Mô phỏng", "Gantt", "Thực nghiệm", "Biểu đồ so sánh", "Hướng dẫn"]:
            button = tk.Button(sidebar, text=name, anchor="w", bd=0, relief="flat",
                               padx=18, pady=8, bg=INK, fg="#D5E2D9", activebackground=GREEN,
                               activeforeground="white", font=("Segoe UI", 11), cursor="hand2",
                               command=lambda n=name: self.show(n))
            button.pack(fill="x", padx=12, pady=2)
            self.nav[name] = button
        label(sidebar, f"BASIC PROJECT\nĐặng Đức Minh\nBản phát triển {__version__}", 9,
              "#B8CDBF", bg=INK, justify="left").pack(side="bottom", anchor="w", padx=24, pady=28)
        right = tk.Frame(self.root, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        header = tk.Frame(right, bg=BG)
        header.pack(fill="x", padx=28, pady=(25, 16))
        self.page_title = label(header, "", 23, bold=True, bg=BG)
        self.page_title.pack(side="left")
        label(header, "VẬN HÀNH 2.0 · MỘT LAPTOP", 9, GREEN, True, PALE, padx=12, pady=7).pack(side="right", pady=5)
        self.container = tk.Frame(right, bg=BG)
        tk.Label(right, textvariable=self.status, bg=BG, fg=MUTED, anchor="w",
                 font=("Segoe UI", 9)).pack(side="bottom", fill="x", padx=28, pady=(12, 15))
        self.container.pack(fill="both", expand=True, padx=28)

    def page(self, name):
        frame = tk.Frame(self.container, bg=BG)
        self.pages[name] = frame
        return frame

    def card(self, parent, **kwargs):
        return tk.Frame(parent, bg=PAPER, highlightbackground=LINE, highlightthickness=1, **kwargs)

    def show(self, name):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current = name
        self.page_title.configure(text=name)
        for n, b in self.nav.items():
            b.configure(bg=GREEN if n == name else INK, fg="white" if n == name else "#D5E2D9")
        if name in ("Thu ngân", "Quầy pha chế", "Theo dõi ca") and hasattr(self,"operations_ui"):
            self.operations_ui.refresh(force=True)

    def tree(self, parent, columns, height=12):
        holder = ttk.Frame(parent)
        holder.pack(fill="both", expand=True)
        tree = ttk.Treeview(holder, columns=[c[0] for c in columns], show="headings", height=height)
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=width, anchor="w" if key in ("drink", "name", "id") else "center", stretch=True)
        vertical = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        holder.rowconfigure(0, weight=1)
        holder.columnconfigure(0, weight=1)
        tree.tag_configure("even", background="#F6F8F4")
        return tree

    def build_home(self):
        p = self.page("Tổng quan")
        hero = self.card(p)
        hero.pack(fill="x", pady=(0, 18))
        label(hero, "Một quầy pha chế. Nhiều cách điều phối.", 21, bold=True).pack(anchor="w", padx=24, pady=(23, 9))
        label(hero, "Tạo đơn hàng, chọn thuật toán và quan sát thứ tự phục vụ trong giờ cao điểm.",
              11, MUTED, wraplength=760, justify="left").pack(anchor="w", padx=24)
        action = tk.Frame(hero, bg=PAPER)
        action.pack(anchor="w", padx=24, pady=(20, 24))
        label(action, "Số đơn", 10, MUTED).pack(side="left", padx=(0, 8))
        ttk.Entry(action, textvariable=self.random_count, width=7).pack(side="left", padx=(0, 10))
        ttk.Button(action, text="Tạo đơn ngẫu nhiên", style="Primary.TButton", command=self.load_demo).pack(side="left")
        ttk.Button(action, text="Mở mô phỏng  →", command=lambda: self.show("Mô phỏng")).pack(side="left", padx=10)
        stats = tk.Frame(p, bg=BG)
        stats.pack(fill="x", pady=(0, 18))
        self.home_stats = []
        for i, title in enumerate(["ĐỒ UỐNG TRONG MENU", "ĐƠN HÀNG ĐÃ TẠO", "TỔNG SỐ LY"]):
            c = self.card(stats)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            stats.columnconfigure(i, weight=1, uniform="stats")
            label(c, title, 9, MUTED).pack(anchor="w", padx=18, pady=(16, 4))
            v = label(c, "0", 28, GREEN, True)
            v.pack(anchor="w", padx=18, pady=(0, 15))
            self.home_stats.append(v)
        body = self.card(p)
        body.pack(fill="both", expand=True)
        label(body, "Bắt đầu trong 3 bước", 14, bold=True).pack(anchor="w", padx=24, pady=(20, 16))
        for num, title, desc in [
            ("01", "Chuẩn bị menu", "Thời gian pha được tính theo giây cho mỗi ly. Menu được lưu trên máy."),
            ("02", "Tạo dữ liệu đầu vào", "Nhập số lượng bất kỳ từ 1–5.000 để tạo đơn ngẫu nhiên, hoặc nhập CSV."),
            ("03", "Chạy và lấy kết quả", "Vào Thực nghiệm để so sánh ba thuật toán và lưu số liệu cho báo cáo.")]:
            row = tk.Frame(body, bg=PAPER)
            row.pack(fill="x", padx=24, pady=9)
            label(row, num, 15, GOLD, True).pack(side="left", anchor="n", padx=(0, 17))
            words = tk.Frame(row, bg=PAPER)
            words.pack(side="left", fill="x", expand=True)
            label(words, title, 11, bold=True).pack(anchor="w")
            label(words, desc, 10, MUTED, wraplength=690, justify="left").pack(anchor="w", pady=(2, 0))

    def build_menu(self):
        p = self.page("Menu đồ uống")
        label(p, "Quản lý thời gian pha mỗi ly và giá bán. Đơn đã tạo giữ nguyên thông tin ban đầu.",
              10, MUTED, bg=BG).pack(anchor="w", pady=(0, 16))
        panel = self.card(p)
        panel.pack(fill="both", expand=True)
        bar = tk.Frame(panel, bg=PAPER)
        bar.pack(fill="x", padx=18, pady=16)
        ttk.Button(bar, text="+ Thêm đồ uống", style="Primary.TButton", command=self.edit_drink).pack(side="left")
        ttk.Button(bar, text="Sửa đã chọn", command=self.edit_selected_drink).pack(side="left", padx=8)
        ttk.Button(bar, text="Xóa đã chọn", command=self.delete_drink).pack(side="left")
        self.menu_tree = self.tree(panel, [("id", "Mã", 65), ("name", "Đồ uống", 240),
                                          ("seconds", "Giây / ly", 130), ("price", "Giá bán (đ)", 140)])
        self.menu_tree.bind("<Double-1>", lambda e: self.edit_selected_drink())

    def build_orders(self):
        p = self.page("Đơn hàng")
        form = self.card(p)
        form.pack(fill="x", pady=(0, 15))
        label(form, "Thêm đơn hàng", 13, bold=True).pack(anchor="w", padx=18, pady=(15, 12))
        fields = tk.Frame(form, bg=PAPER)
        fields.pack(fill="x", padx=18)
        self.order_id = tk.StringVar()
        self.order_drink = tk.StringVar()
        self.order_qty = tk.StringVar(value="1")
        self.order_arrival = tk.StringVar(value="0")
        self.order_priority = tk.StringVar(value="5")
        field_defs = [("Mã đơn", self.order_id, 13), ("Đồ uống", self.order_drink, 23),
                      ("Số ly", self.order_qty, 7), ("Đến lúc (giây)", self.order_arrival, 12),
                      ("Ưu tiên (1 cao nhất)", self.order_priority, 16)]
        for i, (text, var, width) in enumerate(field_defs):
            label(fields, text, 9, MUTED).grid(row=0, column=i, sticky="w", padx=(0, 10), pady=(0, 5))
            if i == 1:
                widget = ttk.Combobox(fields, textvariable=var, state="readonly", width=width)
                self.drink_combo = widget
            else:
                widget = ttk.Entry(fields, textvariable=var, width=width)
            widget.grid(row=1, column=i, sticky="ew", padx=(0, 10))
            fields.columnconfigure(i, weight=2 if i == 1 else 1)
        lower = tk.Frame(form, bg=PAPER)
        lower.pack(fill="x", padx=18, pady=15)
        ttk.Button(lower, text="+ Thêm đơn", style="Primary.TButton", command=self.add_order).pack(side="left")
        label(lower, "Độ ưu tiên: 1 cao nhất · 10 thấp nhất. Mốc thời gian bắt đầu từ 0.",
              9, MUTED).pack(side="left", padx=15)
        generator = self.card(p)
        generator.pack(fill="x", pady=(0, 12))
        genbar = tk.Frame(generator, bg=PAPER)
        genbar.pack(fill="x", padx=16, pady=(12, 8))
        label(genbar, "Số đơn", 10, bold=True).pack(side="left", padx=(0, 8))
        ttk.Entry(genbar, textvariable=self.random_count, width=7).pack(side="left", padx=(0, 10))
        ttk.Button(genbar, text="Tạo đơn ngẫu nhiên", style="Primary.TButton", command=self.load_demo).pack(side="left")
        label(genbar, "Seed (tùy chọn)", 9, MUTED).pack(side="left", padx=(18, 8))
        ttk.Entry(genbar, textvariable=self.random_seed, width=12).pack(side="left")
        self.generation_label = label(generator, "", 9, MUTED, wraplength=790, justify="left")
        self.generation_label.pack(anchor="w", padx=16, pady=(0, 10))
        panel = self.card(p)
        panel.pack(fill="both", expand=True)
        bar = tk.Frame(panel, bg=PAPER)
        bar.pack(fill="x", padx=15, pady=13)
        for text, callback in [("Nhập CSV", self.import_orders), ("Xuất đầu vào", self.export_orders),
                               ("Nạp bản chụp", self.import_snapshot),
                               ("Xóa đã chọn", self.delete_orders), ("Xóa tất cả", self.clear_orders),
                               ("So sánh 3 thuật toán", lambda: self.show("Thực nghiệm"))]:
            ttk.Button(bar, text=text, command=callback).pack(side="left", padx=(0, 7))
        self.order_tree = self.tree(panel, [("id", "Mã đơn", 95), ("drink", "Đồ uống", 180),
                       ("qty", "Số ly", 65), ("arrival", "Đến (s)", 85),
                       ("service", "Pha riêng (s)", 110), ("priority", "Ưu tiên", 80)])

    def build_simulation(self):
        p = self.page("Mô phỏng")
        controls = self.card(p)
        controls.pack(fill="x", pady=(0, 13))
        top = tk.Frame(controls, bg=PAPER)
        top.pack(fill="x", padx=18, pady=(14, 8))
        label(top, "Thuật toán", 10, bold=True).pack(side="left", padx=(0, 12))
        self.algorithm = tk.StringVar(value=ALGORITHMS[0])
        self.algorithm_combo = ttk.Combobox(top, textvariable=self.algorithm, values=ALGORITHMS, state="readonly", width=30)
        self.algorithm_combo.pack(side="left")
        self.algorithm_combo.bind("<<ComboboxSelected>>", lambda e: self.invalidate())
        self.run_button = ttk.Button(top, text="Chạy mô phỏng", style="Primary.TButton", command=self.run_simulation)
        self.run_button.pack(side="left", padx=12)
        self.export_button = ttk.Button(top, text="Xuất kết quả CSV", command=self.export_simulation, state="disabled")
        self.export_button.pack(side="right")
        opts = tk.Frame(controls, bg=PAPER)
        opts.pack(fill="x", padx=18, pady=(3, 10))
        self.aging = tk.StringVar(value="120")
        self.factor = tk.StringVar(value="0.75")
        self.max_batch = tk.StringVar(value="4")
        self.batching = tk.BooleanVar(value=True)
        for title, var, width in [("Aging (giây)", self.aging, 7), ("Hệ số gộp", self.factor, 7), ("Đơn / mẻ tối đa", self.max_batch, 5)]:
            label(opts, title, 9, MUTED).pack(side="left", padx=(0, 6))
            ttk.Entry(opts, textvariable=var, width=width).pack(side="left", padx=(0, 18))
            var.trace_add("write", lambda *args: self.invalidate())
        ttk.Checkbutton(opts, text="Bật Batching", variable=self.batching, command=self.invalidate).pack(side="left")
        label(controls, "Aging và Batching chỉ áp dụng cho Priority. Một quầy, không ngắt đơn đang pha.",
              9, MUTED).pack(anchor="w", padx=18, pady=(0, 12))
        metrics = tk.Frame(p, bg=BG)
        metrics.pack(fill="x", pady=(0, 13))
        self.metrics = []
        for i, title in enumerate(["CHỜ TRUNG BÌNH", "HOÀN THÀNH TB", "CHỜ LÂU NHẤT", "KẾT THÚC TẠI"]):
            c = self.card(metrics)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 9, 0))
            metrics.columnconfigure(i, weight=1, uniform="metric")
            label(c, title, 8, MUTED).pack(anchor="w", padx=13, pady=(11, 3))
            value = label(c, "—", 20, GREEN, True)
            value.pack(anchor="w", padx=13, pady=(0, 10))
            self.metrics.append(value)
        legend = label(p, "Chờ = Bắt đầu − Đến  ·  TAT = Kết thúc − Đến  ·  *Ưu tiên tại lúc chọn. Các đơn cùng mẻ hoàn thành cùng lúc.",
                       9, MUTED, bg=BG, anchor="w", justify="left", wraplength=820)
        legend.pack(side="bottom", fill="x", pady=(10, 0))
        panel = self.card(p)
        panel.pack(fill="both", expand=True)
        self.result_title = label(panel, "Chọn thuật toán và chạy mô phỏng để xem kết quả.", 10, bold=True, anchor="w")
        self.result_title.pack(fill="x", padx=16, pady=12)
        self.result_tree = self.tree(panel, [("seq", "Lượt", 55), ("id", "Mã đơn", 85), ("drink", "Đồ uống", 145),
                   ("arrival", "Đến (s)", 75), ("start", "Bắt đầu", 80), ("finish", "Kết thúc", 80),
                   ("wait", "Chờ (s)", 80), ("turnaround", "TAT (s)", 85), ("effective", "Ưu tiên*", 75), ("batch", "Mẻ", 55)])

    def build_experiments(self):
        p = self.page("Thực nghiệm")
        controls = self.card(p)
        controls.pack(fill="x", pady=(0, 14))
        label(controls, "Chạy cùng dữ liệu · So sánh kết quả · Lưu bằng chứng", 13, bold=True).pack(anchor="w", padx=18, pady=(16, 8))
        self.experiment_input = label(controls, "", 10, MUTED, wraplength=790, justify="left")
        self.experiment_input.pack(anchor="w", padx=18, pady=(0, 10))
        opts = tk.Frame(controls, bg=PAPER)
        opts.pack(fill="x", padx=18, pady=(0, 10))
        for title, var, width in [("Aging (s)", self.aging, 7), ("Hệ số gộp", self.factor, 6), ("Đơn / mẻ", self.max_batch, 5)]:
            label(opts, title, 9, MUTED).pack(side="left", padx=(0, 6))
            ttk.Entry(opts, textvariable=var, width=width).pack(side="left", padx=(0, 16))
        ttk.Checkbutton(opts, text="Bật Batching", variable=self.batching, command=self.invalidate).pack(side="left")
        buttons = tk.Frame(controls, bg=PAPER)
        buttons.pack(fill="x", padx=18, pady=(0, 14))
        self.compare_button = ttk.Button(buttons, text="Chạy 3 thuật toán", style="Primary.TButton", command=self.run_experiment)
        self.compare_button.pack(side="left")
        self.export_experiment_button = ttk.Button(buttons, text="Lưu bộ kết quả báo cáo", command=self.save_experiment, state="disabled")
        self.export_experiment_button.pack(side="left", padx=10)
        ttk.Button(buttons, text="Đến phần tạo đơn", command=lambda: self.show("Đơn hàng")).pack(side="right")
        panel = self.card(p)
        panel.pack(fill="x", pady=(0, 14))
        label(panel, "Kết quả trên cùng bộ đơn · Đơn vị: giây mô phỏng", 10, bold=True).pack(anchor="w", padx=16, pady=12)
        self.comparison_tree = self.tree(panel, [("name", "Thuật toán", 220), ("wait", "Chờ TB (s)", 110),
                  ("tat", "TAT TB (s)", 110), ("max", "Chờ tối đa", 100), ("finish", "Kết thúc", 100), ("batch", "Lượt pha", 80)], height=3)
        report_panel = self.card(p)
        report_panel.pack(fill="both", expand=True)
        label(report_panel, "Nhận xét và nội dung dùng cho báo cáo", 11, bold=True).pack(anchor="w", padx=16, pady=12)
        holder = tk.Frame(report_panel, bg=PAPER)
        holder.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.report_preview = tk.Text(holder, font=("Segoe UI", 10), bg=PAPER, fg=INK, wrap="word", bd=0, height=7, padx=5, pady=4)
        scroll = ttk.Scrollbar(holder, command=self.report_preview.yview)
        scroll.pack(side="right", fill="y")
        self.report_preview.configure(yscrollcommand=scroll.set)
        self.report_preview.pack(side="left", fill="both", expand=True)
        self.set_report_preview("Tạo đơn, sau đó bấm Chạy 3 thuật toán. Kết quả và nhận xét sẽ xuất hiện ở đây.")

    def set_report_preview(self, text):
        self.report_preview.configure(state="normal")
        self.report_preview.delete("1.0", "end")
        self.report_preview.insert("1.0", text)
        self.report_preview.configure(state="disabled")

    def build_gantt(self):
        p = self.page("Gantt")
        controls = self.card(p)
        controls.pack(fill="x", pady=(0, 14))
        bar = tk.Frame(controls, bg=PAPER)
        bar.pack(fill="x", padx=16, pady=14)
        ttk.Combobox(bar, textvariable=self.algorithm, values=ALGORITHMS, state="readonly", width=29).pack(side="left")
        ttk.Button(bar, text="Chạy và vẽ Gantt", style="Primary.TButton", command=self.run_simulation).pack(side="left", padx=10)
        ttk.Button(bar, text="Xuất SVG", command=self.save_gantt).pack(side="right")
        options = tk.Frame(controls, bg=PAPER)
        options.pack(fill="x", padx=16, pady=(0, 12))
        label(options, "Phóng to", 9, MUTED).pack(side="left")
        self.zoom = tk.DoubleVar(value=1)
        ttk.Scale(options, variable=self.zoom, from_=1, to=12, command=lambda _: self.draw_gantt()).pack(side="left", fill="x", expand=True, padx=12)
        ttk.Button(options, text="Ví dụ 5 đơn", command=self.load_example).pack(side="right")
        panel = self.card(p)
        panel.pack(fill="both", expand=True)
        self.gantt_hint = tk.StringVar(value="Chạy một thuật toán để xem Gantt. Bấm vào khối để xem đơn và thời điểm.")
        tk.Label(panel, textvariable=self.gantt_hint, bg=PAPER, fg=INK, font=("Segoe UI", 10), wraplength=790, justify="left", anchor="w").pack(fill="x", padx=16, pady=15)
        self.gantt_canvas = tk.Canvas(panel, bg=PAPER, highlightthickness=0, height=230)
        self.gantt_canvas.pack(fill="both", expand=True, padx=12)
        scroll = ttk.Scrollbar(panel, orient="horizontal", command=self.gantt_canvas.xview)
        scroll.pack(fill="x", padx=12, pady=(0, 15))
        self.gantt_canvas.configure(xscrollcommand=scroll.set)
        self.gantt_canvas.bind("<Configure>", lambda _: self.draw_gantt())
        playback = self.card(p)
        playback.pack(fill="x", pady=(14, 0))
        row = tk.Frame(playback, bg=PAPER)
        row.pack(fill="x", padx=16, pady=12)
        ttk.Button(row, text="Phát / Dừng", command=self.toggle_play).pack(side="left")
        ttk.Button(row, text="Về đầu", command=self.reset_play).pack(side="left", padx=8)
        label(row, "Tốc độ (giây / giây thật)", 9, MUTED).pack(side="left", padx=(15, 8))
        self.play_speed = tk.StringVar(value="300")
        ttk.Combobox(row, textvariable=self.play_speed, values=["1", "60", "300", "1000"], state="readonly", width=7).pack(side="left")
        self.play_time = tk.DoubleVar(value=0)
        self.time_slider = ttk.Scale(playback, variable=self.play_time, from_=0, to=1, command=lambda _: self.update_play())
        self.time_slider.pack(fill="x", padx=16, pady=(0, 10))
        self.play_label = label(playback, "Đồng hồ mô phỏng: 0 s", 10, MUTED, wraplength=790, justify="left")
        self.play_label.pack(anchor="w", padx=16, pady=(0, 12))
        self.playing, self.play_job = False, None

    def draw_gantt(self):
        if not hasattr(self, "gantt_canvas"):
            return
        c = self.gantt_canvas
        c.delete("all")
        if self.result is None:
            c.create_text(28, 60, anchor="w", text="Chưa có kết quả cho dữ liệu hiện tại.", fill=MUTED, font=("Segoe UI", 12))
            return
        viewport = max(c.winfo_width(), 760)
        total = max(self.result.finish, 1)
        width = (viewport - 80) * self.zoom.get()
        self.gantt_scale = width / total
        c.configure(scrollregion=(0, 0, width + 80, 240))
        c.create_text(35, 28, anchor="w", text=f"{self.result.algorithm} · {len(self.result.rows)} đơn · trục thời gian theo giây", fill=INK, font=("Segoe UI", 11, "bold"))
        for tick in range(11):
            x = 35 + width * tick / 10
            c.create_line(x, 65, x, 155, fill=LINE)
            c.create_text(x, 177, text=str(round(total * tick / 10)), fill=MUTED, font=("Segoe UI", 9))
        for index, (start, finish, ids, title) in enumerate(timeline(self.result)):
            a, b = 35 + start * self.gantt_scale, 35 + finish * self.gantt_scale
            tag = f"segment_{index}"
            color = COLORS[index % len(COLORS)] if ids else "#E4E6E2"
            c.create_rectangle(a, 85, b, 145, fill=color, outline="white", width=.5, tags=tag)
            if b - a > 56:
                text = ids[0] + (f" +{len(ids)-1}" if len(ids) > 1 else "") if ids else "Rảnh"
                c.create_text((a+b)/2, 115, text=text, fill="white" if ids else INK, font=("Segoe UI", 9), tags=tag)
            hint = f"{title} | Bắt đầu {start} s | Kết thúc {finish} s | Thời lượng {finish-start} s"
            c.tag_bind(tag, "<Button-1>", lambda e, text=hint: self.gantt_hint.set(text))
        self.update_play()

    def update_play(self):
        if not hasattr(self, "play_time") or self.result is None:
            return
        t = min(self.play_time.get(), self.result.finish)
        active = next((s for s in self.result.segments if s.start <= t < s.finish), None)
        completed = sum(len(s.order_ids) for s in self.result.segments if s.finish <= t)
        state = ", ".join(active.order_ids) if active else ("Hoàn tất" if t >= self.result.finish else "Quầy rảnh")
        self.play_label.configure(text=f"Đồng hồ: {t:,.0f} s · Hoàn tất {completed}/{len(self.result.rows)} đơn · {state}")
        c = self.gantt_canvas
        c.delete("playhead")
        x = 35 + t * getattr(self, "gantt_scale", 1)
        c.create_line(x, 62, x, 154, fill="#A63039", width=3, tags="playhead")

    def toggle_play(self):
        if self.result is None:
            return
        self.playing = not self.playing
        if self.playing:
            if self.play_time.get() >= self.result.finish:
                self.play_time.set(0)
            self.tick_play()

    def tick_play(self):
        if self.play_job:
            self.root.after_cancel(self.play_job)
            self.play_job = None
        if not self.playing or self.result is None:
            return
        self.play_time.set(min(self.result.finish, self.play_time.get() + float(self.play_speed.get()) / 10))
        self.update_play()
        if self.play_time.get() < self.result.finish:
            self.play_job = self.root.after(100, self.tick_play)
        else:
            self.playing = False

    def reset_play(self):
        self.playing = False
        self.play_time.set(0)
        self.update_play()

    def save_gantt(self):
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Lưu biểu đồ Gantt", initialfile="gantt.svg", defaultextension=".svg", filetypes=[("SVG", "*.svg")])
        if path:
            try:
                Path(path).write_text(gantt_svg(self.result), encoding="utf-8")
                self.status.set("Đã lưu biểu đồ: " + path)
            except OSError as exc:
                self.error(exc)

    def build_charts(self):
        p = self.page("Biểu đồ so sánh")
        bar = self.card(p)
        bar.pack(fill="x", pady=(0, 15))
        row = tk.Frame(bar, bg=PAPER)
        row.pack(fill="x", padx=16, pady=14)
        self.chart_metric = tk.StringVar(value="Chờ trung bình")
        combo = ttk.Combobox(row, textvariable=self.chart_metric, state="readonly", width=28,
            values=["Chờ trung bình", "Turnaround trung bình", "Chờ lâu nhất", "Hoàn tất toàn bộ"])
        combo.pack(side="left")
        combo.bind("<<ComboboxSelected>>", lambda _: self.draw_comparison())
        ttk.Button(row, text="Chạy so sánh", style="Primary.TButton", command=self.run_experiment).pack(side="left", padx=12)
        ttk.Button(row, text="Lưu bộ kết quả", command=self.save_experiment).pack(side="right")
        self.chart_canvas = tk.Canvas(p, bg=PAPER, highlightbackground=LINE, highlightthickness=1)
        self.chart_canvas.pack(fill="both", expand=True)
        self.chart_canvas.bind("<Configure>", lambda _: self.draw_comparison())

    def draw_comparison(self):
        if not hasattr(self, "chart_canvas"):
            return
        c = self.chart_canvas
        c.delete("all")
        if self.experiment is None:
            c.create_text(35, 60, anchor="w", text="Chạy so sánh trên dữ liệu hiện tại để xem biểu đồ.", fill=MUTED, font=("Segoe UI", 12))
            return
        field = {"Chờ trung bình":"average_wait", "Turnaround trung bình":"average_turnaround", "Chờ lâu nhất":"max_wait", "Hoàn tất toàn bộ":"finish"}[self.chart_metric.get()]
        values = [getattr(r, field) for r in self.experiment.results]
        maximum = max(max(values), 1)
        width = max(c.winfo_width(), 760)
        usable = width - 360
        c.create_text(28, 35, anchor="w", text=f"{self.chart_metric.get()} · {len(self.experiment.orders)} đơn · giây mô phỏng", fill=INK, font=("Segoe UI", 14, "bold"))
        for i, (result, value) in enumerate(zip(self.experiment.results, values)):
            y = 110 + i * 125
            name = ["FCFS", "SJF", "Priority + Aging\n+ Batching"][i]
            c.create_text(28, y+27, anchor="w", text=name, fill=INK, font=("Segoe UI", 11))
            length = value/maximum*usable
            c.create_rectangle(230, y, 230+length, y+55, fill=COLORS[i], outline="")
            c.create_text(242+length, y+27, anchor="w", text=f"{value:,.2f}", fill=INK, font=("Segoe UI", 10, "bold"))
        c.create_text(28, 515, anchor="w", text="Các cột dùng cùng tỷ lệ và cùng bộ đầu vào. Chỉ số thấp hơn là tốt hơn trong biểu đồ này.", fill=MUTED, font=("Segoe UI", 9))

    def build_progress(self):
        p = self.page("Hướng dẫn")
        panel = self.card(p)
        panel.pack(fill="both", expand=True)
        label(panel, "CafeFlow 1.0 và hướng dẫn trình bày", 18, bold=True).pack(anchor="w", padx=24, pady=(23, 10))
        label(panel, "Mô phỏng một quầy pha chế, ba chính sách lập lịch và bằng chứng thực nghiệm có thể tái lập.",
              10, MUTED, wraplength=780, justify="left").pack(anchor="w", padx=24, pady=(0, 15))
        for period, state, desc in [
            ("Bước 1", "DỮ LIỆU", "Xem menu, nhập số đơn 300 và seed 24020001 để chạy lại bộ minh họa."),
            ("Bước 2", "MÔ PHỎNG", "Chạy từng thuật toán, xem thời gian chờ, Turnaround và thứ tự thực hiện."),
            ("Bước 3", "GANTT", "Vẽ Gantt, phóng to, bấm vào khối và phát đồng hồ mô phỏng."),
            ("Bước 4", "SO SÁNH", "Chạy 3 thuật toán trên cùng đầu vào rồi xem biểu đồ và nhận xét."),
            ("Bước 5", "LƯU KẾT QUẢ", "Xuất bộ kết quả, SVG và bản chụp đầu vào. Nạp lại bằng nút Nạp bản chụp."),
            ("Lưu ý", "GIẢ ĐỊNH", "Hệ số Batching là giả định mô hình. Kết quả không mặc định Priority tốt hơn SJF.")]:
            row = tk.Frame(panel, bg=PAPER)
            row.pack(fill="x", padx=24, pady=9)
            label(row, period, 11, bold=True, width=11, anchor="w").pack(side="left", anchor="n")
            label(row, state, 8, GREEN if state == "ĐÃ CÓ" else MUTED, True,
                  width=12, anchor="w").pack(side="left", anchor="n", padx=(0, 12), pady=3)
            label(row, desc, 10, MUTED, wraplength=580, justify="left", anchor="w").pack(side="left", fill="x", expand=True)
        label(panel, "Giả định mô phỏng", 12, bold=True).pack(anchor="w", padx=24, pady=(16, 7))
        label(panel, "Một quầy pha chế. Thời gian nguyên theo giây. Ưu tiên từ 1 (cao) đến 10 (thấp).\n"
                     "Batching chỉ gom đơn cùng đồ uống đã đến, trong giới hạn số đơn mỗi mẻ.\n"
                     "Thời gian mẻ = làm tròn lên [giây/ly × (1 + (số ly − 1) × hệ số gộp)].\n"
                     "Hệ số gộp là giả định cần kiểm chứng; kết quả không mặc định thuật toán nào luôn tốt hơn.",
              10, MUTED, justify="left", wraplength=800).pack(anchor="w", padx=24)

    def refresh(self):
        drinks, orders = self.store.drinks(), self.store.orders()
        for tree in (self.menu_tree, self.order_tree):
            tree.delete(*tree.get_children())
        for i, d in enumerate(drinks):
            self.menu_tree.insert("", "end", iid=str(d.id), values=(d.id, d.name, d.seconds, f"{d.price:,}".replace(",", ".")), tags=("even",) if i % 2 == 0 else ())
        for i, o in enumerate(orders):
            self.order_tree.insert("", "end", iid=o.id, values=(o.id, o.drink_name, o.quantity, o.arrival, o.service, o.priority), tags=("even",) if i % 2 == 0 else ())
        self.drink_map = {f"#{d.id} · {d.name}": d.id for d in drinks}
        self.drink_combo.configure(values=list(self.drink_map))
        if self.order_drink.get() not in self.drink_map:
            self.order_drink.set(next(iter(self.drink_map), ""))
        used = {o.id for o in orders}
        n = len(orders) + 1
        while f"CF{n:03}" in used:
            n += 1
        self.order_id.set(f"CF{n:03}")
        for widget, value in zip(self.home_stats, (len(drinks), len(orders), sum(o.quantity for o in orders))):
            widget.configure(text=str(value))
        generation = self.store.generation_info()
        provenance = f"Bộ {len(orders)} đơn · Seed: {generation['seed']} · Đến trong 0–2.400 giây." if generation else "Để trống Seed để sinh bộ mới; nhập lại Seed để tái lập. Cho phép 1–5.000 đơn."
        self.generation_label.configure(text=provenance)
        self.experiment_input.configure(text=f"{len(orders)} đơn · {sum(o.quantity for o in orders)} ly. " +
                   (f"Seed {generation['seed']}. " if generation else "Đầu vào hiện tại. ") +
                   "Tham số dùng chung với màn hình Mô phỏng; chỉ áp dụng cho Priority.")
        self.invalidate()

    def invalidate(self):
        self.revision += 1
        self.result = None
        if not hasattr(self, "result_tree"):
            return
        self.result_tree.delete(*self.result_tree.get_children())
        for metric in self.metrics:
            metric.configure(text="—")
        self.result_title.configure(text="Chọn thuật toán và chạy mô phỏng để xem kết quả.")
        self.export_button.configure(state="disabled")
        if hasattr(self, "gantt_canvas"):
            self.playing = False
            self.draw_gantt()
        self.experiment = None
        if hasattr(self, "comparison_tree"):
            self.comparison_tree.delete(*self.comparison_tree.get_children())
            self.export_experiment_button.configure(state="disabled")
            self.set_report_preview("Chưa có kết quả cho dữ liệu và tham số hiện tại. Bấm Chạy 3 thuật toán để thực nghiệm.")
            self.draw_comparison()

    def error(self, exc):
        messagebox.showerror("Chưa thực hiện được", str(exc), parent=self.root)

    def selected_drink(self):
        ids = self.menu_tree.selection()
        if not ids:
            messagebox.showinfo("Chọn đồ uống", "Hãy chọn một đồ uống trong bảng.", parent=self.root)
            return None
        return next(d for d in self.store.drinks() if d.id == int(ids[0]))

    def edit_selected_drink(self):
        d = self.selected_drink()
        if d:
            self.edit_drink(d)

    def edit_drink(self, drink=None):
        dialog = tk.Toplevel(self.root)
        dialog.title("Sửa đồ uống" if drink else "Thêm đồ uống")
        dialog.configure(bg=PAPER)
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        vars_ = []
        for i, (title, value) in enumerate([("Tên đồ uống", drink.name if drink else ""),
                    ("Thời gian pha mỗi ly (giây)", drink.seconds if drink else 90),
                    ("Giá bán (đồng)", drink.price if drink else 30000)]):
            label(dialog, title, 10).grid(row=i*2, column=0, sticky="w", padx=24, pady=(16, 5))
            var = tk.StringVar(value=str(value))
            entry = ttk.Entry(dialog, textvariable=var, width=43)
            entry.grid(row=i*2+1, column=0, padx=24, sticky="ew")
            if i == 0:
                entry.focus_set()
            vars_.append(var)

        def save():
            try:
                self.store.save_drink(*(v.get() for v in vars_), drink.id if drink else None)
                dialog.destroy()
                self.refresh()
                self.status.set("Đã lưu đồ uống. Đơn đã tạo giữ nguyên thông tin ban đầu.")
            except ValueError as exc:
                messagebox.showerror("Kiểm tra thông tin", str(exc), parent=dialog)

        ttk.Button(dialog, text="Lưu đồ uống", style="Primary.TButton", command=save).grid(row=6, column=0, sticky="ew", padx=24, pady=22)
        dialog.bind("<Return>", lambda e: save())
        dialog.bind("<Escape>", lambda e: dialog.destroy())

    def delete_drink(self):
        d = self.selected_drink()
        if d and messagebox.askyesno("Xóa đồ uống", f"Xóa {d.name} khỏi menu?\nĐơn đã tạo vẫn giữ nguyên.", parent=self.root):
            self.store.delete_drink(d.id)
            self.refresh()
            self.status.set(f"Đã xóa {d.name} khỏi menu.")

    def add_order(self):
        try:
            if self.order_drink.get() not in self.drink_map:
                raise ValueError("Hãy thêm và chọn đồ uống trong menu.")
            order = self.store.make_order(self.order_id.get(), self.drink_map[self.order_drink.get()],
                       self.order_qty.get(), self.order_arrival.get(), self.order_priority.get())
            self.store.add_order(order)
            self.refresh()
            self.status.set(f"Đã thêm đơn {order.id}.")
        except ValueError as exc:
            self.error(exc)

    def delete_orders(self):
        ids = self.order_tree.selection()
        if not ids:
            return
        if messagebox.askyesno("Xóa đơn", f"Xóa {len(ids)} đơn đã chọn?", parent=self.root):
            self.store.remove_orders(ids)
            self.refresh()
            self.status.set(f"Đã xóa {len(ids)} đơn.")

    def clear_orders(self):
        if self.store.orders() and messagebox.askyesno("Xóa tất cả", "Xóa toàn bộ đơn hàng hiện tại?", parent=self.root):
            self.store.clear_orders()
            self.refresh()
            self.status.set("Đã xóa toàn bộ đơn hàng.")

    def load_demo(self):
        try:
            count = integer(self.random_count.get(), "Số đơn ngẫu nhiên", 1, MAX_RANDOM_ORDERS)
            seed = integer(self.random_seed.get(), "Seed", 0, 2147483647) if self.random_seed.get().strip() else secrets.randbelow(2147483648)
            demo = make_demo(self.store, count=count, seed=seed)
            if self.store.orders() and not messagebox.askyesno("Thay dữ liệu đầu vào",
                    f"Thay toàn bộ đơn hiện tại bằng {count} đơn ngẫu nhiên?\nBạn có thể xuất CSV trước để giữ bản sao.", parent=self.root):
                return
            self.store.replace_orders(demo, {"seed": seed, "count": count, "generated_at": timestamp(),
                                      "generator_version": 1, "arrival_window_s": 2400})
            self.refresh()
            self.status.set(f"Đã tạo {count} đơn ngẫu nhiên · Seed {seed}. Vào Thực nghiệm để chạy và lưu kết quả.")
            self.show("Đơn hàng")
        except ValueError as exc:
            self.error(exc)

    def import_orders(self):
        path = filedialog.askopenfilename(title="Nhập đơn từ CSV", filetypes=[("CSV UTF-8", "*.csv")], parent=self.root)
        if path:
            try:
                count = self.store.import_csv(path)
                self.refresh()
                self.status.set(f"Đã nhập thêm {count} đơn từ {Path(path).name}.")
            except (ValueError, OSError, UnicodeError) as exc:
                self.error(exc)

    def import_snapshot(self):
        path = filedialog.askopenfilename(parent=self.root, title="Nạp input_snapshot.json", filetypes=[("JSON", "*.json")])
        if path:
            try:
                values = json.loads(Path(path).read_text(encoding="utf-8-sig"))
                if not isinstance(values, list) or not 1 <= len(values) <= MAX_RANDOM_ORDERS:
                    raise ValueError("Bản chụp cần có 1–5.000 đơn.")
                orders = [Order(**v) for v in values]
                simulate(orders, "FCFS")
                if any(type(o.drink_id) is not int or o.drink_id < 1 or not isinstance(o.drink_name, str) or len(o.drink_name)>80 for o in orders):
                    raise ValueError("Tên hoặc mã đồ uống trong bản chụp không hợp lệ.")
                if self.store.orders() and not messagebox.askyesno("Thay dữ liệu", f"Thay đầu vào hiện tại bằng {len(orders)} đơn trong bản chụp?", parent=self.root):
                    return
                self.store.replace_orders(orders)
                self.refresh()
                self.status.set(f"Đã nạp đúng bản chụp {len(orders)} đơn, giữ nguyên thời gian pha và thứ tự đầu vào.")
            except (ValueError, OSError, TypeError) as exc:
                self.error(exc)

    def load_example(self):
        if self.store.orders() and not messagebox.askyesno("Ví dụ kiểm chứng", "Thay đầu vào hiện tại bằng ví dụ 5 đơn để giải thích Gantt?", parent=self.root):
            return
        orders = [Order("A",1,"Cà phê",60,1,0,5),Order("B",2,"Latte",180,1,0,2),
                  Order("C",1,"Cà phê",60,1,20,8),Order("D",3,"Trà",90,1,70,3),Order("E",1,"Cà phê",60,1,100,5)]
        self.store.replace_orders(orders)
        self.refresh()
        self.show("Gantt")
        self.run_simulation()

    def export_orders(self):
        path = filedialog.asksaveasfilename(title="Xuất dữ liệu đầu vào", defaultextension=".csv", initialfile="cafeflow_orders.csv", filetypes=[("CSV UTF-8", "*.csv")], parent=self.root)
        if path:
            try:
                export_input(path, self.store.orders())
                self.status.set("Đã xuất dữ liệu đầu vào: " + path)
            except OSError as exc:
                self.error(exc)

    def run_simulation(self):
        try:
            orders = self.store.orders()
            if not orders:
                raise ValueError("Chưa có đơn hàng. Hãy nhập số lượng và bấm Tạo đơn ngẫu nhiên.")
            is_priority = self.algorithm.get() == ALGORITHMS[2]
            aging = integer(self.aging.get(), "Chu kỳ Aging", 1, 86400) if is_priority else 120
            max_batch = integer(self.max_batch.get(), "Số đơn mỗi mẻ", 1, 20) if is_priority and self.batching.get() else 4
            try:
                factor = float(self.factor.get().replace(",", ".")) if is_priority and self.batching.get() else 1.0
            except ValueError:
                raise ValueError("Hệ số gộp phải là số lớn hơn 0 và không vượt quá 1.") from None
            algorithm, batching = self.algorithm.get(), self.batching.get()
            self.start_calculation(lambda: simulate(orders, algorithm, aging, batching, factor, max_batch), self.display_simulation)
        except ValueError as exc:
            self.error(exc)

    def run_experiment(self):
        try:
            aging = integer(self.aging.get(), "Chu kỳ Aging", 1, 86400)
            max_batch = integer(self.max_batch.get(), "Số đơn mỗi mẻ", 1, 20) if self.batching.get() else 4
            try:
                factor = float(self.factor.get().replace(",", ".")) if self.batching.get() else 1.0
            except ValueError:
                raise ValueError("Hệ số gộp phải là số lớn hơn 0 và không vượt quá 1.") from None
            orders, generation = self.store.orders(), self.store.generation_info()
            batching = self.batching.get()
            self.start_calculation(lambda: compare(orders, aging, batching, factor, max_batch, generation), self.display_experiment)
        except ValueError as exc:
            self.error(exc)

    def start_calculation(self, job, on_success):
        if self.calculating:
            return
        self.calculating = True
        revision = self.revision
        outcome = {}
        self.run_button.configure(state="disabled")
        self.compare_button.configure(state="disabled")
        self.status.set("Đang tính kết quả trên dữ liệu hiện tại… Bạn vẫn có thể xem các màn hình khác.")

        def work():
            try:
                outcome["result"] = job()
            except Exception as exc:
                outcome["error"] = exc

        def poll():
            if worker.is_alive():
                self.root.after(60, poll)
                return
            self.calculating = False
            self.run_button.configure(state="normal")
            self.compare_button.configure(state="normal")
            if revision != self.revision:
                self.status.set("Dữ liệu hoặc tham số đã đổi trong lúc tính. Hãy chạy lại để lấy kết quả mới.")
            elif "error" in outcome:
                self.status.set("Chưa chạy được. Kiểm tra dữ liệu và tham số.")
                self.error(outcome["error"])
            else:
                on_success(outcome["result"])

        # The worker receives immutable order snapshots; SQLite and Tk are only
        # accessed on the UI thread. A revision check rejects stale results.
        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        self.root.after(60, poll)

    def display_simulation(self, result):
        self.result = result
        self.result_tree.delete(*self.result_tree.get_children())
        for i, r in enumerate(result.rows):
            self.result_tree.insert("", "end", values=(i+1, r.order.id, r.order.drink_name,
                r.order.arrival, r.start, r.finish, r.waiting, r.turnaround, r.effective_priority, r.batch),
                tags=("even",) if i % 2 == 0 else ())
        values = (result.average_wait, result.average_turnaround, result.max_wait, result.finish)
        for i, (widget, value) in enumerate(zip(self.metrics, values)):
            widget.configure(text=(f"{value:,.1f}" if i < 2 else f"{value:,}") + " s")
        self.result_title.configure(text=f"{result.algorithm}  ·  {len(result.rows)} đơn  ·  {len(result.segments)} lượt pha")
        self.export_button.configure(state="normal")
        self.time_slider.configure(to=max(result.finish, 1))
        self.play_time.set(0)
        self.playing = False
        self.draw_gantt()
        self.status.set("Mô phỏng hoàn tất. Đây là thời gian mô phỏng, không cần chờ pha theo thời gian thực.")

    def display_experiment(self, experiment):
        self.experiment = experiment
        self.comparison_tree.delete(*self.comparison_tree.get_children())
        for i, r in enumerate(experiment.results):
            self.comparison_tree.insert("", "end", values=(r.algorithm, f"{r.average_wait:,.2f}",
                f"{r.average_turnaround:,.2f}", f"{r.max_wait:,}", f"{r.finish:,}", len(r.segments)), tags=("even",) if i % 2 == 0 else ())
        self.set_report_preview(report_text(experiment))
        self.export_experiment_button.configure(state="normal")
        self.draw_comparison()
        self.status.set(f"Đã chạy đủ 3 thuật toán trên cùng {len(experiment.orders)} đơn. Có thể lưu bộ kết quả cho báo cáo.")

    def save_experiment(self):
        if self.experiment is None:
            return
        parent = filedialog.askdirectory(title="Chọn nơi lưu bộ kết quả báo cáo", parent=self.root)
        if parent:
            try:
                stamp = self.experiment.created_at.replace("-", "").replace(":", "").split("+")[0].replace("T", "_")
                name = f"CafeFlow_{len(self.experiment.orders)}_don_{stamp}"
                folder = Path(parent) / name
                number = 2
                while folder.exists():
                    folder = Path(parent) / f"{name}_{number}"
                    number += 1
                export_experiment(folder, self.experiment)
                self.status.set("Đã lưu bộ kết quả: " + str(folder))
                messagebox.showinfo("Đã lưu kết quả", f"Đã lưu đầu vào, kết quả chi tiết, bảng so sánh và nhận xét:\n{folder}", parent=self.root)
            except OSError as exc:
                self.error(exc)

    def export_simulation(self):
        if self.result is None:
            return
        path = filedialog.asksaveasfilename(title="Xuất kết quả mô phỏng", initialfile="cafeflow_result.csv", defaultextension=".csv", filetypes=[("CSV UTF-8", "*.csv")], parent=self.root)
        if path:
            try:
                export_result(path, self.result)
                self.status.set("Đã xuất kết quả: " + path)
            except OSError as exc:
                self.error(exc)

    def close(self):
        if hasattr(self,"operations_ui"):
            self.operations_ui.close()
        self.store.close()
        self.root.destroy()
