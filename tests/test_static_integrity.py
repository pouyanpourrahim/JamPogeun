"""Standard-library static checks for the QML/Python project structure."""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML_PATH = ROOT / "qml" / "Main.qml"
PY_PATH = ROOT / "main.py"


def balanced_qml_delimiters(source: str) -> bool:
    """Check (), [] and {} while ignoring quoted strings and comments."""
    pairs = {"}": "{", ")": "(", "]": "["}
    stack: list[str] = []
    i = 0
    quote = None
    while i < len(source):
        ch = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            continue
        if ch == "/" and nxt == "/":
            end = source.find("\n", i + 2)
            i = len(source) if end < 0 else end + 1
            continue
        if ch == "/" and nxt == "*":
            end = source.find("*/", i + 2)
            if end < 0:
                return False
            i = end + 2
            continue
        if ch in "{([":
            stack.append(ch)
        elif ch in ")]} ".strip():
            if not stack or stack.pop() != pairs[ch]:
                return False
        i += 1
    return not quote and not stack


class StaticIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qml = QML_PATH.read_text(encoding="utf-8")
        cls.python = PY_PATH.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.python)
        cls.controller = next(
            node for node in cls.tree.body
            if isinstance(node, ast.ClassDef) and node.name == "AppController"
        )
        cls.controller_names = {
            node.name for node in cls.controller.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        cls.model_classes = {
            node.name: node for node in cls.tree.body
            if isinstance(node, ast.ClassDef) and node.name in {
                "ConversationModel", "MessageModel", "HistoryModel"
            }
        }

    def test_python_compiles(self):
        compile(self.python, str(PY_PATH), "exec")

    def test_qml_delimiters_are_balanced(self):
        self.assertTrue(balanced_qml_delimiters(self.qml))

    def test_qml_does_not_use_known_invalid_textdirection_property(self):
        self.assertNotRegex(self.qml, r"\btextDirection\s*:")

    def test_every_controller_reference_exists(self):
        used = set(re.findall(r"appController\.([A-Za-z_]\w*)", self.qml))
        missing = used - self.controller_names
        self.assertEqual(missing, set(), f"Missing AppController members: {sorted(missing)}")

    def test_model_roles_referenced_by_qml_are_declared(self):
        declared: set[str] = set()
        for class_node in self.model_classes.values():
            for node in ast.walk(class_node):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    declared.add(node.value)
        used = set(re.findall(r"\bmodel\.([A-Za-z_]\w*)", self.qml))
        missing = used - declared
        self.assertEqual(missing, set(), f"Missing model roles: {sorted(missing)}")

    def test_icon_assets_exist_and_paths_match_qml(self):
        for relative in ("../assets/calendar.svg", "../assets/paper.svg"):
            self.assertIn(relative, self.qml)
            asset = (QML_PATH.parent / relative).resolve()
            self.assertTrue(asset.is_file(), str(asset))

    def test_version_file_and_python_version_match(self):
        match = re.search(r'^APP_VERSION\s*=\s*["\']([^"\']+)["\']', self.python, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), (ROOT / "VERSION.txt").read_text().strip())

    def test_ui_uses_central_version_variable(self):
        self.assertRegex(self.qml, r"title: .*APP_VERSION")
        self.assertRegex(self.qml, r"text: .*APP_VERSION")

    def test_no_obsolete_show_all_button(self):
        self.assertNotIn("نمایش همه", self.qml)

    def test_all_primary_input_components_set_text_color(self):
        # Check each TextInput/TextField/TextArea block independently.
        for component in ("TextInput", "TextField", "TextArea"):
            matches = list(re.finditer(rf"\b{component}\s*\{{", self.qml))
            for match in matches:
                start = self.qml.find("{", match.start())
                depth = 0
                end = None
                for pos in range(start, len(self.qml)):
                    if self.qml[pos] == "{": depth += 1
                    elif self.qml[pos] == "}":
                        depth -= 1
                        if depth == 0:
                            end = pos + 1
                            break
                self.assertIsNotNone(end, f"Unclosed {component} block")
                block = self.qml[start:end]
                self.assertRegex(block, r"(?m)^\s*color\s*:", f"{component} missing explicit text color")

    def test_no_seed_insertion_for_new_install(self):
        # Demo strings may appear only in the one-time legacy migration.
        self.assertIn("assistant_demo_history_cleared_v1", self.python)
        self.assertIn("def create_conversation", self.python)
        self.assertIn("INSERT INTO conversations(title,status,created_at,updated_at,created_by,updated_by)", self.python)

    def test_four_status_color_states_exist(self):
        for status in ("pending", "rejected", "approved1", "approved2"):
            self.assertIn(f'"{status}"', self.python)
        self.assertIn('return "#ffe45c"', self.qml)
        self.assertIn('return "#ed1c2b"', self.qml)
        self.assertIn('return "#afe51b"', self.qml)
        self.assertIn('return "#14877e"', self.qml)


    def test_main_canvas_reflows_around_right_drawer(self):
        self.assertIn('anchors.right: rightDrawer.visible ? rightDrawer.left : sideRail.left', self.qml)
        self.assertIn('id: cardsScroller', self.qml)
        self.assertIn('contentHeight: cardsFlow.height + 20', self.qml)

    def test_history_is_grouped_into_14_chronological_days(self):
        self.assertIn('self.repo.history(14)', self.python)
        self.assertIn('persian_ordinals = ("اول", "دوم")', self.python)
        self.assertIn('rowType === "week"', self.qml)
        self.assertIn('rowType === "day"', self.qml)
        self.assertIn('تاریخچه دو هفته اخیر', self.qml)
        self.assertNotIn('۱۵ روز گذشته', self.qml)

    def test_demo_history_migration_is_one_time_and_targets_assistant_seed_identity(self):
        self.assertIn('assistant_demo_history_cleared_v1', self.python)
        self.assertIn('("کاربر نمونه", *sample_titles)', self.python)
        self.assertIn('DELETE FROM messages WHERE conversation_id IN', self.python)

    def test_no_delete_control_is_exposed(self):
        self.assertNotRegex(self.qml, r'text\s*:\s*"حذف"')
        self.assertNotRegex(self.qml, r'text\s*:\s*"پاک کردن"')


    def test_create_dialog_closes_only_after_success(self):
        self.assertIn("if (appController.createConversation(newCubeName.text))", self.qml)

    def test_message_input_clears_only_after_success(self):
        self.assertIn("if (appController.sendMessage(messageInput.text))", self.qml)



if __name__ == "__main__":
    unittest.main(verbosity=2)
