import csv
import os
import sqlite3
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_NAME = "物料管理系统"


def data_directory():
    """Use a per-user writable directory, including when packaged as an EXE."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    path = Path(base) / "MMSC"
    path.mkdir(parents=True, exist_ok=True)
    return path


DB_PATH = data_directory() / "materials.db"


class MaterialsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1120x700")
        self.minsize(900, 560)
        self.selected_id = None
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="就绪")
        self._init_db()
        self._build_ui()
        self.refresh()

    def _connect(self):
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self):
        with self._connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS materials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT '',
                    unit TEXT NOT NULL DEFAULT '件',
                    quantity REAL NOT NULL DEFAULT 0 CHECK(quantity >= 0),
                    minimum REAL NOT NULL DEFAULT 0 CHECK(minimum >= 0),
                    location TEXT NOT NULL DEFAULT '',
                    remark TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS movements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    material_id INTEGER NOT NULL REFERENCES materials(id) ON DELETE RESTRICT,
                    movement_type TEXT NOT NULL CHECK(movement_type IN ('入库', '出库')),
                    amount REAL NOT NULL CHECK(amount > 0),
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
            """)

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=27)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 9, "bold"))

        header = ttk.Frame(self, padding=(14, 12, 14, 6))
        header.pack(fill="x")
        ttk.Label(header, text=APP_NAME, font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")
        ttk.Label(header, text="管理物料档案、库存收发与库存预警", foreground="#666").pack(side="left", padx=14, pady=(7, 0))

        actions = ttk.Frame(self, padding=(14, 6))
        actions.pack(fill="x")
        ttk.Button(actions, text="新增物料", command=self.add_material).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="编辑档案", command=self.edit_material).pack(side="left", padx=6)
        ttk.Button(actions, text="入库", command=lambda: self.move_stock("入库")).pack(side="left", padx=6)
        ttk.Button(actions, text="出库", command=lambda: self.move_stock("出库")).pack(side="left", padx=6)
        ttk.Button(actions, text="删除物料", command=self.delete_material).pack(side="left", padx=6)
        ttk.Button(actions, text="导出 CSV", command=self.export_csv).pack(side="right")
        ttk.Button(actions, text="刷新", command=self.refresh).pack(side="right", padx=6)

        search = ttk.Frame(self, padding=(14, 4, 14, 8))
        search.pack(fill="x")
        ttk.Label(search, text="搜索物料：").pack(side="left")
        entry = ttk.Entry(search, textvariable=self.search_var, width=38)
        entry.pack(side="left", padx=(0, 8))
        entry.bind("<KeyRelease>", lambda _event: self.refresh())
        ttk.Label(search, text="可按编码、名称、类别或库位搜索", foreground="#777").pack(side="left")

        table_frame = ttk.Frame(self, padding=(14, 0, 14, 8))
        table_frame.pack(fill="both", expand=True)
        columns = ("code", "name", "category", "quantity", "unit", "minimum", "location", "remark")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        headings = {
            "code": ("物料编码", 120), "name": ("物料名称", 180), "category": ("类别", 110),
            "quantity": ("当前库存", 90), "unit": ("单位", 65), "minimum": ("库存下限", 90),
            "location": ("库位", 110), "remark": ("备注", 220),
        }
        for col, (title, width) in headings.items():
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=55, anchor="w" if col in ("code", "name", "category", "location", "remark") else "center")
        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.tree.tag_configure("low", foreground="#c0392b")
        self.tree.bind("<Double-1>", lambda _event: self.edit_material())

        footer = ttk.Frame(self, padding=(14, 4, 14, 10))
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status_var).pack(side="left")
        ttk.Label(footer, text=f"数据保存在：{DB_PATH}", foreground="#777").pack(side="right")

    @staticmethod
    def _number(value, label, allow_zero=True):
        try:
            result = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{label}必须是有效数字。")
        if result < 0 or (not allow_zero and result <= 0):
            raise ValueError(f"{label}必须{'大于' if not allow_zero else '大于或等于'} 0。")
        return result

    @staticmethod
    def _fmt(value):
        return str(int(value)) if float(value).is_integer() else f"{value:g}"

    def refresh(self):
        query = self.search_var.get().strip()
        with self._connect() as conn:
            if query:
                rows = conn.execute("""SELECT * FROM materials
                    WHERE code LIKE ? OR name LIKE ? OR category LIKE ? OR location LIKE ?
                    ORDER BY name, code""", tuple([f"%{query}%"] * 4)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM materials ORDER BY name, code").fetchall()
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            low = row["quantity"] <= row["minimum"]
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                row["code"], row["name"], row["category"], self._fmt(row["quantity"]), row["unit"],
                self._fmt(row["minimum"]), row["location"], row["remark"]
            ), tags=("low",) if low else ())
        self.status_var.set(f"共 {len(rows)} 项物料；红色表示库存达到或低于下限")

    def _selected_material(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("提示", "请先在列表中选择一项物料。", parent=self)
            return None
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM materials WHERE id = ?", (int(selection[0]),)).fetchone()
        if row is None:
            self.refresh()
            return None
        return row

    def _material_dialog(self, title, initial=None):
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()
        fields = [
            ("code", "物料编码 *", ""), ("name", "物料名称 *", ""),
            ("category", "类别", ""), ("unit", "单位", "件"),
            ("minimum", "库存下限", "0"), ("location", "库位", ""),
            ("remark", "备注", ""),
        ]
        variables = {}
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        for index, (key, label, default) in enumerate(fields):
            ttk.Label(body, text=label).grid(row=index, column=0, sticky="e", padx=(0, 10), pady=5)
            var = tk.StringVar(value=str(initial[key]) if initial is not None else default)
            variables[key] = var
            ttk.Entry(body, textvariable=var, width=34).grid(row=index, column=1, sticky="ew", pady=5)
        initial_var = tk.StringVar(value="0")
        if initial is None:
            row = len(fields)
            ttk.Label(body, text="初始库存").grid(row=row, column=0, sticky="e", padx=(0, 10), pady=5)
            ttk.Entry(body, textvariable=initial_var, width=34).grid(row=row, column=1, sticky="ew", pady=5)
        else:
            variables["code"].set(str(initial["code"]))
            code_entry = body.grid_slaves(row=0, column=1)[0]
            code_entry.configure(state="readonly")
        buttons = ttk.Frame(body)
        buttons.grid(row=len(fields) + (1 if initial is None else 0), column=0, columnspan=2, sticky="e", pady=(12, 0))
        result = {"saved": False}

        def save():
            values = {key: var.get().strip() for key, var in variables.items()}
            if not values["code"] or not values["name"]:
                messagebox.showerror("输入错误", "物料编码和名称为必填项。", parent=dialog)
                return
            try:
                minimum = self._number(values["minimum"], "库存下限")
                starting = self._number(initial_var.get(), "初始库存") if initial is None else None
                with self._connect() as conn:
                    if initial is None:
                        conn.execute("""INSERT INTO materials
                            (code,name,category,unit,quantity,minimum,location,remark,created_at)
                            VALUES (?,?,?,?,?,?,?,?,?)""", (values["code"], values["name"], values["category"],
                            values["unit"] or "件", starting, minimum, values["location"], values["remark"], datetime.now().isoformat(timespec="seconds")))
                    else:
                        conn.execute("""UPDATE materials SET name=?,category=?,unit=?,minimum=?,location=?,remark=? WHERE id=?""",
                            (values["name"], values["category"], values["unit"] or "件", minimum,
                             values["location"], values["remark"], initial["id"]))
                result["saved"] = True
                dialog.destroy()
            except sqlite3.IntegrityError:
                messagebox.showerror("保存失败", "该物料编码已存在，请使用其他编码。", parent=dialog)
            except ValueError as exc:
                messagebox.showerror("输入错误", str(exc), parent=dialog)
            except sqlite3.Error as exc:
                messagebox.showerror("数据库错误", str(exc), parent=dialog)

        ttk.Button(buttons, text="取消", command=dialog.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="保存", command=save).pack(side="right")
        dialog.bind("<Return>", lambda _event: save())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.wait_window()
        if result["saved"]:
            self.refresh()

    def add_material(self):
        self._material_dialog("新增物料")

    def edit_material(self):
        row = self._selected_material()
        if row is not None:
            self._material_dialog("编辑物料档案", row)

    def move_stock(self, movement_type):
        material = self._selected_material()
        if material is None:
            return
        dialog = tk.Toplevel(self)
        dialog.title(f"{movement_type}登记")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=f"物料：{material['name']}（{material['code']}）").grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(frame, text=f"当前库存：{self._fmt(material['quantity'])} {material['unit']}").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(frame, text="数量 *").grid(row=2, column=0, sticky="e", padx=(0, 10), pady=5)
        amount_var = tk.StringVar()
        amount_entry = ttk.Entry(frame, textvariable=amount_var, width=30)
        amount_entry.grid(row=2, column=1, pady=5)
        ttk.Label(frame, text="备注").grid(row=3, column=0, sticky="e", padx=(0, 10), pady=5)
        note_var = tk.StringVar()
        ttk.Entry(frame, textvariable=note_var, width=30).grid(row=3, column=1, pady=5)
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))

        def save():
            try:
                amount = self._number(amount_var.get(), "数量", allow_zero=False)
                with self._connect() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    current = conn.execute("SELECT quantity FROM materials WHERE id=?", (material["id"],)).fetchone()
                    if current is None:
                        raise ValueError("该物料已不存在。")
                    new_quantity = current["quantity"] + amount if movement_type == "入库" else current["quantity"] - amount
                    if new_quantity < 0:
                        raise ValueError("出库数量不能超过当前库存。")
                    conn.execute("UPDATE materials SET quantity=? WHERE id=?", (new_quantity, material["id"]))
                    conn.execute("INSERT INTO movements (material_id,movement_type,amount,note,created_at) VALUES (?,?,?,?,?)",
                        (material["id"], movement_type, amount, note_var.get().strip(), datetime.now().isoformat(timespec="seconds")))
                dialog.destroy()
                self.refresh()
            except ValueError as exc:
                messagebox.showerror("登记失败", str(exc), parent=dialog)
            except sqlite3.Error as exc:
                messagebox.showerror("数据库错误", str(exc), parent=dialog)

        ttk.Button(buttons, text="取消", command=dialog.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="确认", command=save).pack(side="right")
        amount_entry.focus_set()
        dialog.bind("<Return>", lambda _event: save())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())

    def delete_material(self):
        row = self._selected_material()
        if row is None:
            return
        if not messagebox.askyesno("确认删除", f"确定删除物料“{row['name']}（{row['code']}）”吗？\n已有出入库记录的物料不能删除。", parent=self):
            return
        try:
            with self._connect() as conn:
                conn.execute("DELETE FROM materials WHERE id=?", (row["id"],))
            self.refresh()
        except sqlite3.IntegrityError:
            messagebox.showwarning("无法删除", "该物料已有出入库记录，为保留库存历史不能删除。", parent=self)
        except sqlite3.Error as exc:
            messagebox.showerror("数据库错误", str(exc), parent=self)

    def export_csv(self):
        rows = [self.tree.item(item, "values") for item in self.tree.get_children()]
        if not rows:
            messagebox.showinfo("提示", "当前没有可导出的物料。", parent=self)
            return
        filename = filedialog.asksaveasfilename(parent=self, title="导出物料清单", defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")], initialfile=f"物料清单_{datetime.now():%Y%m%d}.csv")
        if not filename:
            return
        headers = ["物料编码", "物料名称", "类别", "当前库存", "单位", "库存下限", "库位", "备注"]
        try:
            with open(filename, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                writer.writerows(rows)
            messagebox.showinfo("导出完成", f"已导出 {len(rows)} 项物料。", parent=self)
        except OSError as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)


if __name__ == "__main__":
    MaterialsApp().mainloop()
