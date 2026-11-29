"""Comprehensive unit & Qt headless UI tests for PathNote v1.2.0 features (#2, #3, #7, #8, #9, #10)."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent, QPixmap
from PySide6.QtWidgets import QApplication

from file_alias import __version__
from file_alias.config import ConfigManager
from file_alias.inline_sensor import InlineItemAnchor, InlineViewSnapshot
from file_alias.models import HoverTarget
from file_alias.pinyin_util import extract_pinyin_initials, match_pinyin_initials
from file_alias.storage import AliasStore
from file_alias.ui.batch_dialog import BatchAliasDialog
from file_alias.ui.edit_dialog import EditAliasDialog
from file_alias.ui.hover_bubble import HoverAliasBubble
from file_alias.ui.inline_overlay import InlineAliasOverlay, has_expandable_long_note
from file_alias.ui.main_window import MainWindow
from file_alias.ui.quick_search import QuickSearchLauncher
from file_alias.ui.theme import resolve_inline_color
from file_alias.ui.widgets import HotkeyRecorderButton, format_key_event_to_hotkey
from file_alias.updater import is_newer_version, parse_version_tuple


_APP = QApplication.instance() or QApplication([])


class TestV12Features(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.store = AliasStore(db_path=self.root / "v12.db")
        self.cfg_mgr = ConfigManager(config_path=self.root / "config.json")

    def tearDown(self) -> None:
        self.store.close()
        self._tmp.cleanup()

    def test_02_per_item_color_and_dark_adaptation(self) -> None:
        # Per-item non-default color overrides global fallback
        c_green = resolve_inline_color("#059669", fallback_hex="#0F6CBD", is_dark=False)
        self.assertEqual(c_green.name().lower(), "#059669")

        c_red_dark = resolve_inline_color("#DC2626", fallback_hex="#0F6CBD", is_dark=True)
        self.assertEqual(c_red_dark.name().lower(), "#f87171")

        # Default blue entry respects user's global fallback color
        c_fb = resolve_inline_color("#0F6CBD", fallback_hex="#6D28D9", is_dark=False)
        self.assertEqual(c_fb.name().lower(), "#6d28d9")

        # EditAliasDialog saves chosen semantic color & pinned flag
        f = self.root / "fw_prod.hex"
        f.write_bytes(b"hex")
        dlg = EditAliasDialog(self.store, initial_path=str(f))
        dlg._alias_edit.setText("量产稳定版固件")
        dlg._pick_color("#059669")
        dlg._pin_chk.setChecked(True)
        dlg._note_edit.setPlainText("V3.2 实测通过\n烧录前断开电机电源")
        dlg._on_save()

        saved = self.store.get(f)
        self.assertIsNotNone(saved)
        self.assertEqual(saved.color, "#059669")
        self.assertTrue(saved.pinned)
        self.assertIn("\n", saved.note)
        dlg.close()

    def test_03_pinyin_initials_search_and_pinning(self) -> None:
        self.assertEqual(extract_pinyin_initials("无刷电机闭环源码"), "wsdjbhym")
        self.assertGreater(match_pinyin_initials("wsdj", "无刷电机闭环源码"), 70)
        self.assertGreater(match_pinyin_initials("jlc", "四层驱动板打样光绘 · 可发嘉立创"), 40)
        # Polyphone test ('重' supports both 'z' and 'c')
        self.assertGreater(match_pinyin_initials("qz", "最优收敛权重"), 50)

        p1 = self.root / "stm32_foc_b2"
        p2 = self.root / "pcb_gerber_r3"
        p3 = self.root / "best_ep120.pt"
        p1.mkdir()
        p2.mkdir()
        p3.write_bytes(b"pt")

        self.store.upsert(p1, alias="无刷电机闭环源码", category="嵌入式", color="#059669")
        self.store.upsert(p2, alias="四层驱动板打样光绘", note="可直接发嘉立创打样", category="硬件")
        self.store.upsert(p3, alias="产线缺陷检测最优权重", category="深度学习")

        # Pure English-IME Pinyin initial searches
        hits_motor = self.store.search("wsdj")
        self.assertEqual([h.name for h in hits_motor], ["stm32_foc_b2"])

        hits_jlc = self.store.search("jlc")
        self.assertEqual([h.name for h in hits_jlc], ["pcb_gerber_r3"])

        hits_weight = self.store.search("qz")
        self.assertEqual([h.name for h in hits_weight], ["best_ep120.pt"])

        # Mixed English + Pinyin multi-token query
        hits_mix = self.store.search("stm32 bhym")
        self.assertEqual([h.name for h in hits_mix], ["stm32_foc_b2"])

        # Pinning moves item strictly to top of default listing
        self.assertTrue(self.store.set_pinned(p1, True))
        ordered = self.store.search("")
        self.assertEqual(ordered[0].name, "stm32_foc_b2")
        self.assertTrue(ordered[0].pinned)

        # QuickSearchLauncher initializes and refreshes with Pinyin query cleanly
        qs = QuickSearchLauncher(self.store)
        qs._search_edit.setText("wsdj")
        self.assertEqual(qs._list.count(), 1)
        qs.close()

    def test_07_long_note_hover_detection_and_bubble(self) -> None:
        self.assertFalse(has_expandable_long_note("核心源码", "", include_note=True))
        self.assertTrue(has_expandable_long_note("训练权重", "第一行参数\n第二行备注", include_note=True))
        self.assertTrue(has_expandable_long_note("训练权重", "输入分辨率640，batch=16，mAP达到98.6%最终版", include_note=True))
        self.assertTrue(has_expandable_long_note("训练权重", "简短说明", include_note=False))

        f = self.root / "best.pt"
        f.write_bytes(b"ok")
        entry = self.store.upsert(
            f,
            alias="产线检测最优权重",
            note="学习率 1e-4\nbatch=16，验证集 mAP 98.6%，勿删",
            category="深度学习",
            tags=["YOLOv8", "终稿"],
            color="#059669",
            pinned=True,
        )
        bubble = HoverAliasBubble()
        target = HoverTarget(path=str(f), item_name="best.pt", item_rect=(100, 100, 300, 130), cursor_pos=(180, 120), source="hover")
        bubble.show_for_target(entry, target, is_dark=True)
        self.assertTrue(bubble.isVisible())
        self.assertIn("98.6%", bubble._note_lbl.text())
        bubble.hide()
        bubble.close()

    def test_08_missing_path_detection_and_safe_purge(self) -> None:
        keep_f = self.root / "alive.py"
        del_f = self.root / "deleted.py"
        ren_old = self.root / "old_name.py"
        ren_new = self.root / "new_name.py"
        keep_f.write_text("1", encoding="utf-8")
        del_f.write_text("2", encoding="utf-8")
        ren_old.write_text("3", encoding="utf-8")

        self.store.upsert(keep_f, alias="保留脚本")
        self.store.upsert(del_f, alias="已删除旧文件")
        self.store.upsert(ren_old, alias="被改名的脚本")

        # Delete del_f permanently, rename ren_old -> ren_new
        del_f.unlink()
        os.rename(ren_old, ren_new)

        # list_missing_entries must heal ren_old via NTFS FileId and ONLY flag del_f!
        missing = self.store.list_missing_entries(reconcile_first=True)
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0].alias, "已删除旧文件")
        self.assertIsNotNone(self.store.get(ren_new))

        removed = self.store.purge_missing_entries(reconcile_first=False)
        self.assertEqual(removed, 1)
        self.assertEqual(self.store.count(), 2)
        self.assertIsNone(self.store.get(del_f))

    def test_09_icon_view_paint_and_batch_drag_drop_dialog(self) -> None:
        # 1. Verify Icon View & Details View paint cleanly with per-item colors
        overlay = InlineAliasOverlay(self.cfg_mgr)
        snap_icon = InlineViewSnapshot(
            hwnd=12345,
            host_rect=(0, 0, 800, 600),
            viewport_rect=(20, 60, 780, 580),
            is_dark_bg=False,
            items=(
                InlineItemAnchor("a", "exp_01", "论文终稿", "测试备注", "#059669", (40, 120, 140, 152)),
                InlineItemAnchor("b", "fw.hex", "旧版勿烧", "", "#DC2626", (180, 120, 280, 152)),
            ),
            is_icon_view=True,
        )
        overlay._snapshot = snap_icon
        overlay.resize(760, 520)
        pix = QPixmap(760, 520)
        overlay.render(pix)
        self.assertFalse(pix.isNull())
        overlay.close()

        # 2. Verify BatchAliasDialog saves multiple dropped items into chosen category + color + tags
        d1 = self.root / "exp_a"
        d2 = self.root / "exp_b"
        f3 = self.root / "readme.txt"
        d1.mkdir()
        d2.mkdir()
        f3.write_text("hi", encoding="utf-8")

        bdlg = BatchAliasDialog(self.store, [str(d1), str(d2), str(f3)], default_category="默认分类")
        self.store.add_category("批量实验")
        bdlg._populate_categories("批量实验")
        bdlg._pick_color("#6D28D9")
        bdlg._tags_edit.setText("毕设, 重点")
        bdlg._row_inputs[0][1].setText("实验组A")
        bdlg._row_inputs[1][1].setText("实验组B")
        # Leave 3rd blank -> should skip blank cleanly
        bdlg._on_save()
        self.assertEqual(bdlg.saved_count, 2)
        e_a = self.store.get(d1)
        self.assertIsNotNone(e_a)
        self.assertEqual(e_a.category, "批量实验")
        self.assertEqual(e_a.color, "#6D28D9")
        self.assertIn("毕设", e_a.tags)
        self.assertIsNone(self.store.get(f3))
        bdlg.close()

    def test_10_version_comparison_and_main_window_smoke(self) -> None:
        self.assertEqual(__version__, "1.2.0")
        self.assertEqual(parse_version_tuple("v1.2.0"), (1, 2, 0))
        self.assertTrue(is_newer_version("v1.2.1", "1.2.0"))
        self.assertTrue(is_newer_version("v1.10.0", "1.2.0"))
        self.assertFalse(is_newer_version("v1.2.0", "1.2.0"))
        self.assertFalse(is_newer_version("v1.1.9", "1.2.0"))

        # MainWindow smoke test with live pinned + colored + missing entries
        alive = self.root / "stm32_proj"
        alive.mkdir()
        self.store.upsert(alive, alias="无刷电机控制", color="#059669", pinned=True)
        self.store.upsert(self.root / "gone.bin", alias="已删固件", color="#DC2626")

        mw = MainWindow(self.store, self.cfg_mgr)
        mw.refresh_table()
        self.assertEqual(mw._list.count(), 2)
        self.assertFalse(mw._btn_purge.isHidden())
        self.assertIn("清理失效 (1)", mw._btn_purge.text())
        mw.close()

    def test_11_click_to_record_hotkey_button(self) -> None:
        # 1. Pure formatting checks
        combo, err = format_key_event_to_hotkey(
            int(Qt.Key.Key_D),
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
            ord("D"),
        )
        self.assertEqual(combo, "Ctrl+Shift+D")
        self.assertEqual(err, "")

        # Function key allowed standalone
        combo_fn, err_fn = format_key_event_to_hotkey(int(Qt.Key.Key_F8), Qt.KeyboardModifier.NoModifier, 0x77)
        self.assertEqual(combo_fn, "F8")
        self.assertEqual(err_fn, "")

        # Bare letter rejected to prevent breaking normal typing
        combo_bad, err_bad = format_key_event_to_hotkey(int(Qt.Key.Key_A), Qt.KeyboardModifier.NoModifier, ord("A"))
        self.assertEqual(combo_bad, "")
        self.assertTrue(bool(err_bad))

        # 2. Widget interactive capture: click -> press Ctrl+Alt+K -> auto-emits & exits recording
        rec = HotkeyRecorderButton("Alt+A", default_hotkey="Alt+A")
        emitted: list[str] = []
        rec.hotkeyChanged.connect(emitted.append)
        rec.start_recording()
        self.assertTrue(rec.is_recording())

        ev = QKeyEvent(
            QEvent.Type.KeyPress,
            int(Qt.Key.Key_K),
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier,
        )
        rec.keyPressEvent(ev)
        self.assertFalse(rec.is_recording())
        self.assertEqual(rec.shortcut(), "Ctrl+Alt+K")
        self.assertEqual(emitted, ["Ctrl+Alt+K"])

        # Esc cancels without changing shortcut
        rec.start_recording()
        rec.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, int(Qt.Key.Key_Escape), Qt.KeyboardModifier.NoModifier))
        self.assertFalse(rec.is_recording())
        self.assertEqual(rec.shortcut(), "Ctrl+Alt+K")

        # Backspace restores default immediately
        rec.start_recording()
        rec.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, int(Qt.Key.Key_Backspace), Qt.KeyboardModifier.NoModifier))
        self.assertFalse(rec.is_recording())
        self.assertEqual(rec.shortcut(), "Alt+A")
        self.assertEqual(emitted[-1], "Alt+A")
        rec.close()


if __name__ == "__main__":
    unittest.main()
