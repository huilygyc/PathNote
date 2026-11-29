"""
Clean floating tooltip card for full multi-line note expansion on mouse hover dwell.
Shows complete unwrapped alias, detailed multi-line note, semantic color accent,
pinned/category/tag badges, and full English path (auto-adapting to Light/Dark Explorer).
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..models import DEFAULT_CATEGORY, AliasEntry, HoverTarget
from .dpi import phys_point_to_qt, phys_rect_to_qt
from .theme import resolve_inline_color
from .toast import make_click_through_noactivate


class HoverAliasBubble(QWidget):
    """Minimal fluent floating card that expands complete multi-line notes cleanly on hover."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMaximumWidth(400)
        self._is_dark = False
        self._accent = QColor("#0F6CBD")

        root = QVBoxLayout(self)
        root.setContentsMargins(15, 11, 15, 11)
        root.setSpacing(5)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        self._dot_lbl = QLabel("●")
        self._dot_lbl.setStyleSheet("font-size: 11px; color: #0F6CBD; background: transparent;")
        top_row.addWidget(self._dot_lbl, 0, Qt.AlignmentFlag.AlignTop)

        self._alias_lbl = QLabel("")
        self._alias_lbl.setWordWrap(True)
        top_row.addWidget(self._alias_lbl, 1)

        self._pin_lbl = QLabel("★ 置顶")
        self._pin_lbl.hide()
        top_row.addWidget(self._pin_lbl, 0, Qt.AlignmentFlag.AlignTop)

        root.addLayout(top_row)

        self._note_lbl = QLabel("")
        self._note_lbl.setWordWrap(True)
        root.addWidget(self._note_lbl)

        self._meta_lbl = QLabel("")
        self._meta_lbl.setWordWrap(True)
        root.addWidget(self._meta_lbl)

        self._name_lbl = QLabel("")
        self._name_lbl.setWordWrap(True)
        root.addWidget(self._name_lbl)

    def show_for_target(
        self,
        entry: AliasEntry,
        target: HoverTarget,
        fallback_hex: str = "#0F6CBD",
        is_dark: bool = False,
    ) -> None:
        self._is_dark = is_dark
        self._accent = resolve_inline_color(entry.color, fallback_hex, is_dark=is_dark)
        accent_css = self._accent.name()

        fg_title = "#F8FAFC" if is_dark else "#18181B"
        fg_note = "#CBD5E1" if is_dark else "#3F3F46"
        fg_meta = "#94A3B8" if is_dark else "#64748B"

        self._dot_lbl.setStyleSheet(f"font-size: 11px; color: {accent_css}; background: transparent;")
        self._alias_lbl.setStyleSheet(
            f"font-size: 13.5px; font-weight: 700; color: {fg_title}; background: transparent;"
        )
        self._alias_lbl.setText(entry.alias)

        if entry.pinned:
            self._pin_lbl.setStyleSheet(
                "font-size: 10.5px; font-weight: 600; color: #B45309; "
                "background-color: #FEF3C7; border-radius: 4px; padding: 1px 6px;"
            )
            self._pin_lbl.show()
        else:
            self._pin_lbl.hide()

        if entry.note:
            self._note_lbl.setStyleSheet(
                f"font-size: 12.5px; color: {fg_note}; background: transparent; line-height: 1.45;"
            )
            self._note_lbl.setText(entry.note)
            self._note_lbl.show()
        else:
            self._note_lbl.hide()

        meta_parts: list[str] = []
        if entry.category and entry.category != DEFAULT_CATEGORY:
            meta_parts.append(f"分类：{entry.category}")
        if entry.tags:
            meta_parts.append("标签：" + " · ".join(f"#{t}" for t in entry.tags))
        if meta_parts:
            self._meta_lbl.setStyleSheet(f"font-size: 11px; color: {accent_css}; background: transparent;")
            self._meta_lbl.setText("   |   ".join(meta_parts))
            self._meta_lbl.show()
        else:
            self._meta_lbl.hide()

        self._name_lbl.setStyleSheet(
            f"font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 11px; "
            f"color: {fg_meta}; background: transparent;"
        )
        self._name_lbl.setText(entry.path)

        self.adjustSize()
        w = min(400, max(200, self.sizeHint().width()))
        self.resize(w, self.sizeHint().height())

        if target.source == "hover":
            pt_qt, screen = phys_point_to_qt(target.cursor_pos[0], target.cursor_pos[1])
            x = pt_qt.x() + 16
            y = pt_qt.y() + 20
        else:
            win_rect_qt, screen = phys_rect_to_qt(target.item_rect)
            x = win_rect_qt.left() + 18
            y = win_rect_qt.bottom() - self.height() - 42

        if screen is not None:
            avail = screen.availableGeometry()
            if x + self.width() > avail.right() - 8:
                x = max(avail.left() + 8, x - self.width() - 28)
            if y + self.height() > avail.bottom() - 8:
                y = max(avail.top() + 8, avail.bottom() - self.height() - 10)

        self.move(x, y)
        if not self.isVisible():
            self.show()
            make_click_through_noactivate(self)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 10.0, 10.0)
        if self._is_dark:
            p.fillPath(path, QColor(15, 23, 42, 246))
            border = QColor(51, 65, 85, 230)
        else:
            p.fillPath(path, QColor(255, 255, 255, 252))
            border = QColor("#E4E4E7")
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border, 1.1))
        p.drawPath(path)

        # Crisp left semantic accent bar
        p.save()
        p.setClipPath(path)
        p.fillRect(QRectF(1.0, 1.0, 3.5, self.height() - 2.0), self._accent)
        p.restore()
        p.end()
