"""Clean, minimalist modal dialog to add or edit a file/folder alias with per-item color, pinning, category selection, and multi-line note."""

from __future__ import annotations

import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..models import DEFAULT_CATEGORY, AliasEntry, is_ascii_safe_path, normalize_category, normalize_path
from ..storage import AliasStore
from .inline_overlay import format_inline_parenthetical
from .theme import INLINE_TEXT_COLOR_PRESETS
from .widgets import FileTypeIcon


class EditAliasDialog(QDialog):
    """Refined Light modal for creating or editing an inline '(别名或用途)' record with semantic color & pinning."""

    def __init__(
        self,
        store: AliasStore,
        initial_path: str = "",
        default_category: str = DEFAULT_CATEGORY,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.saved_entry: AliasEntry | None = None
        self.deleted_path: str = ""

        self.setWindowTitle("设置路径备注 · PathNote")
        self.setWindowFlags(
            (self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            & ~Qt.WindowType.WindowContextHelpButtonHint
        )
        self.setFixedWidth(510)

        norm_initial = normalize_path(initial_path) if initial_path else ""
        existing = self.store.get(norm_initial) if norm_initial else None
        target_cat = existing.category if existing else normalize_category(default_category)
        self._selected_color = (existing.color if existing and existing.color else "#0F6CBD")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        # 1. Target Path Section
        path_hdr = QHBoxLayout()
        lbl_target = QLabel("目标路径")
        lbl_target.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #3F3F46;")
        self._ascii_pill = QLabel("")
        path_hdr.addWidget(lbl_target)
        path_hdr.addStretch(1)
        path_hdr.addWidget(self._ascii_pill)
        root.addLayout(path_hdr)

        path_row = QHBoxLayout()
        path_row.setSpacing(6)
        self._path_edit = QLineEdit(norm_initial)
        self._path_edit.setPlaceholderText("选择或输入需要加备注的英文文件 / 文件夹路径")
        self._path_edit.textChanged.connect(self._on_path_edited)

        btn_file = QPushButton("选择文件")
        btn_file.clicked.connect(self._browse_file)
        btn_dir = QPushButton("选择目录")
        btn_dir.clicked.connect(self._browse_dir)

        path_row.addWidget(self._path_edit, 1)
        path_row.addWidget(btn_file)
        path_row.addWidget(btn_dir)
        root.addLayout(path_row)

        # 2. Primary Alias Input
        lbl_alias = QLabel("括号内显示的别名或用途")
        lbl_alias.setStyleSheet("font-size: 12.5px; font-weight: 600; color: #3F3F46;")
        root.addWidget(lbl_alias)

        self._alias_edit = QLineEdit(existing.alias if existing else "")
        self._alias_edit.setPlaceholderText("例如：YOLOv8 论文终稿 / 无刷电机闭环源码")
        self._alias_edit.setStyleSheet("font-size: 14px; padding: 8px 12px;")
        self._alias_edit.textChanged.connect(self._on_inputs_changed)
        root.addWidget(self._alias_edit)

        # 3. Semantic Color Swatches + Pin Checkbox Row
        style_row = QHBoxLayout()
        style_row.setSpacing(8)
        lbl_col = QLabel("备注颜色")
        lbl_col.setStyleSheet("font-size: 12px; font-weight: 600; color: #3F3F46;")
        style_row.addWidget(lbl_col)

        self._color_btns: dict[str, QPushButton] = {}
        for hex_c, c_label in INLINE_TEXT_COLOR_PRESETS:
            b = QPushButton("")
            b.setToolTip(c_label)
            b.setFixedSize(22, 22)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=hex_c: self._pick_color(c))
            self._color_btns[hex_c] = b
            style_row.addWidget(b)

        style_row.addStretch(1)
        self._pin_chk = QCheckBox("★ 置顶常用")
        self._pin_chk.setToolTip("置顶后在 Alt+Q 快速搜索和管理列表始终排在最前面")
        self._pin_chk.setChecked(bool(existing.pinned) if existing else False)
        self._pin_chk.setStyleSheet("font-size: 12px; font-weight: 600; color: #B45309;")
        style_row.addWidget(self._pin_chk)
        root.addLayout(style_row)

        # 4. Category Selection Row (defaults to '默认分类' when untouched)
        cat_col = QVBoxLayout()
        cat_col.setSpacing(5)
        lbl_cat = QLabel("所属分类（不选则自动归入「默认分类」）")
        lbl_cat.setStyleSheet("font-size: 12px; font-weight: 600; color: #3F3F46;")
        cat_col.addWidget(lbl_cat)

        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self._cat_combo = QComboBox()
        self._populate_categories(selected=target_cat)
        btn_new_cat = QPushButton("+ 新建分类")
        btn_new_cat.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new_cat.clicked.connect(self._prompt_new_category)
        cat_row.addWidget(self._cat_combo, 1)
        cat_row.addWidget(btn_new_cat)
        cat_col.addLayout(cat_row)
        root.addLayout(cat_col)

        # 5. Multi-line Detailed Note & Tags (long notes expand on hover in Explorer!)
        lbl_n = QLabel("补充说明（选填，支持多行详细记录；过长时鼠标悬停在文件上可展开全文）")
        lbl_n.setStyleSheet("font-size: 11.5px; color: #71717A;")
        root.addWidget(lbl_n)

        self._note_edit = QPlainTextEdit(existing.note if existing else "")
        self._note_edit.setPlaceholderText("例如：学习率 1e-4，batch=16，测试集 mAP 98.6%，发板前勿改动引脚配置...")
        self._note_edit.setFixedHeight(58)
        self._note_edit.textChanged.connect(self._on_inputs_changed)
        root.addWidget(self._note_edit)

        tag_row = QHBoxLayout()
        tag_row.setSpacing(8)
        lbl_t = QLabel("标签（选填）")
        lbl_t.setStyleSheet("font-size: 12px; color: #71717A;")
        init_tags = ", ".join(existing.tags) if existing and existing.tags else ""
        self._tags_edit = QLineEdit(init_tags)
        self._tags_edit.setPlaceholderText("多个标签用逗号或空格分隔，如：量产版, 备份")
        tag_row.addWidget(lbl_t)
        tag_row.addWidget(self._tags_edit, 1)
        root.addLayout(tag_row)

        # 6. Live Explorer Inline Preview Card
        preview_card = QFrame()
        preview_card.setStyleSheet(
            "QFrame { background-color: #F8FAFC; border: 1px solid #E4E4E7; border-radius: 8px; }"
        )
        pv_layout = QHBoxLayout(preview_card)
        pv_layout.setContentsMargins(12, 10, 12, 10)
        pv_layout.setSpacing(8)

        pv_tag = QLabel("资源管理器预览")
        pv_tag.setStyleSheet("font-size: 11.5px; color: #71717A; border: none;")
        pv_layout.addWidget(pv_tag)
        pv_layout.addSpacing(4)

        is_d = os.path.isdir(norm_initial) if norm_initial and os.path.exists(norm_initial) else (existing.is_dir if existing else True)
        self._pv_icon = FileTypeIcon(is_dir=is_d, size=20)
        pv_layout.addWidget(self._pv_icon)

        self._pv_name = QLabel("")
        self._pv_name.setStyleSheet("font-size: 13px; color: #18181B; border: none;")
        pv_layout.addWidget(self._pv_name)

        self._pv_suffix = QLabel("")
        pv_layout.addWidget(self._pv_suffix, 1)

        root.addWidget(preview_card)

        self._err_lbl = QLabel("")
        self._err_lbl.setStyleSheet("color: #DC2626; font-size: 12px;")
        self._err_lbl.hide()
        root.addWidget(self._err_lbl)

        # 7. Footer Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._del_btn = QPushButton("删除别名")
        self._del_btn.setObjectName("DangerGhostBtn")
        self._del_btn.clicked.connect(self._on_delete)
        self._del_btn.setVisible(existing is not None)

        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("保存")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.setDefault(True)
        btn_save.setMinimumWidth(84)
        btn_save.clicked.connect(self._on_save)

        btn_row.addWidget(self._del_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_save)
        root.addLayout(btn_row)

        self._refresh_color_swatches()
        self._on_inputs_changed()
        if norm_initial:
            self._alias_edit.setFocus()
            self._alias_edit.selectAll()
        else:
            self._path_edit.setFocus()

    def _refresh_color_swatches(self) -> None:
        for hex_c, btn in self._color_btns.items():
            if hex_c.lower() == self._selected_color.lower():
                btn.setStyleSheet(
                    f"background-color: {hex_c}; border: 2.5px solid #18181B; border-radius: 11px;"
                )
            else:
                btn.setStyleSheet(
                    f"background-color: {hex_c}; border: 1px solid #D4D4D8; border-radius: 11px;"
                )

    def _pick_color(self, hex_c: str) -> None:
        self._selected_color = hex_c
        self._refresh_color_swatches()
        self._on_inputs_changed()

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

    def _on_path_edited(self, text: str) -> None:
        norm = normalize_path(text)
        if norm:
            existing = self.store.get(norm)
            if existing and not self._alias_edit.text().strip():
                self._alias_edit.setText(existing.alias)
                self._note_edit.setPlainText(existing.note)
                self._tags_edit.setText(", ".join(existing.tags))
                self._populate_categories(selected=existing.category)
                self._selected_color = existing.color or "#0F6CBD"
                self._pin_chk.setChecked(existing.pinned)
                self._refresh_color_swatches()
                self._del_btn.setVisible(True)
        self._on_inputs_changed()

    def _on_inputs_changed(self) -> None:
        raw_p = self._path_edit.text().strip()
        norm = normalize_path(raw_p)

        if not norm:
            self._ascii_pill.setText("")
        elif is_ascii_safe_path(norm):
            self._ascii_pill.setText("纯英文路径")
            self._ascii_pill.setStyleSheet(
                "font-size: 11px; font-weight: 600; color: #059669; "
                "background-color: #ECFDF5; border-radius: 4px; padding: 2px 7px;"
            )
        else:
            self._ascii_pill.setText("路径含非英文字符")
            self._ascii_pill.setStyleSheet(
                "font-size: 11px; font-weight: 600; color: #D97706; "
                "background-color: #FFFBEB; border-radius: 4px; padding: 2px 7px;"
            )

        base = os.path.basename(norm) if norm else "example_folder"
        if not base:
            base = norm or "example_folder"
        is_d = os.path.isdir(norm) if (norm and os.path.exists(norm)) else ("." not in base)
        self._pv_icon.is_dir = is_d
        self._pv_icon.update()
        self._pv_name.setText(base)

        alias_txt = self._alias_edit.text().strip()
        note_txt = self._note_edit.toPlainText().strip()
        suffix = format_inline_parenthetical(alias_txt or "在此显示别名", note_txt, include_note=True)
        if len(suffix) > 20:
            suffix = suffix[:19] + "…)"
        self._pv_suffix.setText(suffix)
        self._pv_suffix.setStyleSheet(f"font-size: 13px; font-weight: 500; color: {self._selected_color}; border: none;")

    def _browse_file(self) -> None:
        start = self._path_edit.text().strip() or os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(self, "选择需要设置别名的文件", start)
        if path:
            self._path_edit.setText(normalize_path(path))
            self._alias_edit.setFocus()

    def _browse_dir(self) -> None:
        start = self._path_edit.text().strip() or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "选择需要设置别名的文件夹", start)
        if path:
            self._path_edit.setText(normalize_path(path))
            self._alias_edit.setFocus()

    def _on_save(self) -> None:
        raw_path = self._path_edit.text().strip()
        alias = self._alias_edit.text().strip()
        if not raw_path:
            self._err_lbl.setText("请选择或输入目标文件/文件夹路径")
            self._err_lbl.show()
            return
        if not alias:
            self._err_lbl.setText("请填写括号内需要显示的别名或用途")
            self._err_lbl.show()
            self._alias_edit.setFocus()
            return

        chosen_cat = normalize_category(self._cat_combo.currentData() or self._cat_combo.currentText())
        raw_tags = self._tags_edit.text().replace("，", ",").replace(";", ",")
        tags = [p.strip() for chunk in raw_tags.split(",") for p in chunk.strip().split() if p.strip()]

        self.saved_entry = self.store.upsert(
            raw_path=raw_path,
            alias=alias,
            note=self._note_edit.toPlainText().strip(),
            category=chosen_cat,
            tags=tags,
            color=self._selected_color or "#0F6CBD",
            pinned=self._pin_chk.isChecked(),
        )
        self.accept()

    def _on_delete(self) -> None:
        raw_path = self._path_edit.text().strip()
        if raw_path:
            self.store.delete(raw_path)
            self.deleted_path = normalize_path(raw_path)
        self.accept()
