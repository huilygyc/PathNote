"""Batch drag-and-drop categorization & alias assignment dialog for PathNote."""

from __future__ import annotations

import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DEFAULT_CATEGORY, normalize_category, normalize_path
from ..storage import AliasStore
from .theme import INLINE_TEXT_COLOR_PRESETS
from .widgets import FileTypeIcon


class BatchAliasDialog(QDialog):
    """
    Sleek batch import modal opened when the user drags 2+ files/folders onto the Main Window.
    Allows assigning a unified Category, Color Swatch, and Tags while inline-editing aliases for all items.
    """

    def __init__(
        self,
        store: AliasStore,
        raw_paths: list[str],
        default_category: str = DEFAULT_CATEGORY,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.saved_count: int = 0
        self._selected_color = "#0F6CBD"
        self._row_inputs: list[tuple[str, QLineEdit]] = []

        # Deduplicate normalized paths preserving order
        seen: set[str] = set()
        clean_paths: list[str] = []
        for rp in raw_paths:
            np = normalize_path(rp)
            if np and np.lower() not in seen:
                seen.add(np.lower())
                clean_paths.append(np)

        self.setWindowTitle(f"批量添加备注与归类 ({len(clean_paths)} 项) · PathNote")
        self.setWindowFlags(
            (self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            & ~Qt.WindowType.WindowContextHelpButtonHint
        )
        self.resize(620, min(580, max(360, 240 + len(clean_paths) * 48)))

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        hdr = QLabel(f"已批量拖入 {len(clean_paths)} 个文件/文件夹")
        hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #18181B;")
        root.addWidget(hdr)

        sub = QLabel("统一选好分类和颜色，为每项填写中文备注后即可一键批量保存（留空的行将自动跳过）。")
        sub.setStyleSheet("font-size: 12px; color: #71717A;")
        root.addWidget(sub)

        # Unified Category + Color + Tags control card
        ctrl_card = QFrame()
        ctrl_card.setStyleSheet(
            "QFrame { background-color: #F8FAFC; border: 1px solid #E4E4E7; border-radius: 10px; }"
        )
        cc_layout = QVBoxLayout(ctrl_card)
        cc_layout.setContentsMargins(14, 12, 14, 12)
        cc_layout.setSpacing(10)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        lbl_cat = QLabel("统一归入分类")
        lbl_cat.setStyleSheet("font-size: 12px; font-weight: 600; color: #3F3F46; border: none;")
        self._cat_combo = QComboBox()
        self._populate_categories(selected=default_category)
        btn_new_cat = QPushButton("+ 新建分类")
        btn_new_cat.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new_cat.clicked.connect(self._prompt_new_category)
        row1.addWidget(lbl_cat)
        row1.addWidget(self._cat_combo, 1)
        row1.addWidget(btn_new_cat)
        cc_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        lbl_col = QLabel("统一备注颜色")
        lbl_col.setStyleSheet("font-size: 12px; font-weight: 600; color: #3F3F46; border: none;")
        row2.addWidget(lbl_col)

        self._color_btns: dict[str, QPushButton] = {}
        for hex_c, c_label in INLINE_TEXT_COLOR_PRESETS:
            b = QPushButton("")
            b.setToolTip(c_label)
            b.setFixedSize(20, 20)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=hex_c: self._pick_color(c))
            self._color_btns[hex_c] = b
            row2.addWidget(b)

        row2.addSpacing(12)
        lbl_tag = QLabel("统一标签")
        lbl_tag.setStyleSheet("font-size: 12px; color: #71717A; border: none;")
        self._tags_edit = QLineEdit()
        self._tags_edit.setPlaceholderText("选填，如：毕设, 备份")
        row2.addWidget(lbl_tag)
        row2.addWidget(self._tags_edit, 1)
        cc_layout.addLayout(row2)

        root.addWidget(ctrl_card)

        # Scrollable rows for each dropped item
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        list_wrap = QWidget()
        list_layout = QVBoxLayout(list_wrap)
        list_layout.setContentsMargins(2, 2, 6, 2)
        list_layout.setSpacing(8)

        for path in clean_paths:
            existing = self.store.get(path)
            is_d = os.path.isdir(path) if os.path.exists(path) else (existing.is_dir if existing else False)
            name = os.path.basename(path) or path

            r_frame = QFrame()
            r_frame.setStyleSheet(
                "QFrame { background-color: #FFFFFF; border: 1px solid #E4E4E7; border-radius: 8px; }"
            )
            rl = QHBoxLayout(r_frame)
            rl.setContentsMargins(10, 7, 10, 7)
            rl.setSpacing(10)

            rl.addWidget(FileTypeIcon(is_dir=is_d, size=22), 0, Qt.AlignmentFlag.AlignVCenter)

            nm_lbl = QLabel(name)
            nm_lbl.setToolTip(path)
            nm_lbl.setFixedWidth(185)
            nm_lbl.setStyleSheet(
                "font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 12.5px; "
                "font-weight: 600; color: #18181B; border: none;"
            )
            rl.addWidget(nm_lbl)

            alias_edit = QLineEdit(existing.alias if existing else "")
            alias_edit.setPlaceholderText("输入此项的中文备注或用途...")
            alias_edit.textChanged.connect(self._update_save_btn)
            rl.addWidget(alias_edit, 1)

            self._row_inputs.append((path, alias_edit))
            list_layout.addWidget(r_frame)

        list_layout.addStretch(1)
        scroll.setWidget(list_wrap)
        root.addWidget(scroll, 1)

        # Footer
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_fill_names = QPushButton("未填项以原名填充")
        btn_fill_names.setObjectName("GhostBtn")
        btn_fill_names.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_fill_names.clicked.connect(self._fill_empty_with_stems)

        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)

        self._btn_save = QPushButton("批量保存")
        self._btn_save.setObjectName("PrimaryBtn")
        self._btn_save.setDefault(True)
        self._btn_save.setMinimumWidth(116)
        self._btn_save.clicked.connect(self._on_save)

        btn_row.addWidget(btn_fill_names)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(self._btn_save)
        root.addLayout(btn_row)

        self._refresh_color_swatches()
        self._update_save_btn()
        if self._row_inputs:
            self._row_inputs[0][1].setFocus()

    def _populate_categories(self, selected: str = DEFAULT_CATEGORY) -> None:
        self._cat_combo.clear()
        cats = self.store.list_categories()
        if DEFAULT_CATEGORY not in cats:
            cats.insert(0, DEFAULT_CATEGORY)
        for c in cats:
            self._cat_combo.addItem(c, c)
        target = normalize_category(selected)
        idx = self._cat_combo.findData(target)
        if idx < 0:
            self._cat_combo.addItem(target, target)
            idx = self._cat_combo.count() - 1
        self._cat_combo.setCurrentIndex(max(0, idx))

    def _prompt_new_category(self) -> None:
        name, ok = QInputDialog.getText(self, "新建分类", "请输入分类名称：")
        if ok and name.strip():
            clean = self.store.add_category(name.strip())
            self._populate_categories(selected=clean)

    def _refresh_color_swatches(self) -> None:
        for hex_c, btn in self._color_btns.items():
            if hex_c.lower() == self._selected_color.lower():
                btn.setStyleSheet(
                    f"background-color: {hex_c}; border: 2.5px solid #18181B; border-radius: 10px;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: {hex_c}; border: 1px solid #D4D4D8; border-radius: 10px;"
                )

    def _pick_color(self, hex_c: str) -> None:
        self._selected_color = hex_c
        self._refresh_color_swatches()

    def _fill_empty_with_stems(self) -> None:
        for path, edit in self._row_inputs:
            if not edit.text().strip():
                base = os.path.basename(path) or path
                stem = os.path.splitext(base)[0] if not os.path.isdir(path) else base
                edit.setText(stem or base)
        self._update_save_btn()

    def _update_save_btn(self) -> None:
        filled = sum(1 for _, ed in self._row_inputs if ed.text().strip())
        self._btn_save.setText(f"批量保存 ({filled}/{len(self._row_inputs)})")
        self._btn_save.setEnabled(filled > 0)

    def _on_save(self) -> None:
        chosen_cat = normalize_category(self._cat_combo.currentData() or self._cat_combo.currentText())
        raw_tags = self._tags_edit.text().replace("，", ",").replace(";", ",")
        extra_tags = [p.strip() for chunk in raw_tags.split(",") for p in chunk.strip().split() if p.strip()]

        count = 0
        for path, edit in self._row_inputs:
            alias = edit.text().strip()
            if not alias:
                continue
            existing = self.store.get(path)
            merged_tags = list(existing.tags) if existing else []
            for t in extra_tags:
                if t.lower() not in {x.lower() for x in merged_tags}:
                    merged_tags.append(t)
            self.store.upsert(
                raw_path=path,
                alias=alias,
                note=existing.note if existing else "",
                category=chosen_cat,
                tags=merged_tags,
                color=self._selected_color or (existing.color if existing else "#0F6CBD"),
                pinned=existing.pinned if existing else False,
            )
            count += 1

        self.saved_count = count
        self.accept()
