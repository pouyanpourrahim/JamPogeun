"""Regression tests for the JamPogeun data/model layer.

Run on Windows from the project directory after installing requirements:
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import tempfile
import unittest
import sqlite3
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Qt

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main as app  # noqa: E402


_QT_APP = QCoreApplication.instance() or QCoreApplication([])


class JamPogeunRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.repo = app.Repository(self.db_path)
        self.controller = app.AppController(self.repo)
        self.controller.login("Test User")

    def tearDown(self):
        self.repo.conn.close()
        self.temp_dir.cleanup()

    def _role(self, model, name: str) -> int:
        for role_id, role_name in model.roleNames().items():
            if bytes(role_name).decode("utf-8") == name:
                return int(role_id)
        self.fail(f"Missing model role: {name}")

    def test_new_database_is_empty(self):
        self.assertEqual(self.repo.conversations(), [])
        self.assertEqual(self.controller.conversationCount, 0)

    def test_model_roles_return_values(self):
        model = app.ConversationModel()
        model.set_rows([{"id": 5, "title": "دفتر", "status": "pending"}])
        index = model.index(0, 0)
        self.assertEqual(model.data(index, self._role(model, "title")), "دفتر")
        self.assertEqual(model.data(index, self._role(model, "status")), "pending")

    def test_create_and_user_identity_persist(self):
        self.controller.createConversation("کاغذ A4")
        cid = self.controller.currentId
        self.assertGreater(cid, 0)
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["created_by"], "Test User")
        self.assertEqual(self.repo.messages(cid)[0]["sender"], "Test User")
        self.assertEqual(self.controller.conversationsModel._rows[0]["title"], "کاغذ A4")

    def test_approval_updates_status_and_model_roles(self):
        self.controller.createConversation("کاغذ A4")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(True, "12 بسته", "انبار", ""))
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["status"], "approved1")
        self.assertEqual(item["quantity"], "12 بسته")
        self.assertEqual(item["source"], "انبار")
        row = self.controller.conversationsModel._rows[0]
        self.assertEqual(row["status"], "approved1")
        self.assertEqual(row["title"], "کاغذ A4")

    def test_invalid_decision_does_not_report_success(self):
        self.controller.createConversation("کاغذ A4")
        self.assertFalse(self.controller.submitDecision(True, "", "انبار", ""))
        self.assertEqual(self.repo.get_conversation(self.controller.currentId)["status"], "pending")
        self.assertFalse(self.controller.submitDecision(False, "", "", "  "))
        self.assertEqual(self.repo.get_conversation(self.controller.currentId)["status"], "pending")

    def test_stage_one_reopens_after_message_and_keeps_defaults(self):
        self.controller.createConversation("کاغذ A4")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(True, "12", "انبار", ""))
        self.controller.sendMessage("لطفاً دوباره بررسی شود")
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["quantity"], "12")
        self.assertEqual(item["source"], "انبار")
        self.assertTrue(self.controller.submitDecision(True, "14", "انبار", ""))
        self.assertEqual(self.repo.get_conversation(cid)["status"], "approved1")
        self.assertTrue(self.controller.submitDecision(True, "14", "انبار", ""))
        self.assertEqual(self.repo.get_conversation(cid)["status"], "approved2")
        count = len(self.repo.messages(cid))
        self.controller.sendMessage("پیام ممنوع")
        self.assertEqual(len(self.repo.messages(cid)), count)

    def test_rejection_and_reopening(self):
        self.controller.createConversation("کارتریج")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(False, "", "", "مدل اشتباه است"))
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["status"], "rejected")
        self.assertEqual(item["reason"], "مدل اشتباه است")
        self.controller.sendMessage("اطلاعات اصلاح شد")
        self.assertEqual(self.repo.get_conversation(cid)["status"], "pending")

    def test_history_model_contains_recent_cube_names(self):
        self.controller.createConversation("مکعب تاریخچه")
        self.assertTrue(any(r["title"] == "مکعب تاریخچه" for r in self.controller.historyModel._rows))
        model = self.controller.historyModel
        cube_row = next(i for i, row in enumerate(model._rows) if row["rowType"] == "cube")
        index = model.index(cube_row, 0)
        self.assertEqual(model.data(index, self._role(model, "title")), "مکعب تاریخچه")
        self.assertTrue(model.data(index, self._role(model, "date")))


    def test_two_week_history_has_two_ascending_week_sections_and_14_days(self):
        rows = self.repo.history(14)
        week_rows = [row for row in rows if row["rowType"] == "week"]
        day_rows = [row for row in rows if row["rowType"] == "day"]
        self.assertEqual(len(week_rows), 2)
        self.assertEqual(len(day_rows), 14)
        self.assertIn("هفته اول", week_rows[0]["label"])
        self.assertIn("هفته دوم", week_rows[1]["label"])
        dates = [app.date.fromisoformat(row["date"]) for row in day_rows]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual((dates[-1] - dates[0]).days, 13)
        self.assertEqual(dates[-1], app.system_local_date())

    def test_two_week_history_places_cube_name_under_its_activity_date(self):
        self.controller.createConversation("مکعب تاریخ‌دار")
        cid = self.controller.currentId
        activity_day = app.system_local_date() - app.timedelta(days=2)
        stamp = app.datetime.combine(activity_day, app.datetime.min.time()).isoformat(timespec="seconds")
        self.repo.update_conversation(cid, created_at=stamp, updated_at=stamp)
        self.repo.conn.execute(
            "UPDATE messages SET created_at=? WHERE conversation_id=?",
            (stamp, cid),
        )
        self.repo.conn.commit()
        rows = self.repo.history(14)
        cube_rows = [row for row in rows if row["rowType"] == "cube"]
        self.assertTrue(any(row["title"] == "مکعب تاریخ‌دار" and row["date"] == activity_day.isoformat() for row in cube_rows))

    def test_opening_a_history_day_shows_cubes_with_message_activity_on_that_day(self):
        self.controller.createConversation("مکعب پیام قدیمی")
        cid = self.controller.currentId
        activity_day = app.system_local_date() - app.timedelta(days=3)
        stamp = app.datetime.combine(activity_day, app.datetime.min.time()).isoformat(timespec="seconds")
        self.repo.update_conversation(cid, created_at=stamp, updated_at=app.system_local_now().isoformat(timespec="seconds"))
        self.repo.conn.execute(
            "UPDATE messages SET created_at=? WHERE conversation_id=?", (stamp, cid)
        )
        self.repo.conn.commit()
        self.controller.openHistoryItem(activity_day.isoformat())
        self.assertEqual(self.controller.conversationCount, 1)
        self.assertEqual(self.controller.conversationsModel._rows[0]["title"], "مکعب پیام قدیمی")

    def test_two_week_history_includes_empty_day_rows(self):
        rows = self.repo.history(14)
        empty_days = [row for row in rows if row["rowType"] == "empty"]
        self.assertEqual(len(empty_days), 14)
        self.assertTrue(all(row["label"] == "مکعبی ثبت نشده است" for row in empty_days))

    def test_history_excludes_activity_older_than_two_week_window(self):
        recent_id = self.repo.create_conversation("اخیر", "Test User")
        old_id = self.repo.create_conversation("قدیمی", "Test User")
        old_stamp = (app.system_local_now() - app.timedelta(days=16)).isoformat(timespec="seconds")
        self.repo.update_conversation(old_id, created_at=old_stamp, updated_at=old_stamp)
        self.repo.conn.execute(
            "UPDATE messages SET created_at=? WHERE conversation_id=?", (old_stamp, old_id)
        )
        self.repo.conn.commit()
        titles = {r["title"] for r in self.repo.history(14) if r["rowType"] == "cube"}
        self.assertIn("اخیر", titles)
        self.assertNotIn("قدیمی", titles)

    def test_database_reload_retains_user_cubes(self):
        self.controller.createConversation("کاغذ A4")
        self.repo.conn.close()
        repo_again = app.Repository(self.db_path)
        try:
            self.assertEqual([r["title"] for r in repo_again.conversations()], ["کاغذ A4"])
        finally:
            repo_again.conn.close()

    def test_login_normalizes_username_and_rejects_blank(self):
        other = app.AppController(self.repo)
        self.assertFalse(other.login("   "))
        self.assertTrue(other.login("  Test   User  "))
        self.assertEqual(other.username, "Test User")
        self.assertEqual(other.lastUsername, "Test User")

    def test_login_rejects_overlong_username(self):
        other = app.AppController(self.repo)
        self.assertFalse(other.login("x" * 33))
        self.assertFalse(other.isLoggedIn)

    def test_create_requires_login_and_valid_title(self):
        other = app.AppController(self.repo)
        self.assertFalse(other.createConversation("بدون ورود"))
        self.assertTrue(other.login("Test User"))
        self.assertFalse(other.createConversation("   "))
        self.assertEqual(self.repo.conversations(), [])

    def test_create_conversation_returns_true_and_opens_it(self):
        self.assertTrue(self.controller.createConversation("مکعب تازه"))
        self.assertGreater(self.controller.currentId, 0)
        self.assertEqual(self.controller.currentTitle, "مکعب تازه")

    def test_empty_send_does_not_create_message(self):
        self.controller.createConversation("پیام خالی")
        cid = self.controller.currentId
        before = len(self.repo.messages(cid))
        self.assertFalse(self.controller.sendMessage("   "))
        self.assertEqual(len(self.repo.messages(cid)), before)

    def test_message_updates_operator_and_activity_time(self):
        self.controller.createConversation("ثبت فعالیت")
        cid = self.controller.currentId
        self.assertTrue(self.controller.sendMessage("پیام آزمایشی"))
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["updated_by"], "Test User")
        self.assertEqual(self.repo.messages(cid)[-1]["sender"], "Test User")

    def test_approved2_is_final_and_message_is_blocked(self):
        self.controller.createConversation("مکعب نهایی")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(True, "5", "انبار", ""))
        self.assertTrue(self.controller.submitDecision(True, "5", "انبار", ""))
        before = len(self.repo.messages(cid))
        self.assertFalse(self.controller.sendMessage("نباید ارسال شود"))
        self.assertFalse(self.controller.submitDecision(True, "6", "انبار", ""))
        self.assertEqual(len(self.repo.messages(cid)), before)
        self.assertEqual(self.repo.get_conversation(cid)["status"], "approved2")

    def test_rejection_can_be_reconsidered_after_new_message(self):
        self.controller.createConversation("مورد قابل بررسی")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(False, "", "", "اطلاعات ناقص"))
        self.assertTrue(self.controller.sendMessage("اطلاعات تکمیل شد"))
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["status"], "pending")
        self.assertTrue(self.controller.submitDecision(True, "10", "فروشگاه", ""))
        self.assertEqual(self.repo.get_conversation(cid)["status"], "approved1")

    def test_decision_is_saved_with_operator_name(self):
        self.controller.createConversation("نام ثبت‌کننده")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(False, "", "", "علت"))
        item = self.repo.get_conversation(cid)
        self.assertEqual(item["updated_by"], "Test User")
        self.assertEqual(self.repo.messages(cid)[-1]["sender"], "Test User")

    def test_calendar_has_42_days_and_marks_today(self):
        today = app.system_local_date().isoformat()
        days = self.controller.calendarDays
        self.assertEqual(len(days), 42)
        self.assertTrue(any(day["date"] == today and day["isToday"] and day["selected"] for day in days))

    def test_manual_date_selection_survives_refresh(self):
        selected = (app.system_local_date() - app.timedelta(days=2)).isoformat()
        self.controller.selectCalendarDate(selected)
        self.controller._refresh_all()
        self.assertEqual(self.controller.filterLabel, app.jalali_string(selected))
        self.assertEqual(self.controller._selected_date, selected)

    def test_new_cube_returns_selection_to_system_today(self):
        yesterday = (app.system_local_date() - app.timedelta(days=1)).isoformat()
        self.controller.selectCalendarDate(yesterday)
        self.assertTrue(self.controller.createConversation("مکعب امروز"))
        self.assertEqual(self.controller._selected_date, app.system_local_date().isoformat())

    def test_calendar_day_marker_tracks_saved_cube(self):
        self.controller.createConversation("نشانگر تقویم")
        today = app.system_local_date().isoformat()
        self.assertTrue(any(day["date"] == today and day["hasItems"] for day in self.controller.calendarDays))

    def test_history_model_role_names_are_qt_bytes(self):
        for model in (self.controller.conversationsModel, self.controller.messagesModel, self.controller.historyModel):
            for name in model.roleNames().values():
                self.assertIsInstance(name, bytes)
                name.decode("utf-8")

    def test_legacy_sample_cleanup_is_one_time_only(self):
        # Seed the old database before Repository runs its first migration.
        # Simulate an existing pre-migration DB with the legacy signature.
        legacy_path = Path(self.temp_dir.name) / "legacy.sqlite3"
        legacy = sqlite3.connect(legacy_path)
        legacy.executescript("""
            CREATE TABLE conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, status TEXT NOT NULL,
                quantity TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL DEFAULT '', updated_by TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL,
                sender TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL
            );
        """)
        stamp = app.system_local_now().isoformat(timespec="seconds")
        legacy.execute("INSERT INTO conversations(title,status,created_at,updated_at,created_by,updated_by) VALUES(?,?,?,?,?,?)", ("کاغذ A4", "pending", stamp, stamp, "کاربر نمونه", "کاربر نمونه"))
        legacy.commit(); legacy.close()
        migrated = app.Repository(legacy_path)
        try:
            self.assertEqual(migrated.conversations(), [])
            # After the once-only migration, a newly-created record with the
            # same title and operator identity must survive subsequent launches.
            migrated.create_conversation("کاغذ A4", "کاربر نمونه")
        finally:
            migrated.close()
        reopened = app.Repository(legacy_path)
        try:
            self.assertEqual([x["title"] for x in reopened.conversations()], ["کاغذ A4"])
        finally:
            reopened.close()

    def test_failed_decision_message_rolls_back_status_change(self):
        self.controller.createConversation("تراکنش تأیید")
        cid = self.controller.currentId
        self.repo.conn.execute("""
            CREATE TRIGGER fail_decision_message BEFORE INSERT ON messages
            WHEN NEW.text LIKE 'تأیید مرحله اول%'
            BEGIN SELECT RAISE(ABORT, 'test failure'); END;
        """)
        self.repo.conn.commit()
        self.assertFalse(self.controller.submitDecision(True, "4", "انبار", ""))
        self.assertEqual(self.repo.get_conversation(cid)["status"], "pending")
        self.repo.conn.execute("DROP TRIGGER fail_decision_message")
        self.repo.conn.commit()

    def test_failed_message_insert_rolls_back_reopening(self):
        self.controller.createConversation("تراکنش پیام")
        cid = self.controller.currentId
        self.assertTrue(self.controller.submitDecision(True, "4", "انبار", ""))
        self.repo.conn.execute("""
            CREATE TRIGGER fail_user_message BEFORE INSERT ON messages
            WHEN NEW.text='خطای آزمایشی'
            BEGIN SELECT RAISE(ABORT, 'test failure'); END;
        """)
        self.repo.conn.commit()
        self.assertFalse(self.controller.sendMessage("خطای آزمایشی"))
        self.assertEqual(self.repo.get_conversation(cid)["status"], "approved1")
        self.repo.conn.execute("DROP TRIGGER fail_user_message")
        self.repo.conn.commit()

    def test_repository_has_no_seed_cubes_on_fresh_database(self):
        new_path = Path(self.temp_dir.name) / "fresh.sqlite3"
        fresh = app.Repository(new_path)
        try:
            self.assertEqual(fresh.conversations(), [])
        finally:
            fresh.close()


    def test_jalali_round_trip_across_decades(self):
        start = app.date(1990, 1, 1)
        end = app.date(2041, 1, 1)
        span = (end - start).days
        for offset in range(0, span, 31):
            original = start + app.timedelta(days=offset)
            jy, jm, jd = app.gregorian_to_jalali(original.year, original.month, original.day)
            self.assertEqual(app.jalali_to_gregorian(jy, jm, jd), original)
        self.assertEqual(app.jalali_month_length(1403, 12), 30)
        self.assertEqual(app.jalali_month_length(1404, 12), 29)


    def test_upgrade_clears_all_four_assistant_seed_cubes_but_keeps_real_cubes(self):
        legacy_path = Path(self.temp_dir.name) / "seed_history.sqlite3"
        legacy = sqlite3.connect(legacy_path)
        legacy.execute("PRAGMA foreign_keys=ON")
        legacy.executescript("""
            CREATE TABLE conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, status TEXT NOT NULL,
                quantity TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL DEFAULT '', updated_by TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL,
                sender TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
            );
            CREATE TABLE app_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        # Simulate an existing v1.0 database whose earlier migration already ran.
        legacy.execute(
            "INSERT INTO app_meta(key,value) VALUES('legacy_demo_cubes_removed_v1','1')"
        )
        stamp = app.system_local_now().isoformat(timespec="seconds")
        demo_titles = ("کاغذ A4", "کارتریج چاپگر", "تونر مشکی", "دفتر ۱۰۰ برگ")
        for title in demo_titles:
            cur = legacy.execute(
                "INSERT INTO conversations(title,status,created_at,updated_at,created_by,updated_by) VALUES(?,?,?,?,?,?)",
                (title, "pending", stamp, stamp, "کاربر نمونه", "کاربر نمونه"),
            )
            legacy.execute(
                "INSERT INTO messages(conversation_id,sender,text,created_at) VALUES(?,?,?,?)",
                (cur.lastrowid, "کاربر نمونه", "پیام نمونه", stamp),
            )
        real = legacy.execute(
            "INSERT INTO conversations(title,status,created_at,updated_at,created_by,updated_by) VALUES(?,?,?,?,?,?)",
            ("مکعب واقعی", "pending", stamp, stamp, "Pou", "Pou"),
        )
        legacy.execute(
            "INSERT INTO messages(conversation_id,sender,text,created_at) VALUES(?,?,?,?)",
            (real.lastrowid, "Pou", "پیام واقعی", stamp),
        )
        legacy.commit()
        legacy.close()

        migrated = app.Repository(legacy_path)
        try:
            self.assertEqual([row["title"] for row in migrated.conversations()], ["مکعب واقعی"])
            self.assertEqual(len(migrated.messages(real.lastrowid)), 1)
            self.assertEqual(
                migrated.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1
            )
            # A later real item with a former demo title is not removed again.
            migrated.create_conversation("کاغذ A4", "Pou")
        finally:
            migrated.close()

        reopened = app.Repository(legacy_path)
        try:
            titles = {row["title"] for row in reopened.conversations()}
            self.assertEqual(titles, {"مکعب واقعی", "کاغذ A4"})
        finally:
            reopened.close()




if __name__ == "__main__":
    unittest.main(verbosity=2)
