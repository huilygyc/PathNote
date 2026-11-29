"""
Transparent click-through In-Place Overlay that renders '(别名或用途)' directly at the end
of each file/folder name inside Windows Explorer and #32770 Open/Save File Dialogs.
Supports:
- Per-item semantic color swatches (with automatic Dark Mode contrast boost)
- Graceful Icon / Tile view compact pill placement under thumbnail labels
- Z-order occlusion region subtraction (context menus & popups never occluded)
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QRegion
from PySide6.QtWidgets import QWidget

from ..config import ConfigManager
from ..inline_sensor import InlineItemAnchor, InlineViewSnapshot
from .dpi import phys_rect_to_qt
from .theme import resolve_inline_color
from .toast import make_click_through_noactivate


HWND_TOPMOST = -1
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040


def format_inline_parenthetical(alias: str, note: str, include_note: bool = True) -> str:
    """Format the inline suffix text, e.g. '(华硕应用中心)' or '(代码工程 · 算法练习)'."""
    a = alias.strip()
    n = note.replace("\n", " ").strip()
    if include_note and a and n and n != a:
        if len(n) > 20:
            n = n[:19] + "…"
        return f"({a} · {n})"
    text = a or n
    return f"({text})" if text else ""


def has_expandable_long_note(alias: str, note: str, include_note: bool = True) -> bool:
    """Return True if an entry has extra detail/long text worth expanding on mouse hover dwell."""
    a = (alias or "").strip()
    n = (note or "").strip()
    if "\n" in n:
        return True
    if n and not include_note:
        return True
    if len(n) > 16:
        return True
    if len(a) > 18:
        return True
    if a and n and len(a) + len(n) > 22:
        return True
    return False


class InlineAliasOverlay(QWidget):
    """
    Frameless, non-activating, 100% click-through canvas aligned over the Explorer / File Dialog
    item list viewport. Draws crisp '(别名或用途)' inline right after filenames with zero box artifacts
    on white, hovered, or blue-selected Explorer rows, and degrades gracefully in Icon/Tile views.
    """

    def __init__(self, config_mgr: ConfigManager) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput,
        )
        self.config_mgr = config_mgr
        self._snapshot: InlineViewSnapshot | None = None

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        # Match Windows Explorer's native item list font (Microsoft YaHei UI 9pt)
        self._explorer_font = QFont("Microsoft YaHei UI", 9)
        self._alias_font = QFont("Microsoft YaHei UI", 9)
        self._icon_pill_font = QFont("Microsoft YaHei UI", 8)

    def update_snapshot(self, snapshot: InlineViewSnapshot | None) -> None:
        if snapshot is None or not snapshot.items:
            self._snapshot = None
            if self.isVisible():
                self.hide()
            return

        self._snapshot = snapshot
        vp_qt, _ = phys_rect_to_qt(snapshot.viewport_rect)
        if self.geometry() != vp_qt:
            self.setGeometry(vp_qt)

        if not self.isVisible():
            self.show()
            make_click_through_noactivate(self)
            try:
                ctypes.windll.user32.SetWindowPos(
                    wintypes.HWND(int(self.winId())),
                    wintypes.HWND(HWND_TOPMOST),
                    0,
                    0,
                    0,
                    0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
                )
            except Exception:
                pass
        self.update()

    def sync_host_window_move(self, new_host_phys_rect: tuple[int, int, int, int]) -> bool:
        """
        0ms rigid-body translation when the host Explorer / File Dialog window is dragged.
        Moves the overlay canvas at native monitor refresh rate (120Hz+) with zero UIA queries or repaints.
        Returns True if handled as pure translation, False if window size changed (needs UIA refresh).
        """
        snap = self._snapshot
        if snap is None or not self.isVisible():
            return True

        base_host_qt, _ = phys_rect_to_qt(snap.host_rect)
        new_host_qt, _ = phys_rect_to_qt(new_host_phys_rect)

        if (
            abs(new_host_qt.width() - base_host_qt.width()) > 2
            or abs(new_host_qt.height() - base_host_qt.height()) > 2
        ):
            return False

        base_vp_qt, _ = phys_rect_to_qt(snap.viewport_rect)
        dx = new_host_qt.left() - base_host_qt.left()
        dy = new_host_qt.top() - base_host_qt.top()
        target_top_left = QPoint(base_vp_qt.left() + dx, base_vp_qt.top() + dy)
        if self.pos() != target_top_left:
            self.move(target_top_left)
        return True

    def paintEvent(self, _event) -> None:
        snap = self._snapshot
        if snap is None or not snap.items:
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        vp_qt, _ = phys_rect_to_qt(snap.viewport_rect)
        clip_region = QRegion(self.rect())
        if snap.occluding_rects:
            for occ_phys in snap.occluding_rects:
                occ_qt, _ = phys_rect_to_qt(occ_phys)
                local_occ = occ_qt.translated(-vp_qt.topLeft())
                clip_region = clip_region.subtracted(QRegion(local_occ))

        if clip_region.isEmpty():
            p.end()
            return
        p.setClipRegion(clip_region)
        fm_exp = QFontMetricsF(self._explorer_font)
        fm_alias = QFontMetricsF(self._alias_font)
        fm_icon = QFontMetricsF(self._icon_pill_font)

        cfg = self.config_mgr.config
        include_note = getattr(cfg, "inline_include_note", True)
        pill_style = getattr(cfg, "inline_pill_style", False)
        custom_hex = getattr(cfg, "inline_text_color", "#0F6CBD") or "#0F6CBD"

        for anchor in snap.items:
            if snap.is_icon_view:
                self._draw_icon_view_badge(
                    p=p,
                    anchor=anchor,
                    vp_left=vp_qt.left(),
                    vp_top=vp_qt.top(),
                    vp_width=vp_qt.width(),
                    vp_height=vp_qt.height(),
                    is_dark=snap.is_dark_bg,
                    fm_icon=fm_icon,
                    custom_hex=custom_hex,
                )
            else:
                self._draw_item_suffix(
                    p=p,
                    anchor=anchor,
                    vp_left=vp_qt.left(),
                    vp_top=vp_qt.top(),
                    vp_width=vp_qt.width(),
                    is_dark=snap.is_dark_bg,
                    fm_exp=fm_exp,
                    fm_alias=fm_alias,
                    include_note=include_note,
                    pill_style=pill_style,
                    custom_hex=custom_hex,
                )

        p.end()

    def _draw_icon_view_badge(
        self,
        p: QPainter,
        anchor: InlineItemAnchor,
        vp_left: int,
        vp_top: int,
        vp_width: int,
        vp_height: int,
        is_dark: bool,
        fm_icon: QFontMetricsF,
        custom_hex: str,
    ) -> None:
        """Graceful compact pill centered right beneath the filename in Medium/Large/Extra-Large Icon views."""
        label = (anchor.alias or anchor.note).strip()
        if not label:
            return

        item_qt, _ = phys_rect_to_qt(anchor.name_rect)
        rel_x = float(item_qt.left() - vp_left)
        rel_bottom = float(item_qt.bottom() - vp_top)
        box_w = max(72.0, float(item_qt.width()))
        center_x = rel_x + box_w / 2.0

        max_w = min(max(box_w + 18.0, 96.0), 164.0)
        draw_str = fm_icon.elidedText(label, Qt.TextElideMode.ElideRight, max_w - 12.0)
        text_w = fm_icon.horizontalAdvance(draw_str)

        pill_w = min(max_w, text_w + 12.0)
        pill_h = 17.0
        px = max(3.0, min(float(vp_width) - pill_w - 3.0, center_x - pill_w / 2.0))
        py = rel_bottom + 2.0
        if py + pill_h > float(vp_height) - 2.0:
            py = max(2.0, float(item_qt.top() - vp_top) - pill_h - 2.0)

        text_color = resolve_inline_color(anchor.color, custom_hex, is_dark=is_dark)
        bg_rect = QRectF(px, py, pill_w, pill_h)
        path = QPainterPath()
        path.addRoundedRect(bg_rect, 5.0, 5.0)
        if is_dark:
            p.fillPath(path, QColor(15, 23, 42, 232))
            border_c = QColor(text_color.red(), text_color.green(), text_color.blue(), 135)
        else:
            p.fillPath(path, QColor(255, 255, 255, 240))
            border_c = QColor(text_color.red(), text_color.green(), text_color.blue(), 110)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(border_c, 0.9))
        p.drawPath(path)

        p.setFont(self._icon_pill_font)
        p.setPen(text_color)
        p.drawText(
            bg_rect,
            int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine),
            draw_str,
        )

    def _draw_item_suffix(
        self,
        p: QPainter,
        anchor: InlineItemAnchor,
        vp_left: int,
        vp_top: int,
        vp_width: int,
        is_dark: bool,
        fm_exp: QFontMetricsF,
        fm_alias: QFontMetricsF,
        include_note: bool,
        pill_style: bool,
        custom_hex: str,
    ) -> None:
        suffix = format_inline_parenthetical(anchor.alias, anchor.note, include_note=include_note)
        if not suffix:
            return

        item_qt, _ = phys_rect_to_qt(anchor.name_rect)
        rel_x = float(item_qt.left() - vp_left)
        rel_y = float(item_qt.top() - vp_top)
        col_right = float(item_qt.right() - vp_left)
        row_cy = rel_y + item_qt.height() / 2.0

        # Measure where Explorer's filename text ends inside System.ItemNameDisplay
        name_advance = fm_exp.horizontalAdvance(anchor.display_name)
        ideal_x = rel_x + name_advance + 8.0
        start_x = min(ideal_x, max(rel_x + 24.0, col_right - 4.0))

        max_avail_w = float(vp_width) - start_x - 6.0
        if max_avail_w < 36.0:
            return

        col_avail = col_right - start_x - 6.0
        needs_overflow_backing = False
        if col_avail >= 48.0:
            draw_str = fm_alias.elidedText(suffix, Qt.TextElideMode.ElideRight, col_avail)
        else:
            # Name column is too narrow; allow subtle pill overflow so user still sees the alias
            draw_str = fm_alias.elidedText(suffix, Qt.TextElideMode.ElideRight, min(max_avail_w, 200.0))
            needs_overflow_backing = True

        text_w = fm_alias.horizontalAdvance(draw_str)
        text_color = resolve_inline_color(anchor.color, custom_hex, is_dark=is_dark)

        if pill_style or needs_overflow_backing:
            pill_h = 18.0
            pad_x = 5.0
            bg_rect = QRectF(start_x - pad_x, row_cy - pill_h / 2.0, text_w + pad_x * 2, pill_h)
            path = QPainterPath()
            path.addRoundedRect(bg_rect, 4.0, 4.0)
            if is_dark:
                p.fillPath(path, QColor(30, 41, 59, 232))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(text_color.red(), text_color.green(), text_color.blue(), 110), 0.8))
                p.drawPath(path)
            else:
                p.fillPath(path, QColor(248, 250, 252, 240))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(text_color.red(), text_color.green(), text_color.blue(), 95), 0.8))
                p.drawPath(path)

        p.setFont(self._alias_font)
        p.setPen(text_color)
        text_rect = QRectF(start_x, row_cy - 11.0, text_w + 4.0, 22.0)
        p.drawText(
            text_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine),
            draw_str,
        )
