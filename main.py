from __future__ import annotations

import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Property,
    Qt,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QStandardPaths, QSettings


# ---------------------------------------------------------------------------
# Persian/Jalali date helpers (standard-library only)
# ---------------------------------------------------------------------------
PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
APP_VERSION = "1.0"

PERSIAN_MONTHS = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]


def system_local_now() -> datetime:
    """Return the computer's current local date/time (OS clock and timezone)."""
    return datetime.now()


def system_local_date() -> date:
    """Return today's date according to the computer's system clock."""
    return system_local_now().date()


def fa_digits(value: Any) -> str:
    return str(value).translate(PERSIAN_DIGITS)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    gdm = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
        + (gy2 + 399) // 400 + gd + gdm[gm - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + days // 31
        jd = 1 + days % 31
    else:
        jm = 7 + (days - 186) // 30
        jd = 1 + (days - 186) % 30
    return jy, jm, jd


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    jy += 1595
    days = -355668 + 365 * jy + (jy // 33) * 8 + ((jy % 33 + 3) // 4) + jd
    if jm < 7:
        days += (jm - 1) * 31
    else:
        days += (jm - 7) * 30 + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        gy += 100 * ((days - 1) // 36524)
        days = (days - 1) % 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    month_days = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 1
    while gm <= 12 and gd > month_days[gm - 1]:
        gd -= month_days[gm - 1]
        gm += 1
    return date(gy, gm, gd)


def jalali_month_length(year: int, month: int) -> int:
    if month <= 6:
        return 31
    if month <= 11:
        return 30
    start = jalali_to_gregorian(year, 12, 1)
    next_start = jalali_to_gregorian(year + 1, 1, 1)
    return (next_start - start).days


def jalali_string(iso_date: str) -> str:
    try:
        d = date.fromisoformat(iso_date)
        jy, jm, jd = gregorian_to_jalali(d.year, d.month, d.day)
        return f"{fa_digits(jd)} {PERSIAN_MONTHS[jm - 1]} {fa_digits(jy)}"
    except (ValueError, TypeError):
        return ""


# ---------------------------------------------------------------------------
# SQLite repository
# ---------------------------------------------------------------------------
class Repository:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self._create_schema()
        self._run_one_time_migrations()

    def _create_schema(self) -> None:
        self.conn.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                quantity TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT '',
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                created_by TEXT NOT NULL DEFAULT '',
                updated_by TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS app_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        # Upgrade databases created by earlier prototypes without losing user data.
        columns = {row[1] for row in self.conn.execute("PRAGMA table_info(conversations)")}
        if "created_by" not in columns:
            self.conn.execute("ALTER TABLE conversations ADD COLUMN created_by TEXT NOT NULL DEFAULT ''")
        if "updated_by" not in columns:
            self.conn.execute("ALTER TABLE conversations ADD COLUMN updated_by TEXT NOT NULL DEFAULT ''")
        # Legacy prototype used the generic sender label "شما". It cannot
        # safely be assigned to the newly entered operator identity.
        self.conn.execute("UPDATE messages SET sender='کاربر قبلی' WHERE sender='شما'")
        self.conn.execute("UPDATE conversations SET created_by='کاربر قبلی' WHERE created_by=''")
        self.conn.execute("UPDATE conversations SET updated_by='کاربر قبلی' WHERE updated_by=''")
        self.conn.commit()

    def _run_one_time_migrations(self) -> None:
        """Run legacy cleanup once, never against cubes created in later sessions."""
        migration_key = "legacy_demo_cubes_removed_v1"
        migrated = self.conn.execute(
            "SELECT value FROM app_meta WHERE key=?", (migration_key,)
        ).fetchone()
        if migrated and migrated[0] == "1":
            return

        sample_titles = (
            "کاغذ A4",
            "کارتریج چاپگر",
            "تونر مشکی",
            "دفتر ۱۰۰ برگ",
        )
        placeholders = ",".join("?" for _ in sample_titles)
        with self.conn:
            # This exact legacy signature is removed once only. Later records,
            # even if they reuse these titles or usernames, are preserved.
            self.conn.execute(
                f"DELETE FROM conversations WHERE created_by=? AND title IN ({placeholders})",
                ("کاربر نمونه", *sample_titles),
            )
            self.conn.execute(
                "INSERT OR REPLACE INTO app_meta(key,value) VALUES(?, '1')",
                (migration_key,),
            )

    def add_message(self, cid: int, sender: str, text: str, stamp: str | None = None, commit: bool = True) -> None:
        stamp = stamp or system_local_now().isoformat(timespec="seconds")
        self.conn.execute(
            "INSERT INTO messages(conversation_id,sender,text,created_at) VALUES(?,?,?,?)",
            (cid, sender, text, stamp),
        )
        if commit:
            self.conn.commit()

    def conversations(self) -> list[dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC, id DESC").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["activity_date"] = item["updated_at"][:10]
            item["message_count"] = self.conn.execute(
                "SELECT COUNT(*) FROM messages WHERE conversation_id=?", (item["id"],)
            ).fetchone()[0]
            result.append(item)
        return result

    def messages(self, cid: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY id ASC", (cid,)
        ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation(self, cid: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        return dict(row) if row else None

    def create_conversation(self, title: str, actor: str) -> int:
        now = system_local_now().isoformat(timespec="seconds")
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO conversations(title,status,created_at,updated_at,created_by,updated_by) VALUES(?,?,?,?,?,?)",
                (title, "pending", now, now, actor, actor),
            )
            conversation_id = int(cur.lastrowid)
            self.add_message(
                conversation_id, actor,
                "این مکعب ایجاد شد و در انتظار بررسی قرار گرفت.",
                now, commit=False,
            )
        return conversation_id

    def send_message(self, cid: int, sender: str, text: str) -> bool:
        """Insert a message and update conversation state in one transaction."""
        now = system_local_now().isoformat(timespec="seconds")
        with self.conn:
            row = self.conn.execute(
                "SELECT status FROM conversations WHERE id=?", (cid,)
            ).fetchone()
            if row is None or row["status"] == "approved2":
                return False
            next_status = row["status"]
            if next_status in ("approved1", "rejected"):
                next_status = "pending"
            self.conn.execute(
                "UPDATE conversations SET status=?, updated_at=?, updated_by=? WHERE id=?",
                (next_status, now, sender, cid),
            )
            self.conn.execute(
                "INSERT INTO messages(conversation_id,sender,text,created_at) VALUES(?,?,?,?)",
                (cid, sender, text, now),
            )
        return True

    def save_decision(
        self, cid: int, actor: str, approve: bool,
        quantity: str = "", source: str = "", reason: str = "",
    ) -> bool:
        """Save a decision and its audit message atomically."""
        now = system_local_now().isoformat(timespec="seconds")
        with self.conn:
            row = self.conn.execute(
                "SELECT status FROM conversations WHERE id=?", (cid,)
            ).fetchone()
            if row is None or row["status"] == "approved2":
                return False

            if approve:
                next_status = "approved2" if row["status"] == "approved1" else "approved1"
                self.conn.execute(
                    "UPDATE conversations SET status=?, quantity=?, source=?, reason='', updated_at=?, updated_by=? WHERE id=?",
                    (next_status, quantity, source, now, actor, cid),
                )
                message = (
                    f"{STATUS_LABELS[next_status]} ثبت شد. "
                    f"تعداد: {quantity} | منبع: {source}"
                )
            else:
                next_status = "rejected"
                self.conn.execute(
                    "UPDATE conversations SET status=?, reason=?, updated_at=?, updated_by=? WHERE id=?",
                    (next_status, reason, now, actor, cid),
                )
                message = f"مخالفت ثبت شد: {reason}"

            self.conn.execute(
                "INSERT INTO messages(conversation_id,sender,text,created_at) VALUES(?,?,?,?)",
                (cid, actor, message, now),
            )
        return True

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

    def update_conversation(self, cid: int, **fields: str) -> None:
        allowed = {"status", "quantity", "source", "reason", "updated_at", "created_by", "updated_by"}
        fields = {key: value for key, value in fields.items() if key in allowed}
        if not fields:
            return
        assignments = ", ".join(f"{key}=?" for key in fields)
        with self.conn:
            self.conn.execute(
                f"UPDATE conversations SET {assignments} WHERE id=?",
                (*fields.values(), cid),
            )

    def history(self, days: int = 15) -> list[dict[str, str]]:
        since = (system_local_date() - timedelta(days=days - 1)).isoformat()
        rows = self.conn.execute(
            "SELECT title, updated_at FROM conversations WHERE substr(updated_at,1,10)>=? ORDER BY updated_at DESC",
            (since,),
        ).fetchall()
        return [
            {"title": row["title"], "date": row["updated_at"][:10], "dateLabel": jalali_string(row["updated_at"][:10])}
            for row in rows
        ]

    def activity_dates(self) -> set[str]:
        return {row[0] for row in self.conn.execute("SELECT DISTINCT substr(updated_at,1,10) FROM conversations")}


# ---------------------------------------------------------------------------
# Qt list models
# ---------------------------------------------------------------------------
class DictListModel(QAbstractListModel):
    def __init__(self, role_names: dict[str, bytes], parent: QObject | None = None):
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []
        # QAbstractItemModel.roleNames() must return role IDs mapped to
        # QByteArray names. The previous implementation iterated the dict
        # keys as plain str, then called .decode() on str in data(); every
        # model lookup therefore failed and QML received empty role values.
        self._roles = {
            int(Qt.ItemDataRole.UserRole) + i + 1: QByteArray(role_name.encode("utf-8"))
            for i, role_name in enumerate(role_names.keys())
        }

    def roleNames(self):  # noqa: N802 - Qt API
        return self._roles

    def rowCount(self, parent=QModelIndex()):  # noqa: N802 - Qt API
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 - Qt API
        if not index.isValid() or index.row() < 0 or index.row() >= len(self._rows):
            return None
        role_name = self._roles.get(int(role))
        if role_name is None:
            return None
        key = bytes(role_name).decode("utf-8")
        return self._rows[index.row()].get(key)

    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()


class ConversationModel(DictListModel):
    def __init__(self):
        super().__init__({
            "id": b"id", "title": b"title", "status": b"status",
            "statusLabel": b"statusLabel", "quantity": b"quantity",
            "source": b"source", "reason": b"reason", "activityDate": b"activityDate",
            "messageCount": b"messageCount", "updatedBy": b"updatedBy",
        })


class MessageModel(DictListModel):
    def __init__(self):
        super().__init__({
            "id": b"id", "sender": b"sender", "text": b"text",
            "time": b"time", "isMine": b"isMine",
        })


class HistoryModel(DictListModel):
    def __init__(self):
        super().__init__({"title": b"title", "date": b"date", "dateLabel": b"dateLabel"})


# ---------------------------------------------------------------------------
# Application controller / business logic
# ---------------------------------------------------------------------------
STATUS_LABELS = {
    "pending": "در انتظار بررسی",
    "rejected": "مخالفت",
    "approved1": "تأیید مرحله اول",
    "approved2": "تأیید مرحله دوم",
}


class AppController(QObject):
    dataChanged = Signal()
    currentConversationChanged = Signal()
    calendarChanged = Signal()
    notification = Signal(str)

    def __init__(self, repo: Repository):
        super().__init__()
        self.repo = repo
        self.conversationsModel = ConversationModel()
        self.messagesModel = MessageModel()
        self.historyModel = HistoryModel()
        self._current_id = 0
        self._settings = QSettings("JamPogeun", "JamPogeun")
        self._username = ""
        self._last_username = str(self._settings.value("last_username", "") or "")
        self._logged_in = False
        # On launch, show only the day indicated by the computer's system clock.
        # A manually selected date is kept unchanged by ordinary data refreshes.
        today = system_local_date()
        today_iso = today.isoformat()
        self._selected_date = today_iso
        today_jy, today_jm, _ = gregorian_to_jalali(today.year, today.month, today.day)
        self._jalali_year = today_jy
        self._jalali_month = today_jm
        self._selected_calendar_date = today_iso
        self._refresh_all()

    def _refresh_all(self):
        self._refresh_conversations()
        self._refresh_history()
        self._refresh_calendar()
        self._refresh_messages()
        self.dataChanged.emit()

    def _refresh_conversations(self):
        rows = self.repo.conversations()
        if self._selected_date:
            rows = [row for row in rows if row["activity_date"] == self._selected_date]
        formatted = []
        for row in rows:
            row["statusLabel"] = STATUS_LABELS.get(row["status"], row["status"])
            row["activityDate"] = jalali_string(row["activity_date"])
            row["updatedBy"] = row.get("updated_by", "") or row.get("created_by", "") or "—"
            formatted.append(row)
        self.conversationsModel.set_rows(formatted)

    def _refresh_history(self):
        self.historyModel.set_rows(self.repo.history(15))

    def _refresh_messages(self):
        if not self._current_id:
            self.messagesModel.set_rows([])
            return
        rows = self.repo.messages(self._current_id)
        formatted = []
        for row in rows:
            created = datetime.fromisoformat(row["created_at"])
            formatted.append({
                **row,
                "time": fa_digits(created.strftime("%H:%M")),
                "isMine": bool(self._username) and row["sender"] == self._username,
            })
        self.messagesModel.set_rows(formatted)

    def _refresh_calendar(self):
        first = jalali_to_gregorian(self._jalali_year, self._jalali_month, 1)
        offset = (first.weekday() + 2) % 7  # Saturday-first calendar
        start = first - timedelta(days=offset)
        activity = self.repo.activity_dates()
        days = []
        for index in range(42):
            current = start + timedelta(days=index)
            jy, jm, jd = gregorian_to_jalali(current.year, current.month, current.day)
            iso = current.isoformat()
            days.append({
                "day": fa_digits(jd),
                "date": iso,
                "inMonth": jm == self._jalali_month and jy == self._jalali_year,
                "hasItems": iso in activity,
                "selected": iso == self._selected_calendar_date,
                "isToday": iso == system_local_date().isoformat(),
            })
        self._calendar_days = days
        self.calendarChanged.emit()

    def _current(self) -> dict[str, Any] | None:
        return self.repo.get_conversation(self._current_id) if self._current_id else None

    @Property(QObject, constant=True)
    def conversationModel(self):
        return self.conversationsModel

    @Property(QObject, constant=True)
    def messageModel(self):
        return self.messagesModel

    @Property(QObject, constant=True)
    def historyModelProperty(self):
        return self.historyModel

    @Property(str, notify=dataChanged)
    def username(self):
        return self._username

    @Property(str, notify=dataChanged)
    def lastUsername(self):
        return self._last_username

    @Property(bool, notify=dataChanged)
    def isLoggedIn(self):
        return self._logged_in

    @Property(int, notify=dataChanged)
    def conversationCount(self):
        return self.conversationsModel.rowCount()

    @Property(int, notify=currentConversationChanged)
    def currentId(self):
        return self._current_id

    @Property(str, notify=currentConversationChanged)
    def currentTitle(self):
        item = self._current()
        return item["title"] if item else ""

    @Property(str, notify=currentConversationChanged)
    def currentStatus(self):
        item = self._current()
        return item["status"] if item else ""

    @Property(str, notify=currentConversationChanged)
    def currentStatusLabel(self):
        item = self._current()
        return STATUS_LABELS.get(item["status"], "") if item else ""

    @Property(str, notify=currentConversationChanged)
    def currentQuantity(self):
        item = self._current()
        return item["quantity"] if item else ""

    @Property(str, notify=currentConversationChanged)
    def currentSource(self):
        item = self._current()
        return item["source"] if item else ""

    @Property(str, notify=currentConversationChanged)
    def currentReason(self):
        item = self._current()
        return item["reason"] if item else ""

    @Property(bool, notify=currentConversationChanged)
    def currentIsClosed(self):
        item = self._current()
        return bool(item and item["status"] == "approved2")

    @Property(str, notify=currentConversationChanged)
    def approvalButtonLabel(self):
        item = self._current()
        if not item:
            return "تأیید / مخالفت"
        return "تأیید مرحله دوم" if item["status"] == "approved1" else "تأیید مرحله اول"

    @Property("QVariantList", notify=calendarChanged)
    def calendarDays(self):
        return getattr(self, "_calendar_days", [])

    @Property(str, notify=calendarChanged)
    def calendarTitle(self):
        return f"{PERSIAN_MONTHS[self._jalali_month - 1]} {fa_digits(self._jalali_year)}"

    @Property(str, notify=calendarChanged)
    def selectedDateLabel(self):
        return jalali_string(self._selected_calendar_date)

    @Property(str, notify=dataChanged)
    def filterLabel(self):
        return jalali_string(self._selected_date) if self._selected_date else ""

    @Slot(str, result=bool)
    def login(self, username: str) -> bool:
        username = " ".join((username or "").strip().split())
        if not username:
            self.notification.emit("برای ورود، نام کاربری را وارد کنید.")
            return False
        if len(username) > 32:
            self.notification.emit("نام کاربری نباید بیشتر از ۳۲ نویسه باشد.")
            return False
        self._username = username
        self._last_username = username
        self._settings.setValue("last_username", username)
        self._logged_in = True
        self._refresh_messages()
        self.dataChanged.emit()
        self.currentConversationChanged.emit()
        self.notification.emit(f"خوش آمدید، {username}.")
        return True

    @Slot()
    def logout(self):
        self._logged_in = False
        self._username = ""
        self._current_id = 0
        self._refresh_messages()
        self.currentConversationChanged.emit()
        self.dataChanged.emit()

    @Slot(int, result=bool)
    def openConversation(self, conversation_id: int) -> bool:
        item = self.repo.get_conversation(int(conversation_id))
        if not item:
            return False
        self._current_id = int(conversation_id)
        self._refresh_messages()
        self.currentConversationChanged.emit()
        return True

    @Slot(str, result=bool)
    def createConversation(self, title: str) -> bool:
        title = (title or "").strip()
        if not title:
            self.notification.emit("نام مکعب را وارد کنید.")
            return False
        if not self._logged_in:
            self.notification.emit("ابتدا وارد برنامه شوید.")
            return False
        try:
            cid = self.repo.create_conversation(title, self._username)
        except sqlite3.Error as exc:
            print(f"Database error while creating cube: {exc}", file=sys.stderr)
            self.notification.emit("ساخت مکعب انجام نشد؛ خطای ذخیره‌سازی رخ داد.")
            return False
        today = system_local_date()
        today_iso = today.isoformat()
        self._selected_date = today_iso
        self._selected_calendar_date = today_iso
        self._jalali_year, self._jalali_month, _ = gregorian_to_jalali(today.year, today.month, today.day)
        self._current_id = cid
        self._refresh_all()
        self.currentConversationChanged.emit()
        self.notification.emit("مکعب جدید ساخته شد.")
        return True

    @Slot(str, result=bool)
    def sendMessage(self, text: str) -> bool:
        text = (text or "").strip()
        if not self._logged_in:
            self.notification.emit("ابتدا وارد برنامه شوید.")
            return False
        item = self._current()
        if not item or not text:
            return False
        if item["status"] == "approved2":
            self.notification.emit("این گفت‌وگو با تأیید مرحله دوم بسته شده است.")
            return False
        try:
            saved = self.repo.send_message(self._current_id, self._username, text)
        except sqlite3.Error as exc:
            print(f"Database error while sending message: {exc}", file=sys.stderr)
            self.notification.emit("پیام ذخیره نشد؛ خطای ذخیره‌سازی رخ داد.")
            return False
        if not saved:
            self.notification.emit("ارسال پیام انجام نشد.")
            return False
        self._refresh_all()
        self.currentConversationChanged.emit()
        return True

    @Slot(bool, str, str, str, result=bool)
    def submitDecision(self, approve: bool, quantity: str, source: str, reason: str) -> bool:
        if not self._logged_in:
            self.notification.emit("ابتدا وارد برنامه شوید.")
            return False
        item = self._current()
        if not item:
            self.notification.emit("گفت‌وگویی برای ثبت تصمیم انتخاب نشده است.")
            return False
        if item["status"] == "approved2":
            self.notification.emit("این گفت‌وگو نهایی شده است.")
            return False

        quantity = (quantity or "").strip()
        source = (source or "").strip()
        reason = (reason or "").strip()
        if approve and (not quantity or not source):
            self.notification.emit("لطفاً تعداد و منبع را وارد کنید.")
            return False
        if not approve and not reason:
            self.notification.emit("لطفاً علت مخالفت را وارد کنید.")
            return False

        try:
            saved = self.repo.save_decision(
                self._current_id, self._username, approve, quantity, source, reason
            )
        except sqlite3.Error as exc:
            print(f"Database error while saving decision: {exc}", file=sys.stderr)
            self.notification.emit("تصمیم ذخیره نشد؛ خطای ذخیره‌سازی رخ داد.")
            return False
        if not saved:
            self.notification.emit("ثبت تصمیم انجام نشد؛ ممکن است گفت‌وگو بسته شده باشد.")
            return False

        updated = self._current()
        label = STATUS_LABELS.get(updated["status"], "تصمیم") if updated else "تصمیم"
        self._refresh_all()
        self.currentConversationChanged.emit()
        self.notification.emit(f"{label} ثبت شد.")
        return True

    @Slot(str)
    def selectCalendarDate(self, iso_date: str):
        try:
            date.fromisoformat(iso_date)
        except (TypeError, ValueError):
            return
        self._selected_calendar_date = iso_date
        self._selected_date = iso_date
        selected = date.fromisoformat(iso_date)
        self._jalali_year, self._jalali_month, _ = gregorian_to_jalali(selected.year, selected.month, selected.day)
        self._refresh_conversations()
        self._refresh_calendar()
        self.dataChanged.emit()

    @Slot(int)
    def changeMonth(self, delta: int):
        month = self._jalali_month + int(delta)
        year = self._jalali_year
        if month < 1:
            month = 12
            year -= 1
        elif month > 12:
            month = 1
            year += 1
        self._jalali_year, self._jalali_month = year, month
        self._refresh_calendar()

    @Slot(str)
    def openHistoryItem(self, iso_date: str):
        self.selectCalendarDate(iso_date)


# ---------------------------------------------------------------------------
# Application entry point
# ---------------------------------------------------------------------------
def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setApplicationName("JamPogeun")
    app.setOrganizationName("JamPogeun")
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    repo = Repository(data_dir / "jampogeun.sqlite3")
    controller = AppController(repo)
    app.aboutToQuit.connect(repo.close)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("appController", controller)
    qml_path = Path(__file__).resolve().parent / "qml" / "Main.qml"
    engine.rootContext().setContextProperty("APP_VERSION", APP_VERSION)
    print(f"JamPogeun v{APP_VERSION} | Loading QML: {qml_path}", flush=True)
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        repo.close()
        print("JamPogeun: QML failed to load; see the error messages above.", file=sys.stderr)
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
