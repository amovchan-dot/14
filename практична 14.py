import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional


class DataSetNavigator:

    def __init__(self, conn: sqlite3.Connection, table_name: str, pk_field: str):
        self.conn = conn
        self.table_name = table_name
        self.pk_field = pk_field
        self.records: List[Dict[str, Any]] = []
        self.cursor_idx: int = -1
        self.bof: bool = True
        self.eof: bool = True
        self.state: str = "Browse"
        self.order_by: str = pk_field
        self.filter_sql: str = ""
        self.filter_params: tuple = ()
        self.filtered: bool = False

    def open(self):
        sql = f"SELECT * FROM {self.table_name}"
        params = ()
        if self.filtered and self.filter_sql:
            sql += f" WHERE {self.filter_sql}"
            params = self.filter_params
        if self.order_by:
            sql += f" ORDER BY {self.order_by}"

        rows = self.conn.execute(sql, params).fetchall()
        self.records = [dict(r) for r in rows]
        self.state = "Browse"
        if self.records:
            self.cursor_idx = 0
            self.bof = False
            self.eof = False
        else:
            self.cursor_idx = -1
            self.bof = True
            self.eof = True

    def is_empty(self) -> bool:
        return len(self.records) == 0

    @property
    def current(self) -> Optional[Dict[str, Any]]:
        if 0 <= self.cursor_idx < len(self.records):
            return self.records[self.cursor_idx]
        return None

    def first(self):
        if self.is_empty():
            self.cursor_idx = -1
            self.bof = True
            self.eof = True
        else:
            self.cursor_idx = 0
            self.bof = False
            self.eof = False

    def last(self):
        if self.is_empty():
            self.cursor_idx = -1
            self.bof = True
            self.eof = True
        else:
            self.cursor_idx = len(self.records) - 1
            self.bof = False
            self.eof = False

    def next(self):
        if self.is_empty():
            self.eof = True
            return
        if self.cursor_idx < len(self.records) - 1:
            self.cursor_idx += 1
            self.bof = False
            self.eof = False
        else:
            self.eof = True

    def prior(self):
        if self.is_empty():
            self.bof = True
            return
        if self.cursor_idx > 0:
            self.cursor_idx -= 1
            self.bof = False
            self.eof = False
        else:
            self.bof = True

    def move_by(self, step: int):
        if self.is_empty():
            return
        new_idx = max(0, min(len(self.records) - 1, self.cursor_idx + step))
        self.cursor_idx = new_idx
        self.bof = (self.cursor_idx == 0)
        self.eof = (self.cursor_idx == len(self.records) - 1)

    def locate(self, field: str, value: Any, partial: bool = False, case_insensitive: bool = True) -> bool:
        """Пошук запису за значенням поля (аналог ADOTable->Locate)."""
        target = str(value).lower() if case_insensitive else str(value)
        for idx, rec in enumerate(self.records):
            cell = str(rec.get(field, ""))
            if case_insensitive:
                cell = cell.lower()
            if (partial and target in cell) or (not partial and cell == target):
                self.cursor_idx = idx
                self.bof = False
                self.eof = False
                return True
        return False


class BinaryTutorDatabase:
    def __init__(self, db_path: str = "binary_tutor_lab14.db"):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._create_tables()
        self._seed_data()

    def _create_tables(self):
        self.conn.executescript("""
            -- Головна таблиця 1: Навчальні теми / модулі посібника (аналог "Касети")
            CREATE TABLE IF NOT EXISTS topics (
                topic_id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_code TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                bit_width INTEGER NOT NULL,
                max_points INTEGER NOT NULL,
                description TEXT NOT NULL
            );

            -- Головна таблиця 2: Студенти системи (аналог "Клієнти")
            CREATE TABLE IF NOT EXISTS students (
                student_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_code TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                group_code TEXT NOT NULL
            );

            -- Підпорядкована таблиця: Журнал практичних спроб (аналог "Пункт_Проката")
            CREATE TABLE IF NOT EXISTS practice_journal (
                attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                attempt_date TEXT NOT NULL,
                tasks_total INTEGER NOT NULL,
                tasks_solved INTEGER NOT NULL,
                is_passed INTEGER DEFAULT 0,
                FOREIGN KEY (topic_id) REFERENCES topics(topic_id) ON DELETE CASCADE,
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
            );
        """)
        self.conn.commit()

    def _seed_data(self):
        cur = self.conn.cursor()
        if cur.execute("SELECT COUNT(*) FROM topics").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO topics (topic_code, title, bit_width, max_points, description) VALUES (?, ?, ?, ?, ?)",
                [
                    ("BIN-01", "Переведення чисел (10 <-> 2, 8, 16)", 8, 20, "Послідовне ділення на основу системи та групування бітів."),
                    ("BIN-02", "Прямий, обернений та доповняльний коди", 8, 25, "Подання від'ємних цілих чисел у розрядній сітці."),
                    ("BIN-03", "Двійкове додавання, віднімання та Overflow", 16, 30, "Робота повного суматора, переноси Carry та прапорець OF."),
                    ("BIN-04", "Двійкове множення, ділення та зсуви", 16, 25, "Арифметичні зсуви вліво/вправо та часткові добутки."),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO students (student_code, full_name, group_code) VALUES (?, ?, ?)",
                [
                    ("ST-001", "Мовчан Арсеній Максимович", "Ік-51"),
                    ("ST-002", "Коваленко Ірина Олегівна", "Ік-51"),
                    ("ST-003", "Бондаренко Дмитро Сергійович", "Ік-52"),
                    ("ST-004", "Шевченко Марія Олександрівна", "Ік-52"),
                ],
            )

        if cur.execute("SELECT COUNT(*) FROM practice_journal").fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO practice_journal (topic_id, student_id, attempt_date, tasks_total, tasks_solved, is_passed) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (1, 1, "2026-11-10", 10, 10, 1),
                    (2, 1, "2026-11-15", 10, 9, 1),
                    (3, 1, "2026-11-22", 12, 11, 1),
                    (1, 2, "2026-11-12", 10, 8, 1),
                    (2, 2, "2026-11-18", 10, 5, 0),
                    (3, 3, "2026-11-25", 12, 12, 1),
                    (4, 4, "2026-12-01", 8, 6, 1),
                ],
            )
        self.conn.commit()

class BinaryTutorDBApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Доступ до БД «Двійкова арифметика v1.0» — Реалізація завдань ЛПР №14 (Python + SQLite3)")
        self.geometry("1160x740")
        self.minsize(1060, 680)

        self.db = BinaryTutorDatabase()
        self.ds_topics = DataSetNavigator(self.db.conn, "topics", "topic_id")
        self.ds_students = DataSetNavigator(self.db.conn, "students", "student_id")
        self.ds_journal = DataSetNavigator(self.db.conn, "practice_journal", "attempt_id")

        self.ds_topics.open()
        self.ds_students.open()
        self.ds_journal.open()

        self.master_link_mode = "NONE"  # 'NONE', 'TOPIC', 'STUDENT'

        self._build_header()
        self._build_tabs()
        self._refresh_all_views()

    def _build_header(self):
        top = tk.Frame(self, bg="#0f172a", height=52)
        top.pack(fill=tk.X)
        tk.Label(
            top,
            text="Керування БД навчального посібника «Двійкова арифметика v1.0» (Завдання 1–8 ЛПР №14)",
            bg="#0f172a", fg="white", font=("Segoe UI", 12, "bold")
        ).pack(side=tk.LEFT, padx=16, pady=12)

        self.state_badge = tk.Label(
            top, text="Стан набору даних: Перегляд (Browse)",
            bg="#1e293b", fg="#38bdf8", font=("Consolas", 10, "bold"), padx=10, pady=4
        )
        self.state_badge.pack(side=tk.RIGHT, padx=16)

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tab_form = ttk.Frame(self.nb)
        self.tab_iter = ttk.Frame(self.nb)
        self.tab_master = ttk.Frame(self.nb)
        self.tab_calc = ttk.Frame(self.nb)
        self.tab_sort_flt = ttk.Frame(self.nb)
        self.tab_search = ttk.Frame(self.nb)

        self.nb.add(self.tab_form, text=" 1. Форма та CRUD (Завд. 1–5) ")
        self.nb.add(self.tab_iter, text=" 2. Навігація BOF / EOF ")
        self.nb.add(self.tab_master, text=" 3. Зв'язки Master-Detail (Завд. 2) ")
        self.nb.add(self.tab_calc, text=" 4. Обчислювані поля (Завд. 3) ")
        self.nb.add(self.tab_sort_flt, text=" 5. Сортування і фільтр (Завд. 6–7) ")
        self.nb.add(self.tab_search, text=" 6. Пошук Locate/Lookup (Завд. 8) ")

        self._init_tab_form()
        self._init_tab_iter()
        self._init_tab_master()
        self._init_tab_calc()
        self._init_tab_sort_filter()
        self._init_tab_search()

    def _init_tab_form(self):
        wrapper = ttk.Frame(self.tab_form)
        wrapper.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        left = ttk.LabelFrame(wrapper, text="Головна таблиця «Навчальні теми» (topics)")
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))

        self.f_topic_code = tk.StringVar()
        self.f_topic_title = tk.StringVar()
        self.f_topic_bw = tk.StringVar()
        self.f_topic_pts = tk.StringVar()
        self.f_topic_desc = tk.StringVar()

        fields_left = [
            ("Код теми (topic_code):", self.f_topic_code),
            ("Назва теми (title):", self.f_topic_title),
            ("Бітність сітки (bit_width):", self.f_topic_bw),
            ("Макс. балів (max_points):", self.f_topic_pts),
            ("Опис модуля (description):", self.f_topic_desc),
        ]
        for r, (lbl, var) in enumerate(fields_left):
            ttk.Label(left, text=lbl).grid(row=r, column=0, sticky=tk.W, padx=8, pady=6)
            ttk.Entry(left, textvariable=var, width=36).grid(row=r, column=1, padx=8, pady=6)
        right = ttk.LabelFrame(wrapper, text="Підлегла таблиця «Журнал спроб» (practice_journal) з полями підстановки")
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(6, 0))

        self.j_attempt_id = tk.StringVar()
        self.j_topic_lookup = tk.StringVar()
        self.j_student_lookup = tk.StringVar()
        self.j_date = tk.StringVar()
        self.j_total = tk.StringVar()
        self.j_solved = tk.StringVar()
        self.j_passed = tk.BooleanVar()

        ttk.Label(right, text="Код спроби (attempt_id):").grid(row=0, column=0, sticky=tk.W, padx=8, pady=5)
        ttk.Entry(right, textvariable=self.j_attempt_id, state="readonly", width=15).grid(row=0, column=1, sticky=tk.W, padx=8)

        ttk.Label(right, text="Тема посібника (Lookup -> topics):").grid(row=1, column=0, sticky=tk.W, padx=8, pady=5)
        self.cb_lookup_topic = ttk.Combobox(right, textvariable=self.j_topic_lookup, state="readonly", width=34)
        self.cb_lookup_topic.grid(row=1, column=1, padx=8, pady=5)
        self.cb_lookup_topic.bind("<<ComboboxSelected>>", self._on_lookup_topic_selected)

        ttk.Label(right, text="ПІБ студента (Lookup -> students):").grid(row=2, column=0, sticky=tk.W, padx=8, pady=5)
        self.cb_lookup_student = ttk.Combobox(right, textvariable=self.j_student_lookup, state="readonly", width=34)
        self.cb_lookup_student.grid(row=2, column=1, padx=8, pady=5)

        ttk.Label(right, text="Дата спроби (YYYY-MM-DD):").grid(row=3, column=0, sticky=tk.W, padx=8, pady=5)
        ttk.Entry(right, textvariable=self.j_date, width=20).grid(row=3, column=1, sticky=tk.W, padx=8)

        ttk.Label(right, text="Всього завдань (tasks_total):").grid(row=4, column=0, sticky=tk.W, padx=8, pady=5)
        ttk.Entry(right, textvariable=self.j_total, width=15).grid(row=4, column=1, sticky=tk.W, padx=8)

        ttk.Label(right, text="Вирішено вірно (tasks_solved):").grid(row=5, column=0, sticky=tk.W, padx=8, pady=5)
        ttk.Entry(right, textvariable=self.j_solved, width=15).grid(row=5, column=1, sticky=tk.W, padx=8)

        ttk.Checkbutton(right, text="Залік зараховано (is_passed)", variable=self.j_passed).grid(row=6, column=1, sticky=tk.W, padx=8, pady=6)

        # Панель навігатора (DBNavigator: First, Prior, Next, Last, MoveBy)
        nav_box = ttk.LabelFrame(self.tab_form, text="DBNavigator — Програмне переміщення курсору по набору даних «Журнал спроб»")
        nav_box.pack(fill=tk.X, padx=10, pady=4)

        ttk.Button(nav_box, text="|< First (Перший)", command=self._nav_first).pack(side=tk.LEFT, padx=6, pady=6)
        ttk.Button(nav_box, text="< Prior (Попередній)", command=self._nav_prior).pack(side=tk.LEFT, padx=6)
        ttk.Button(nav_box, text="> Next (Наступний)", command=self._nav_next).pack(side=tk.LEFT, padx=6)
        ttk.Button(nav_box, text=">| Last (Останній)", command=self._nav_last).pack(side=tk.LEFT, padx=6)
        ttk.Button(nav_box, text="MoveBy(+2)", command=lambda: self._nav_move(2)).pack(side=tk.LEFT, padx=6)
        ttk.Button(nav_box, text="MoveBy(-2)", command=lambda: self._nav_move(-2)).pack(side=tk.LEFT, padx=6)

        self.nav_pos_lbl = ttk.Label(nav_box, text="Запис: 0 з 0", font=("Consolas", 10, "bold"))
        self.nav_pos_lbl.pack(side=tk.RIGHT, padx=14)

        crud_box = ttk.LabelFrame(self.tab_form, text="Програмне керування даними (CRUD + стани Insert / Edit / Post / Cancel)")
        crud_box.pack(fill=tk.X, padx=10, pady=6)

        ttk.Button(crud_box, text="+ Додати (Insert)", command=self._crud_insert).pack(side=tk.LEFT, padx=8, pady=8)
        ttk.Button(crud_box, text="✎ Редагувати (Edit)", command=self._crud_edit).pack(side=tk.LEFT, padx=8)
        ttk.Button(crud_box, text="✔ Зберегти (Post)", command=self._crud_post).pack(side=tk.LEFT, padx=8)
        ttk.Button(crud_box, text="↺ Скасувати (Cancel)", command=self._crud_cancel).pack(side=tk.LEFT, padx=8)
        ttk.Button(crud_box, text="✖ Видалити (Delete)", command=self._crud_delete).pack(side=tk.LEFT, padx=8)

    def _reload_lookup_lists(self):
        topics = self.db.conn.execute("SELECT topic_id, topic_code, title FROM topics ORDER BY topic_id").fetchall()
        self.topic_lookup_map = {f"{t['topic_code']} — {t['title']}": t["topic_id"] for t in topics}
        self.topic_id_to_label = {t["topic_id"]: f"{t['topic_code']} — {t['title']}" for t in topics}
        self.cb_lookup_topic["values"] = list(self.topic_lookup_map.keys())

        students = self.db.conn.execute("SELECT student_id, student_code, full_name, group_code FROM students ORDER BY student_id").fetchall()
        self.student_lookup_map = {f"{s['full_name']} ({s['group_code']})": s["student_id"] for s in students}
        self.student_id_to_label = {s["student_id"]: f"{s['full_name']} ({s['group_code']})" for s in students}
        self.cb_lookup_student["values"] = list(self.student_lookup_map.keys())

    def _on_lookup_topic_selected(self, _event=None):
        lbl = self.j_topic_lookup.get()
        tid = self.topic_lookup_map.get(lbl)
        if tid:
            self.ds_topics.locate("topic_id", tid)
            self._sync_topic_form()

    def _sync_topic_form(self):
        t = self.ds_topics.current
        if not t:
            return
        self.f_topic_code.set(t["topic_code"])
        self.f_topic_title.set(t["title"])
        self.f_topic_bw.set(str(t["bit_width"]))
        self.f_topic_pts.set(str(t["max_points"]))
        self.f_topic_desc.set(t["description"])

    def _sync_journal_form(self):
        self._reload_lookup_lists()
        rec = self.ds_journal.current
        total = len(self.ds_journal.records)
        pos = self.ds_journal.cursor_idx + 1 if rec else 0
        self.nav_pos_lbl.config(text=f"Запис: {pos} з {total} | BOF={self.ds_journal.bof}, EOF={self.ds_journal.eof}")

        if not rec:
            self.j_attempt_id.set("")
            self.j_date.set(datetime.now().strftime("%Y-%m-%d"))
            self.j_total.set("10")
            self.j_solved.set("0")
            self.j_passed.set(False)
            return

        self.j_attempt_id.set(str(rec["attempt_id"]))
        self.j_topic_lookup.set(self.topic_id_to_label.get(rec["topic_id"], ""))
        self.j_student_lookup.set(self.student_id_to_label.get(rec["student_id"], ""))
        self.j_date.set(rec["attempt_date"])
        self.j_total.set(str(rec["tasks_total"]))
        self.j_solved.set(str(rec["tasks_solved"]))
        self.j_passed.set(bool(rec["is_passed"]))

        self.ds_topics.locate("topic_id", rec["topic_id"])
        self._sync_topic_form()

    def _set_ds_state(self, state_name: str):
        self.ds_journal.state = state_name
        ua_names = {"Browse": "Перегляд (Browse)", "Edit": "Редагування (Edit)", "Insert": "Вставка (Insert)"}
        self.state_badge.config(text=f"Стан набору даних: {ua_names.get(state_name, state_name)}")

    def _nav_first(self):
        self.ds_journal.first()
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _nav_prior(self):
        self.ds_journal.prior()
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _nav_next(self):
        self.ds_journal.next()
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _nav_last(self):
        self.ds_journal.last()
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _nav_move(self, step: int):
        self.ds_journal.move_by(step)
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _crud_insert(self):
        self._set_ds_state("Insert")
        self.j_attempt_id.set("(новий)")
        self.j_date.set(datetime.now().strftime("%Y-%m-%d"))
        self.j_total.set("10")
        self.j_solved.set("10")
        self.j_passed.set(True)
        if self.cb_lookup_topic["values"]:
            self.cb_lookup_topic.current(0)
        if self.cb_lookup_student["values"]:
            self.cb_lookup_student.current(0)

    def _crud_edit(self):
        if self.ds_journal.is_empty():
            return
        self._set_ds_state("Edit")

    def _crud_cancel(self):
        self._set_ds_state("Browse")
        self._sync_journal_form()

    def _crud_post(self):
        if self.ds_journal.state == "Browse":
            messagebox.showinfo("Інформація", "Дані не змінювалися (набір даних у режимі перегляду).")
            return
        try:
            tid = self.topic_lookup_map[self.j_topic_lookup.get()]
            sid = self.student_lookup_map[self.j_student_lookup.get()]
            dt_str = self.j_date.get().strip()
            tot = int(self.j_total.get())
            sol = int(self.j_solved.get())
            if sol > tot or tot <= 0 or sol < 0:
                raise ValueError("Кількість вирішених завдань має бути в межах [0; tasks_total].")
            passed = int(self.j_passed.get())

            if self.ds_journal.state == "Insert":
                self.db.conn.execute(
                    "INSERT INTO practice_journal (topic_id, student_id, attempt_date, tasks_total, tasks_solved, is_passed) VALUES (?, ?, ?, ?, ?, ?)",
                    (tid, sid, dt_str, tot, sol, passed),
                )
            elif self.ds_journal.state == "Edit":
                aid = int(self.j_attempt_id.get())
                self.db.conn.execute(
                    """UPDATE practice_journal
                       SET topic_id = ?, student_id = ?, attempt_date = ?, tasks_total = ?, tasks_solved = ?, is_passed = ?
                       WHERE attempt_id = ?""",
                    (tid, sid, dt_str, tot, sol, passed, aid),
                )
            self.db.conn.commit()
            self.ds_journal.open()
            self.ds_journal.last()
            self._set_ds_state("Browse")
            self._refresh_all_views()
            messagebox.showinfo("Збережено (Post)", "Зміни успішно збережено в базі даних.")
        except Exception as e:
            messagebox.showerror("Помилка збереження", str(e))

    def _crud_delete(self):
        rec = self.ds_journal.current
        if not rec:
            return
        confirm = messagebox.askokcancel(
            "Увага!",
            f"Ви дійсно бажаєте видалити запис спроби №{rec['attempt_id']} від {rec['attempt_date']}?"
        )
        if confirm:
            self.db.conn.execute("DELETE FROM practice_journal WHERE attempt_id = ?", (rec["attempt_id"],))
            self.db.conn.commit()
            self.ds_journal.open()
            self._set_ds_state("Browse")
            self._refresh_all_views()


    def _init_tab_iter(self):
        ctrl = ttk.Frame(self.tab_iter)
        ctrl.pack(fill=tk.X, padx=10, pady=8)
        ttk.Button(ctrl, text="Виконати обхід First -> EOF та Last -> BOF", command=self._run_bof_eof_scan).pack(side=tk.LEFT)

        panes = ttk.Frame(self.tab_iter)
        panes.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        f1 = ttk.LabelFrame(panes, text="Перегляд від початку до кінця (First -> while not EOF -> Next)")
        f1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        self.memo_forward = tk.Text(f1, font=("Consolas", 10), state=tk.DISABLED)
        self.memo_forward.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        f2 = ttk.LabelFrame(panes, text="Перегляд від кінця до початку (Last -> while not BOF -> Prior)")
        f2.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(6, 0))
        self.memo_backward = tk.Text(f2, font=("Consolas", 10), state=tk.DISABLED)
        self.memo_backward.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

    def _run_bof_eof_scan(self):
        ds = DataSetNavigator(self.db.conn, "topics", "topic_id")
        ds.open()

        self.memo_forward.config(state=tk.NORMAL)
        self.memo_forward.delete("1.0", tk.END)
        if not ds.is_empty():
            ds.first()
            while not ds.eof:
                r = ds.current
                self.memo_forward.insert(tk.END, f"[{r['topic_code']}] {r['title']} — {r['max_points']} балів ({r['bit_width']} біт)\n")
                ds.next()
        self.memo_forward.config(state=tk.DISABLED)

        self.memo_backward.config(state=tk.NORMAL)
        self.memo_backward.delete("1.0", tk.END)
        if not ds.is_empty():
            ds.last()
            while not ds.bof:
                r = ds.current
                self.memo_backward.insert(tk.END, f"[{r['topic_code']}] {r['title']} — {r['max_points']} балів ({r['bit_width']} біт)\n")
                ds.prior()
        self.memo_backward.config(state=tk.DISABLED)

    def _init_tab_master(self):
        btn_bar = ttk.LabelFrame(self.tab_master, text="Програмне керування зв'язками Master-Detail (аналог MasterSource / MasterFields)")
        btn_bar.pack(fill=tk.X, padx=10, pady=8)

        ttk.Button(btn_bar, text="Зв'язок з темами (topics -> journal)", command=lambda: self._set_master_link("TOPIC")).pack(side=tk.LEFT, padx=8, pady=6)
        ttk.Button(btn_bar, text="Зв'язок зі студентами (students -> journal)", command=lambda: self._set_master_link("STUDENT")).pack(side=tk.LEFT, padx=8)
        ttk.Button(btn_bar, text="Прибрати зв'язки (показати всі записи)", command=lambda: self._set_master_link("NONE")).pack(side=tk.LEFT, padx=8)

        self.link_status_lbl = ttk.Label(btn_bar, text="Режим зв'язку: без фільтрації (усі записи)", font=("Segoe UI", 10, "bold"))
        self.link_status_lbl.pack(side=tk.RIGHT, padx=12)

        top_grids = ttk.Frame(self.tab_master)
        top_grids.pack(fill=tk.X, padx=10, pady=4)

        g1 = ttk.LabelFrame(top_grids, text="Головна таблиця 1: Навчальні теми (topics)")
        g1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        self.tree_topics = ttk.Treeview(g1, columns=("id", "code", "title", "pts"), show="headings", height=5)
        for c, h, w in [("id", "ID", 40), ("code", "Код", 75), ("title", "Назва теми", 270), ("pts", "Бали", 60)]:
            self.tree_topics.heading(c, text=h)
            self.tree_topics.column(c, width=w, anchor=tk.W if c == "title" else tk.CENTER)
        self.tree_topics.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tree_topics.bind("<<TreeviewSelect>>", lambda _e: self._refresh_detail_grid())

        g2 = ttk.LabelFrame(top_grids, text="Головна таблиця 2: Студенти (students)")
        g2.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(6, 0))
        self.tree_students = ttk.Treeview(g2, columns=("id", "code", "fio", "grp"), show="headings", height=5)
        for c, h, w in [("id", "ID", 40), ("code", "Код", 75), ("fio", "ПІБ студента", 250), ("grp", "Група", 75)]:
            self.tree_students.heading(c, text=h)
            self.tree_students.column(c, width=w, anchor=tk.W if c == "fio" else tk.CENTER)
        self.tree_students.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.tree_students.bind("<<TreeviewSelect>>", lambda _e: self._refresh_detail_grid())

        g3 = ttk.LabelFrame(self.tab_master, text="Підпорядкована таблиця: Журнал практичних спроб (practice_journal)")
        g3.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)
        self.tree_detail = ttk.Treeview(g3, columns=("aid", "topic", "student", "date", "tot", "sol", "pass"), show="headings", height=8)
        for c, h, w in [
            ("aid", "ID спроби", 75),
            ("topic", "Тема посібника", 270),
            ("student", "Студент", 230),
            ("date", "Дата", 100),
            ("tot", "Всього", 70),
            ("sol", "Вірно", 70),
            ("pass", "Залік", 90),
        ]:
            self.tree_detail.heading(c, text=h)
            self.tree_detail.column(c, width=w, anchor=tk.W if c in ("topic", "student") else tk.CENTER)
        self.tree_detail.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

    def _set_master_link(self, mode: str):
        self.master_link_mode = mode
        labels = {
            "NONE": "Режим зв'язку: зв'язки відключено (усі записи)",
            "TOPIC": "Активний зв'язок: topics.topic_id = practice_journal.topic_id",
            "STUDENT": "Активний зв'язок: students.student_id = practice_journal.student_id",
        }
        self.link_status_lbl.config(text=labels[mode])
        self._refresh_detail_grid()

    def _refresh_master_tables(self):
        for i in self.tree_topics.get_children():
            self.tree_topics.delete(i)
        for t in self.db.conn.execute("SELECT * FROM topics ORDER BY topic_id"):
            self.tree_topics.insert("", tk.END, values=(t["topic_id"], t["topic_code"], t["title"], t["max_points"]))
        if self.tree_topics.get_children():
            self.tree_topics.selection_set(self.tree_topics.get_children()[0])

        for i in self.tree_students.get_children():
            self.tree_students.delete(i)
        for s in self.db.conn.execute("SELECT * FROM students ORDER BY student_id"):
            self.tree_students.insert("", tk.END, values=(s["student_id"], s["student_code"], s["full_name"], s["group_code"]))
        if self.tree_students.get_children():
            self.tree_students.selection_set(self.tree_students.get_children()[0])

        self._refresh_detail_grid()

    def _refresh_detail_grid(self):
        for i in self.tree_detail.get_children():
            self.tree_detail.delete(i)

        sql = """
            SELECT j.attempt_id, t.title AS topic_title, s.full_name AS student_name,
                   j.attempt_date, j.tasks_total, j.tasks_solved, j.is_passed
            FROM practice_journal j
            JOIN topics t ON j.topic_id = t.topic_id
            JOIN students s ON j.student_id = s.student_id
        """
        params = ()
        if self.master_link_mode == "TOPIC" and self.tree_topics.selection():
            tid = int(self.tree_topics.item(self.tree_topics.selection()[0], "values")[0])
            sql += " WHERE j.topic_id = ?"
            params = (tid,)
        elif self.master_link_mode == "STUDENT" and self.tree_students.selection():
            sid = int(self.tree_students.item(self.tree_students.selection()[0], "values")[0])
            sql += " WHERE j.student_id = ?"
            params = (sid,)

        sql += " ORDER BY j.attempt_id"
        for r in self.db.conn.execute(sql, params):
            self.tree_detail.insert(
                "", tk.END,
                values=(r["attempt_id"], r["topic_title"], r["student_name"], r["attempt_date"], r["tasks_total"], r["tasks_solved"], "Так" if r["is_passed"] else "Ні")
            )
    def _init_tab_calc(self):
        f_top = ttk.LabelFrame(self.tab_calc, text="Обчислюване поле головної таблиці topics (onCalcFields: «Паспорт_Модуля»)")
        f_top.pack(fill=tk.X, padx=10, pady=8)

        self.tree_calc_master = ttk.Treeview(f_top, columns=("code", "title", "bw", "pts", "calc"), show="headings", height=5)
        for c, h, w in [
            ("code", "Код", 75),
            ("title", "Назва теми", 270),
            ("bw", "Бітність", 75),
            ("pts", "Макс. бал", 80),
            ("calc", "Обчислюване поле «Паспорт_Модуля»", 430),
        ]:
            self.tree_calc_master.heading(c, text=h)
            self.tree_calc_master.column(c, width=w, anchor=tk.W if c in ("title", "calc") else tk.CENTER)
        self.tree_calc_master.pack(fill=tk.X, padx=6, pady=6)

        f_bot = ttk.LabelFrame(
            self.tab_calc,
            text="Обчислювані поля підпорядкованої таблиці (з використанням Lookup-поля max_points із головної таблиці)"
        )
        f_bot.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        self.tree_calc_detail = ttk.Treeview(f_bot, columns=("aid", "student", "topic", "sol_tot", "max_pts", "pct", "score", "grade"), show="headings", height=8)
        for c, h, w in [
            ("aid", "ID", 45),
            ("student", "Студент", 210),
            ("topic", "Тема", 220),
            ("sol_tot", "Вірно / Всього", 105),
            ("max_pts", "Lookup: Макс.бал", 115),
            ("pct", "Точність (%)", 100),
            ("score", "Набраний бал (Calc)", 135),
            ("grade", "Оцінка ECTS", 95),
        ]:
            self.tree_calc_detail.heading(c, text=h)
            self.tree_calc_detail.column(c, width=w, anchor=tk.W if c in ("student", "topic") else tk.CENTER)
        self.tree_calc_detail.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

    def _refresh_calculated_fields(self):
        for i in self.tree_calc_master.get_children():
            self.tree_calc_master.delete(i)
        for t in self.db.conn.execute("SELECT * FROM topics ORDER BY topic_id"):
            calc_label = f"{t['title']} — {t['max_points']} балів ({t['bit_width']}-бітна сітка)"
            self.tree_calc_master.insert("", tk.END, values=(t["topic_code"], t["title"], t["bit_width"], t["max_points"], calc_label))

        for i in self.tree_calc_detail.get_children():
            self.tree_calc_detail.delete(i)
        rows = self.db.conn.execute("""
            SELECT j.attempt_id, s.full_name, t.title, j.tasks_solved, j.tasks_total, t.max_points
            FROM practice_journal j
            JOIN students s ON j.student_id = s.student_id
            JOIN topics t ON j.topic_id = t.topic_id
            ORDER BY j.attempt_id
        """).fetchall()
        for r in rows:
            accuracy = round((r["tasks_solved"] / r["tasks_total"]) * 100, 1)
            earned_score = round((r["tasks_solved"] / r["tasks_total"]) * r["max_points"], 2)
            ects = "A" if accuracy >= 90 else ("B" if accuracy >= 82 else ("C" if accuracy >= 74 else ("D" if accuracy >= 64 else "F")))
            self.tree_calc_detail.insert(
                "", tk.END,
                values=(r["attempt_id"], r["full_name"], r["title"], f"{r['tasks_solved']} / {r['tasks_total']}", r["max_points"], f"{accuracy}%", f"{earned_score} бал.", ects)
            )

    def _init_tab_sort_filter(self):
        s_bar = ttk.LabelFrame(self.tab_sort_flt, text="Програмне сортування записів (аналог IndexFieldNames)")
        s_bar.pack(fill=tk.X, padx=10, pady=6)

        ttk.Label(s_bar, text="Поле сортування:").pack(side=tk.LEFT, padx=8, pady=6)
        self.sort_field_var = tk.StringVar(value="attempt_id ASC (За замовчуванням)")
        self.sort_map = {
            "attempt_id ASC (За замовчуванням)": "j.attempt_id ASC",
            "full_name ASC (ПІБ студента А->Я)": "s.full_name ASC",
            "title ASC (Назва теми А->Я)": "t.title ASC",
            "attempt_date DESC (Дата спроби: новіші)": "j.attempt_date DESC",
            "tasks_solved DESC (Кількість вірних відповідей)": "j.tasks_solved DESC",
        }
        ttk.Combobox(s_bar, textvariable=self.sort_field_var, values=list(self.sort_map.keys()), state="readonly", width=42).pack(side=tk.LEFT, padx=6)
        ttk.Button(s_bar, text="Сортувати", command=self._apply_sort_and_filter).pack(side=tk.LEFT, padx=6)

        f_bar = ttk.LabelFrame(self.tab_sort_flt, text="Фільтрація записів різних типів полів (рядковий префікс + діапазон дат)")
        f_bar.pack(fill=tk.X, padx=10, pady=6)

        self.flt_name_on = tk.BooleanVar(value=False)
        ttk.Checkbutton(f_bar, text="Фільтр за ПІБ студента:", variable=self.flt_name_on, command=self._apply_sort_and_filter).grid(row=0, column=0, padx=8, pady=5, sticky=tk.W)
        self.flt_name_val = tk.StringVar()
        ent_name = ttk.Entry(f_bar, textvariable=self.flt_name_val, width=22)
        ent_name.grid(row=0, column=1, padx=4)
        ent_name.bind("<KeyRelease>", lambda _e: self._apply_sort_and_filter())

        self.flt_date_on = tk.BooleanVar(value=False)
        ttk.Checkbutton(f_bar, text="Фільтр за датою спроби з:", variable=self.flt_date_on, command=self._apply_sort_and_filter).grid(row=1, column=0, padx=8, pady=5, sticky=tk.W)
        self.flt_date_from = tk.StringVar(value="2026-11-12")
        ttk.Entry(f_bar, textvariable=self.flt_date_from, width=14).grid(row=1, column=1, sticky=tk.W, padx=4)

        ttk.Label(f_bar, text="по дату:").grid(row=1, column=2, padx=4)
        self.flt_date_to = tk.StringVar(value="2026-11-26")
        ttk.Entry(f_bar, textvariable=self.flt_date_to, width=14).grid(row=1, column=3, padx=4)
        ttk.Button(f_bar, text="Застосувати фільтр", command=self._apply_sort_and_filter).grid(row=1, column=4, padx=10)

        self.tree_sf = ttk.Treeview(self.tab_sort_flt, columns=("aid", "fio", "topic", "date", "sol", "pass"), show="headings", height=11)
        for c, h, w in [
            ("aid", "ID", 50),
            ("fio", "ПІБ студента", 240),
            ("topic", "Назва теми", 280),
            ("date", "Дата спроби", 110),
            ("sol", "Вирішено", 90),
            ("pass", "Статус заліку", 110),
        ]:
            self.tree_sf.heading(c, text=h)
            self.tree_sf.column(c, width=w, anchor=tk.W if c in ("fio", "topic") else tk.CENTER)
        self.tree_sf.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

    def _apply_sort_and_filter(self):
        for i in self.tree_sf.get_children():
            self.tree_sf.delete(i)

        where_clauses = []
        params: List[Any] = []

        if self.flt_name_on.get() and self.flt_name_val.get().strip():
            where_clauses.append("LOWER(s.full_name) LIKE ?")
            params.append(f"%{self.flt_name_val.get().strip().lower()}%")

        if self.flt_date_on.get():
            where_clauses.append("(j.attempt_date >= ? AND j.attempt_date <= ?)")
            params.extend([self.flt_date_from.get().strip(), self.flt_date_to.get().strip()])

        order_sql = self.sort_map.get(self.sort_field_var.get(), "j.attempt_id ASC")
        sql = """
            SELECT j.attempt_id, s.full_name, t.title, j.attempt_date, j.tasks_solved, j.tasks_total, j.is_passed
            FROM practice_journal j
            JOIN students s ON j.student_id = s.student_id
            JOIN topics t ON j.topic_id = t.topic_id
        """
        if where_clauses:
            sql += " WHERE " + " AND ".join(where_clauses)
        sql += f" ORDER BY {order_sql}"

        for r in self.db.conn.execute(sql, tuple(params)):
            self.tree_sf.insert(
                "", tk.END,
                values=(r["attempt_id"], r["full_name"], r["title"], r["attempt_date"], f"{r['tasks_solved']}/{r['tasks_total']}", "Зараховано" if r["is_passed"] else "Не зараховано")
            )

    def _init_tab_search(self):
        box = ttk.LabelFrame(self.tab_search, text="Пошук записів у таблиці «Навчальні теми» методами Locate та Lookup")
        box.pack(fill=tk.X, padx=10, pady=10)

        ttk.Label(box, text="Поле пошуку:").grid(row=0, column=0, padx=8, pady=8)
        self.srch_field = tk.StringVar(value="title")
        ttk.Combobox(box, textvariable=self.srch_field, values=["topic_code", "title", "bit_width"], state="readonly", width=15).grid(row=0, column=1)

        ttk.Label(box, text="Шукане значення:").grid(row=0, column=2, padx=8)
        self.srch_val = tk.StringVar(value="доповняльний")
        ttk.Entry(box, textvariable=self.srch_val, width=25).grid(row=0, column=3)

        self.srch_partial = tk.BooleanVar(value=True)
        ttk.Checkbutton(box, text="loPartialKey (частковий збіг)", variable=self.srch_partial).grid(row=0, column=4, padx=8)

        self.srch_nocase = tk.BooleanVar(value=True)
        ttk.Checkbutton(box, text="loCaseInsensitive (без регістру)", variable=self.srch_nocase).grid(row=0, column=5, padx=8)

        ttk.Button(box, text="Виконати Locate()", command=self._exec_locate).grid(row=0, column=6, padx=10)

        self.srch_result_box = tk.Text(self.tab_search, height=16, font=("Consolas", 11), bg="#f8fafc", state=tk.DISABLED)
        self.srch_result_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

    def _exec_locate(self):
        ds = DataSetNavigator(self.db.conn, "topics", "topic_id")
        ds.open()
        fld = self.srch_field.get()
        val = self.srch_val.get().strip()
        found = ds.locate(fld, val, partial=self.srch_partial.get(), case_insensitive=self.srch_nocase.get())

        self.srch_result_box.config(state=tk.NORMAL)
        self.srch_result_box.delete("1.0", tk.END)
        if found and ds.current:
            r = ds.current
            self.srch_result_box.insert(
                tk.END,
                f"✔ Метод Locate('{fld}', '{val}') повернув True!\n"
                f"Курсор набору даних встановлено на запис №{ds.cursor_idx + 1}:\n"
                + "-" * 70 + "\n"
                f" • ID теми (topic_id)      : {r['topic_id']}\n"
                f" • Код модуля (topic_code) : {r['topic_code']}\n"
                f" • Назва теми (title)      : {r['title']}\n"
                f" • Розрядність (bit_width) : {r['bit_width']} біт\n"
                f" • Макс. балів (max_points): {r['max_points']}\n"
                f" • Опис                    : {r['description']}\n"
            )
        else:
            self.srch_result_box.insert(tk.END, f"✘ Метод Locate('{fld}', '{val}') повернув False — запис не знайдено.\n")
        self.srch_result_box.config(state=tk.DISABLED)

    def _refresh_all_views(self):
        self._sync_topic_form()
        self._sync_journal_form()
        self._run_bof_eof_scan()
        self._refresh_master_tables()
        self._refresh_calculated_fields()
        self._apply_sort_and_filter()


if __name__ == "__main__":
    app = BinaryTutorDBApp()
    app.mainloop()