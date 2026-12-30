"""Read and write .qbs files (plain SQLite 3 databases).

Opened read-only by default so the app can never corrupt the user's data.
Open with read_only=False to enable add/edit/delete; a timestamped backup of
the file is made before the first change.
"""
import os
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from .util import round_money as _r2

DEFAULT_SCHEMAS = {
    "income": ('CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
               'entry_date DATE, income_category TEXT, income_type TEXT, amount REAL, '
               'nett_gst REAL, gst REAL, notes TEXT, created_date DATE, attachment BLOB)'),
    "expenses": ('CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                 'entry_date DATE, expense_category TEXT, expense_type TEXT, amount REAL, '
                 'business_use INTEGER, business_amount REAL, nett_gst REAL, gst REAL, '
                 'notes TEXT, created_date DATE, attachment BLOB)'),
    "wages": ('CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
              'entry_date DATE, employee TEXT, wage REAL, withheld_type TEXT, withheld REAL, '
              'superannuation REAL, notes TEXT, created_date DATE, attachment BLOB)'),
    "extras": 'CREATE TABLE "{name}" (id INTEGER PRIMARY KEY, label TEXT, quarter INTEGER, amount REAL)',
    "categories": ('CREATE TABLE "{name}" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                   'category TEXT, category_type TEXT, includes_gst TEXT, '
                   'super_percent REAL, business_use INTEGER)'),
}
KINDS = ("income", "expenses", "wages", "extras", "categories")

# Table schemas needed to create a valid .qbs from scratch. Columns mirror a
# real .qbs file so the result stays compatible with other BAS software.
BAS_SCHEMA = (
    'CREATE TABLE IF NOT EXISTS "bas" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
    'tax_year INTEGER, business_name TEXT, abn String, bas_name TEXT, gst REAL, '
    'created_date DATE, complete TEXT, address TEXT, email TEXT, phone TEXT)'
)
PREFERENCES_SCHEMA = (
    'CREATE TABLE IF NOT EXISTS "preferences" (id INTEGER PRIMARY KEY AUTOINCREMENT, '
    'name TEXT, field1 TEXT, field2 TEXT, field3 INTEGER, field4 INTEGER)'
)


_IDENT = re.compile(r"^[A-Za-z0-9_]+$")


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


SQLITE_HEADER = b"SQLite format 3\x00"


def journal_pending(path):
    """True if a rollback journal or write-ahead log sits next to ``path``."""
    return any(os.path.exists(path + suffix) for suffix in ("-journal", "-wal"))


def recover_journal(path):
    """Let SQLite replay a leftover journal/WAL before the raw file is used.

    Raises ValueError if SQLite cannot open the file.
    """
    if not os.path.exists(path) or not journal_pending(path):
        return
    try:
        con = sqlite3.connect(path)
        try:
            con.execute("SELECT count(*) FROM sqlite_master").fetchone()
            if os.path.exists(path + "-wal"):
                con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise ValueError(f"could not recover {path}: {exc}") from exc


def check_qbs(path):
    """Raise ValueError unless ``path`` is a sound .qbs with a ``bas`` table."""
    with open(path, "rb") as fh:
        header = fh.read(len(SQLITE_HEADER))
    if not header:
        raise ValueError("the file is empty")
    if header != SQLITE_HEADER:
        raise ValueError("it is not an SQLite database")
    try:
        con = sqlite3.connect(path)
        try:
            row = con.execute("PRAGMA quick_check").fetchone()
            table = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND lower(name)='bas'").fetchone()
        finally:
            con.close()
    except sqlite3.Error as exc:
        raise ValueError(f"the database is damaged: {exc}") from exc
    if not row or str(row[0]).lower() != "ok":
        raise ValueError("the database failed its integrity check")
    if table is None:
        raise ValueError("it has no 'bas' worksheet table")


@dataclass
class Worksheet:
    tax_year: int
    business_name: str
    abn: str
    bas_name: str
    gst: float
    complete: bool
    created_date: str = ""

    @property
    def fy(self):
        return f"{self.tax_year - 1}-{str(self.tax_year)[2:]}"

    @property
    def label(self):
        return f"{self.fy}  {self.business_name}"


class DataFile:
    def __init__(self, path, read_only=True):
        self.path = path
        self.read_only = read_only
        self._fresh = False
        self._in_transaction = False
        self.con = None
        try:
            if read_only:
                self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            else:
                # A brand-new / empty file has nothing to back up and needs the
                # base tables created before a worksheet can be added.
                fresh = (not os.path.exists(path)) or os.path.getsize(path) == 0
                parent = os.path.dirname(os.path.abspath(path))
                if parent:
                    os.makedirs(parent, exist_ok=True)
                self.con = sqlite3.connect(path)
                if fresh:
                    self._fresh = True
                    self._init_schema()
            self.con.execute("PRAGMA quick_check").fetchone()
            try:
                self.con.execute("PRAGMA trusted_schema=OFF")
            except sqlite3.DatabaseError:
                pass
        except sqlite3.DatabaseError as exc:
            if self.con is not None:
                self.con.close()
            raise ValueError(f"{path} is not a valid .qbs (SQLite) file") from exc
        self.con.row_factory = sqlite3.Row
        self._backed_up = False

    def _init_schema(self):
        self.con.execute(BAS_SCHEMA)
        self.con.execute(PREFERENCES_SCHEMA)
        self.con.commit()

    def backup(self):
        """Copy the .qbs to a timestamped backup inside OpenAusBAS/backups/.

        Uses SQLite's online backup API so a consistent snapshot is taken even
        if another connection has uncommitted pages. Backups stay in
        OpenAusBAS's own folder, never next to any other app.
        """
        from . import paths
        stem = os.path.splitext(os.path.basename(self.path))[0]
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = os.path.join(paths.backups_dir(), f"{stem}-{stamp}.qbs")
        index = 2
        while os.path.exists(dest):     # never overwrite an earlier backup
            dest = os.path.join(paths.backups_dir(), f"{stem}-{stamp}-{index}.qbs")
            index += 1
        dst = sqlite3.connect(dest)
        try:
            self.con.backup(dst)
        finally:
            dst.close()
        return dest

    def _ensure_writable(self):
        """Refuse read-only writes; True if this call made the first backup."""
        made = False
        if self.read_only:
            raise PermissionError("database opened read-only")
        if not self._backed_up:
            if not self._fresh and os.path.exists(self.path) and os.path.getsize(self.path) > 0:
                self.backup()
                made = True
            self._backed_up = True
            self._fresh = False
        return made

    @contextmanager
    def transaction(self):
        """Run several writes as one unit; roll all of them back on error."""
        if self._in_transaction:
            yield
            return
        # The backup must happen before BEGIN: it cannot copy mid-write.
        self._ensure_writable()
        if self.con.in_transaction:
            self.con.commit()
        self.con.execute("BEGIN")
        self._in_transaction = True
        try:
            yield
            self.con.commit()
        except BaseException:
            self.con.rollback()
            raise
        finally:
            self._in_transaction = False

    def _commit(self):
        if not self._in_transaction:
            self.con.commit()

    def close(self):
        self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---- schema helpers -------------------------------------------------
    @staticmethod
    def _table(ws, kind):
        name = getattr(ws, "bas_name", "") or ""
        if not _IDENT.match(name):
            raise ValueError(f"worksheet name {name!r} is not a safe SQL identifier")
        return f"{name}_{kind}"

    @staticmethod
    def _gst_rate(ws):
        try:
            g = float(ws.gst or 10.0)
        except (TypeError, ValueError):
            g = 10.0
        if g <= 1.0:          # legacy files storing 0.10 as a fraction
            g *= 100.0
        return g / 100.0

    def _cols(self, table):
        try:
            return {r["name"] for r in self.con.execute(f'PRAGMA table_info("{table}")')}
        except sqlite3.Error:
            return set()

    def _has(self, table):
        return bool(self._cols(table))

    def _select(self, table, wanted):
        cols = self._cols(table)
        cols_present = [c for c in wanted if c in cols]
        if not cols_present:
            return []
        sql = f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols_present)} FROM "{table}"'
        return [dict(r) for r in self.con.execute(sql)]

    # ---- worksheets -----------------------------------------------------
    def worksheets(self):
        # Older .qbs files may not have a created_date column on bas.
        cols = self._cols("bas")
        created_col = "created_date" if "created_date" in cols else "NULL AS created_date"
        rows = self.con.execute(
            "SELECT tax_year, business_name, abn, bas_name, gst, complete, "
            f"{created_col} FROM bas ORDER BY tax_year"
        ).fetchall()
        out = []
        for r in rows:
            out.append(
                Worksheet(
                    tax_year=int(r["tax_year"]),
                    business_name=str(r["business_name"] or ""),
                    abn="" if r["abn"] is None else str(r["abn"]),
                    bas_name=str(r["bas_name"] or ""),
                    gst=float(r["gst"] or 10.0),
                    complete=str(r["complete"]).upper() == "TRUE",
                    created_date=str(r["created_date"] or "").strip(),
                )
            )
        return out

    def worksheet(self, tax_year, business_name=None):
        for w in self.worksheets():
            if w.tax_year == tax_year and (business_name is None or w.business_name == business_name):
                return w
        raise KeyError(f"no worksheet for tax_year {tax_year}")

    # ---- transactions ---------------------------------------------------
    WANTED = {
        "income": ["id", "entry_date", "income_category", "income_type", "amount",
                   "nett_gst", "gst", "notes"],
        "expenses": ["id", "entry_date", "expense_category", "expense_type", "amount",
                     "business_use", "business_amount", "nett_gst", "gst", "notes"],
        "wages": ["id", "entry_date", "employee", "wage", "withheld_type", "withheld",
                  "superannuation", "notes"],
        "categories": ["id", "category", "category_type", "includes_gst",
                       "super_percent", "business_use", "capital", "cogs"],
        "extras": ["id", "label", "quarter", "amount"],
    }

    def transactions(self, ws, kind):
        table = self._table(ws, kind)
        if not self._has(table):
            return []
        if kind == "categories":
            # Some legacy category rows have id = NULL; rowid is the stable key.
            cols = self._cols(table)
            present = [c for c in self.WANTED[kind] if c in cols]
            names = ", ".join(f'"{c}"' for c in present)
            sql = f'SELECT rowid AS _rowid, {names} FROM "{table}"'
            return [dict(r) for r in self.con.execute(sql)]
        rows = self._select(table, self.WANTED[kind])
        if kind in ("income", "expenses", "wages"):
            rows.sort(key=lambda r: (r.get("entry_date") or "", r.get("id") or 0))
        return rows

    @staticmethod
    def _norm_text(value):
        return str(value if value is not None else "").strip().lower()

    @staticmethod
    def _same_amount(a, b):
        try:
            return abs(float(a or 0) - float(b or 0)) <= 0.011
        except (TypeError, ValueError):
            return False

    def find_duplicate_transaction(self, ws, kind, data, exclude_id=None):
        """Return a matching existing income/expenses/wages row, or None.

        A duplicate has the same date, the same category/employee (trimmed,
        case-insensitive) and an amount/wage within 0.011.  ``exclude_id`` skips
        the row being edited.
        """
        if kind not in ("income", "expenses", "wages"):
            return None
        date = str(data.get("entry_date") or "").strip()
        if kind == "income":
            name_key, amount_key = "income_category", "amount"
        elif kind == "expenses":
            name_key, amount_key = "expense_category", "amount"
        else:
            name_key, amount_key = "employee", "wage"
        name = self._norm_text(data.get(name_key))
        amount = data.get(amount_key)
        for row in self.transactions(ws, kind):
            if exclude_id is not None and row.get("id") == exclude_id:
                continue
            if str(row.get("entry_date") or "").strip() != date:
                continue
            if self._norm_text(row.get(name_key)) != name:
                continue
            if self._same_amount(row.get(amount_key), amount):
                return row
        return None

    def find_duplicate_category(self, ws, name, category_type, exclude_rowid=None):
        """Return a category with the same type and normalised name, or None."""
        ctype = str(category_type or "").strip().upper()
        wanted = self._norm_text(name)
        for row in self.transactions(ws, "categories"):
            if exclude_rowid is not None and row.get("_rowid") == exclude_rowid:
                continue
            row_type = str(row.get("category_type") or "").strip().upper()
            if row_type != ctype:
                continue
            if self._norm_text(row.get("category")) == wanted:
                return row
        return None

    def preferences(self):
        if not self._has("preferences"):
            return []
        return self._select("preferences", ["id", "name", "field1", "field2", "field3", "field4"])

    # ---- derived fields (must match the stored arithmetic) --------
    @staticmethod
    def derive_income(amount, income_type, gst_rate=0.10):
        amount = float(amount or 0)
        t = (income_type or "").lower()
        no_gst = ("gst-free" in t) or ("gst free" in t) or ("export" in t)
        gst = 0.0 if no_gst else _r2(amount * gst_rate / (1 + gst_rate))
        return {"nett_gst": _r2(amount - gst), "gst": gst}

    @staticmethod
    def derive_expense(amount, business_use, expense_type, gst_rate=0.10):
        amount = float(amount or 0)
        use = 100.0 if business_use in (None, "") else float(business_use)
        t = (expense_type or "").lower()
        no_gst = ("gst-free" in t) or ("gst free" in t)
        gst = 0.0 if no_gst else _r2(amount * gst_rate / (1 + gst_rate))
        return {
            "business_use": use,
            "business_amount": _r2(amount * use / 100.0),
            "nett_gst": _r2(amount - gst),
            "gst": gst,
        }

    # ---- write operations ------------------------------------------------
    def _insert(self, table, data):
        cols = self._cols(table)
        keys = [k for k in data if k in cols]
        if not keys:
            raise ValueError(f"no known columns for {table}")
        ph = ", ".join("?" for _ in keys)
        names = ", ".join(f'"{k}"' for k in keys)
        cur = self.con.execute(f'INSERT INTO "{table}" ({names}) VALUES ({ph})',
                               [data[k] for k in keys])
        self._commit()
        return cur.lastrowid

    def _update(self, table, row_id, data):
        cols = self._cols(table)
        keys = [k for k in data if k in cols]
        if not keys:
            raise ValueError(f"no known columns for {table}")
        sets = ", ".join(f'"{k}" = ?' for k in keys)
        self.con.execute(f'UPDATE "{table}" SET {sets} WHERE id = ?',
                         [data[k] for k in keys] + [row_id])
        self._commit()

    def add_transaction(self, ws, kind, data):
        """kind: income | expenses | wages. Derives GST/business fields."""
        self._ensure_writable()
        table = self._table(ws, kind)
        d = dict(data)
        gst_rate = self._gst_rate(ws)
        if kind == "income":
            d.update(self.derive_income(d.get("amount"), d.get("income_type"),
                                        gst_rate=gst_rate))
            d.setdefault("notes", "")
        elif kind == "expenses":
            d.update(self.derive_expense(d.get("amount"), d.get("business_use"),
                                         d.get("expense_type"), gst_rate=gst_rate))
            d.setdefault("notes", "")
        elif kind == "wages":
            d.setdefault("notes", "")
        d.setdefault("created_date", _now())
        return self._insert(table, d)

    def update_transaction(self, ws, kind, row_id, data):
        self._ensure_writable()
        table = self._table(ws, kind)
        row = self.con.execute(
            f'SELECT * FROM "{table}" WHERE id = ?', (row_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"no {kind} row with id {row_id}")

        merged = dict(row)
        merged.update(data)

        gst_rate = self._gst_rate(ws)
        payload = dict(data)
        if kind == "income":
            payload.update(self.derive_income(
                merged.get("amount"), merged.get("income_type"), gst_rate=gst_rate))
        elif kind == "expenses":
            payload.update(self.derive_expense(
                merged.get("amount"), merged.get("business_use"),
                merged.get("expense_type"), gst_rate=gst_rate))
        self._update(table, row_id, payload)

    def delete_transaction(self, ws, kind, row_id):
        self.delete_transactions(ws, kind, [row_id])

    def delete_transactions(self, ws, kind, row_ids):
        """Delete several rows after one backup, all or nothing."""
        made_backup = self._ensure_writable()
        table = self._table(ws, kind)
        if not made_backup:
            self.backup()
        with self.transaction():
            self.con.executemany(f'DELETE FROM "{table}" WHERE id = ?',
                                 [(row_id,) for row_id in row_ids])

    def add_category(self, ws, data):
        self._ensure_writable()
        table = self._table(ws, "categories")
        d = dict(data)
        d.setdefault("category_type", "EXPENSE")
        return self._insert(table, d)

    def delete_category(self, ws, rowid):
        self._ensure_writable()
        table = self._table(ws, "categories")
        self.con.execute(f'DELETE FROM "{table}" WHERE rowid = ?', (rowid,))
        self.con.commit()

    def _update_rowid(self, table, rowid, data):
        cols = self._cols(table)
        keys = [k for k in data if k in cols]
        if not keys:
            raise ValueError(f"no known columns for {table}")
        sets = ", ".join(f'"{k}" = ?' for k in keys)
        self.con.execute(f'UPDATE "{table}" SET {sets} WHERE rowid = ?',
                         [data[k] for k in keys] + [rowid])
        self._commit()

    def update_category(self, ws, rowid, data):
        """Update a category; if the name changed, rename it in this
        worksheet's transactions too (income / expenses / wages).
        Returns the number of transaction rows updated.
        """
        self._ensure_writable()
        table = self._table(ws, "categories")
        d = dict(data)
        with self.transaction():
            old = self.con.execute(
                f'SELECT category, category_type FROM "{table}" WHERE rowid = ?', (rowid,)
            ).fetchone()
            self._update_rowid(table, rowid, d)
            new_name = d.get("category")
            updated = 0
            if old is not None and new_name is not None and old["category"] != new_name:
                ctype = (old["category_type"] or d.get("category_type") or "").upper()
                mapping = {"INCOME": ("income", "income_category"),
                           "EXPENSE": ("expenses", "expense_category"),
                           "EMPLOYEE": ("wages", "employee")}
                kind, col = mapping.get(ctype, (None, None))
                tgt = self._table(ws, kind) if kind else ""
                if kind and self._has(tgt):
                    cur = self.con.execute(
                        f'UPDATE "{tgt}" SET "{col}" = ? WHERE "{col}" = ?',
                        (new_name, old["category"]))
                    updated = cur.rowcount or 0
        return updated

    def set_extra(self, ws, label, quarter, amount):
        self._ensure_writable()
        table = self._table(ws, "extras")
        row = self.con.execute(
            f'SELECT id FROM "{table}" WHERE label = ? AND quarter = ?', (label, quarter)
        ).fetchone()
        if row:
            self.con.execute(f'UPDATE "{table}" SET amount = ? WHERE id = ?', (float(amount), row["id"]))
        else:
            self.con.execute(f'INSERT INTO "{table}" (label, quarter, amount) VALUES (?, ?, ?)',
                             (label, quarter, float(amount)))
        self.con.commit()

    # ---- worksheets ------------------------------------------------------
    def worksheet_counts(self, ws):
        return {k: len(self.transactions(ws, k)) for k in KINDS}

    def _clone_schema(self, template_table, new_table):
        row = self.con.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (template_table,)
        ).fetchone()
        if not row or not row["sql"]:
            return False
        sql = re.sub(r"(?<![\w])" + re.escape(template_table) + r"(?![\w])",
                     new_table, row["sql"], count=1)
        self.con.execute(sql)
        return True

    @staticmethod
    def _resolve_source_worksheet(source, existing):
        """Resolve an explicit source worksheet (object or bas_name) from existing."""
        if source is None:
            return None
        bas_name = getattr(source, "bas_name", None)
        if bas_name is None and isinstance(source, str):
            bas_name = source
        if not bas_name:
            raise ValueError("source worksheet is not valid")
        for w in existing:
            if w.bas_name == bas_name:
                return w
        if isinstance(source, str):
            matches = [w for w in existing
                       if w.business_name.lower() == source.strip().lower()]
            if len(matches) == 1:
                return matches[0]
        raise ValueError(f"source worksheet {bas_name!r} was not found")

    def create_worksheet(self, business_name, abn="", tax_year=None, gst=10.0,
                         copy_categories=True, source=None, copy_from=None):
        """Create a worksheet for business_name / financial year ending tax_year.

        Table names and columns mirror an existing worksheet so the file stays
        compatible with other BAS software. When ``source`` (or ``copy_from``)
        is given, its table schemas and categories are used explicitly;
        otherwise categories are copied from the most recent worksheet for the
        same business (or the latest overall) when copy_categories is true.
        """
        self._ensure_writable()
        if source is None:
            source = copy_from
        business_name = (business_name or "").strip()
        if not business_name:
            raise ValueError("business name is required")
        if tax_year is None:
            raise ValueError("tax year is required")
        tax_year = int(tax_year)
        existing = self.worksheets()
        if any(w.tax_year == tax_year and w.business_name.lower() == business_name.lower()
               for w in existing):
            raise ValueError(f"a worksheet already exists for {business_name} in "
                             f"{tax_year - 1}-{str(tax_year)[2:]}")
        explicit_source = self._resolve_source_worksheet(source, existing)
        prefix = re.sub(r"[^a-z0-9]", "", business_name.lower()) or "business"
        base = f"{prefix}{tax_year}"
        bas_name = base
        n = 1
        while any(w.bas_name == bas_name for w in existing) or self._has(f"{bas_name}_income"):
            n += 1
            bas_name = f"{base}_{n}"

        if explicit_source is not None:
            tmpl = explicit_source
        else:
            same = [w for w in existing if w.business_name.lower() == business_name.lower()]
            tmpl = (max(same, key=lambda w: w.tax_year) if same else
                    (max(existing, key=lambda w: w.tax_year) if existing else None))
        with self.transaction():
            for kind in KINDS:
                new_t = f"{bas_name}_{kind}"
                cloned = False
                if tmpl and self._has(f"{tmpl.bas_name}_{kind}"):
                    cloned = self._clone_schema(f"{tmpl.bas_name}_{kind}", new_t)
                if not cloned:
                    self.con.execute(DEFAULT_SCHEMAS[kind].format(name=new_t))

            self._insert("bas", {
                "tax_year": tax_year, "business_name": business_name, "abn": abn,
                "bas_name": bas_name, "gst": float(gst), "created_date": _now(),
                "complete": "FALSE",
            })

            if copy_categories and tmpl:
                src = f"{tmpl.bas_name}_categories"
                dst = f"{bas_name}_categories"
                if self._has(src) and self._has(dst):
                    scols = self._cols(src)
                    dcols = self._cols(dst)
                    keep = [c for c in ("category", "category_type", "includes_gst",
                                        "super_percent", "business_use", "cogs", "capital")
                            if c in scols and c in dcols]
                    if keep:
                        names = ", ".join(f'"{c}"' for c in keep)
                        rows = self.con.execute(f'SELECT {names} FROM "{src}"').fetchall()
                        ph = ", ".join("?" for _ in keep)
                        for r in rows:
                            self.con.execute(
                                f'INSERT INTO "{dst}" ({names}) VALUES ({ph})',
                                [r[c] for c in keep])
        for w in self.worksheets():
            if w.bas_name == bas_name:
                return w
        raise RuntimeError("worksheet creation failed")

    def update_worksheet(self, ws, business_name=None, abn=None, tax_year=None,
                         gst=None):
        """Update a worksheet's business details while keeping its tables.

        The bas_name / table identifiers stay unchanged so existing data and
        .qbs compatibility are preserved. Returns the updated Worksheet and
        also mutates ``ws`` when possible.
        """
        self._ensure_writable()
        if isinstance(business_name, dict):
            data = business_name
            business_name = data.get("business_name")
            abn = data.get("abn")
            tax_year = data.get("tax_year")
            gst = data.get("gst")
        existing = self.worksheets()
        bas_name = getattr(ws, "bas_name", ws if isinstance(ws, str) else None)
        match = next((w for w in existing if w.bas_name == bas_name), None)
        if match is None:
            raise KeyError(f"no worksheet {bas_name!r}")
        new_name = match.business_name if business_name is None else str(business_name).strip()
        if not new_name:
            raise ValueError("business name is required")
        new_abn = match.abn if abn is None else str(abn).strip()
        new_year = match.tax_year if tax_year is None else int(tax_year)
        new_gst = match.gst if gst is None else float(gst)
        if any(w.bas_name != match.bas_name and w.tax_year == new_year
               and w.business_name.lower() == new_name.lower()
               for w in existing):
            raise ValueError(f"a worksheet already exists for {new_name} in "
                             f"{new_year - 1}-{str(new_year)[2:]}")
        self.con.execute(
            "UPDATE bas SET business_name = ?, abn = ?, tax_year = ?, gst = ? "
            "WHERE bas_name = ?",
            (new_name, new_abn, new_year, new_gst, match.bas_name))
        self.con.commit()
        updated = Worksheet(new_year, new_name, new_abn, match.bas_name,
                            new_gst, match.complete, match.created_date)
        try:
            ws.tax_year = updated.tax_year
            ws.business_name = updated.business_name
            ws.abn = updated.abn
            ws.gst = updated.gst
        except Exception:
            pass
        return updated

    def set_worksheet_complete(self, ws, complete=True):
        """Persist a worksheet's Completed status in bas.complete (TRUE/FALSE)."""
        self._ensure_writable()
        bas_name = getattr(ws, "bas_name", ws if isinstance(ws, str) else None)
        if not bas_name:
            raise KeyError("worksheet is required")
        row = self.con.execute(
            "SELECT bas_name FROM bas WHERE bas_name = ?", (bas_name,)).fetchone()
        if row is None:
            raise KeyError(f"no worksheet {bas_name!r}")
        if isinstance(complete, str):
            value = complete.strip().upper() in (
                "TRUE", "1", "YES", "Y", "COMPLETE", "COMPLETED")
        else:
            value = bool(complete)
        flag = "TRUE" if value else "FALSE"
        self.con.execute(
            "UPDATE bas SET complete = ? WHERE bas_name = ?", (flag, bas_name))
        self.con.commit()
        try:
            ws.complete = value
        except Exception:
            pass
        for w in self.worksheets():
            if w.bas_name == bas_name:
                return w
        return None

    def delete_worksheet(self, ws):
        """Delete a worksheet and its five tables."""
        self._ensure_writable()
        tables = [self._table(ws, kind) for kind in KINDS]
        self.backup()
        with self.transaction():
            for table in tables:
                self.con.execute(f'DROP TABLE IF EXISTS "{table}"')
            self.con.execute("DELETE FROM bas WHERE bas_name = ?", (ws.bas_name,))

    def duplicate_worksheet(self, ws=None, tax_year=None, business_name=None,
                            gst=None, abn=None, copy_categories=True,
                            source=None):
        """Create a new worksheet mirroring ws (schemas/categories, no transactions).

        The explicit source worksheet supplies the cloned schemas and, when
        copy_categories is true, the category rows copied into the new
        worksheet. The new worksheet is for tax_year (default: source year + 1).
        """
        self._ensure_writable()
        src = ws if ws is not None else source
        if src is None:
            raise ValueError("source worksheet is required")
        if isinstance(src, str):
            match = next((w for w in self.worksheets() if w.bas_name == src), None)
            if match is None:
                raise ValueError(f"source worksheet {src!r} was not found")
            src = match
        return self.create_worksheet(
            business_name if business_name is not None else src.business_name,
            src.abn if abn is None else abn,
            (src.tax_year + 1) if tax_year is None else tax_year,
            src.gst if gst is None else gst,
            copy_categories=copy_categories,
            source=src)
