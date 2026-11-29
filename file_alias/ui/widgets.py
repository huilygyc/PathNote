"""Custom crisp vector widgets: animated ToggleSwitch, HotkeyRecorderButton, vector File/Folder icons, and SettingCard."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QEvent, QPropertyAnimation, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..hotkeys import VK_MAP, parse_hotkey


class ToggleSwitch(QWidget):
    """Smooth animated Windows 11 / iOS style pill toggle switch."""

    toggled = Signal(bool)

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._checked = bool(checked)
        self._pos = 1.0 if self._checked else 0.0
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool) -> None:
        checked = bool(checked)
        if self._checked == checked:
            return
        self._checked = checked
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()
        self.update()

    def get_thumb_pos(self) -> float:
        return self._pos

    def set_thumb_pos(self, val: float) -> None:
        self._pos = float(val)
        self.update()

    thumbPos = Property(float, get_thumb_pos, set_thumb_pos)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setChecked(not self._checked)
            self.toggled.emit(self._checked)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = float(self.width()), float(self.height())
        track_rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        # Interpolate track color between #D4D4D8 (off) and #2563EB (on)
        off_c = QColor("#D4D4D8")
        on_c = QColor("#2563EB")
        t = self._pos
        r = round(off_c.red() + (on_c.red() - off_c.red()) * t)
        g = round(off_c.green() + (on_c.green() - off_c.green()) * t)
        b = round(off_c.blue() + (on_c.blue() - off_c.blue()) * t)

        path = QPainterPath()
        path.addRoundedRect(track_rect, (h - 2.0) / 2.0, (h - 2.0) / 2.0)
        p.fillPath(path, QColor(r, g, b))

        thumb_d = h - 6.0
        min_x = 3.0
        max_x = w - 3.0 - thumb_d
        cur_x = min_x + (max_x - min_x) * t
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(cur_x, 3.0, thumb_d, thumb_d))
        p.end()


class FileTypeIcon(QWidget):
    """Crisp anti-aliased vector folder or file icon (replaces inconsistent system emojis)."""

    def __init__(self, is_dir: bool, size: int = 28, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.is_dir = is_dir
        self.setFixedSize(size, size)

    def sizeHint(self) -> QSize:
        return self.size()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = float(self.width())

        if self.is_dir:
            # Clean Windows 11 warm amber vector folder
            back = QPainterPath()
            back.addRoundedRect(QRectF(s * 0.10, s * 0.20, s * 0.36, s * 0.22), 2.5, 2.5)
            p.fillPath(back, QColor("#F59E0B"))

            front = QPainterPath()
            front.addRoundedRect(QRectF(s * 0.10, s * 0.28, s * 0.80, s * 0.54), 3.5, 3.5)
            p.fillPath(front, QColor("#FBBF24"))
            p.setPen(QPen(QColor("#F59E0B"), 0.8))
            p.drawPath(front)
        else:
            # Clean slate/blue vector document icon
            doc = QPainterPath()
            doc.addRoundedRect(QRectF(s * 0.20, s * 0.12, s * 0.60, s * 0.76), 3.0, 3.0)
            p.fillPath(doc, QColor("#F1F5F9"))
            p.setPen(QPen(QColor("#CBD5E1"), 1.0))
            p.drawPath(doc)

            # Subtle text lines inside document
            p.setPen(QPen(QColor("#94A3B8"), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QRectF(s * 0.32, s * 0.36, s * 0.36, 0).topLeft(), QRectF(s * 0.32, s * 0.36, s * 0.36, 0).topRight())
            p.drawLine(QRectF(s * 0.32, s * 0.50, s * 0.36, 0).topLeft(), QRectF(s * 0.32, s * 0.50, s * 0.36, 0).topRight())
            p.drawLine(QRectF(s * 0.32, s * 0.64, s * 0.22, 0).topLeft(), QRectF(s * 0.32, s * 0.64, s * 0.22, 0).topRight())
        p.end()


class SettingItemRow(QFrame):
    """Windows 11 Settings style row: title + subtitle on left, control widget on right."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        control: QWidget,
        show_bottom_border: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SettingItemRow")
        border_css = "border-bottom: 1px solid #F1F5F9;" if show_bottom_border else "border: none;"
        self.setStyleSheet(f"QFrame#SettingItemRow {{ background: transparent; {border_css} }}")

        row = QHBoxLayout(self)
        row.setContentsMargins(16, 13, 16, 13)
        row.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 13.5px; font-weight: 600; color: #18181B; border: none;")
        text_col.addWidget(lbl_t)

        if subtitle:
            lbl_s = QLabel(subtitle)
            lbl_s.setWordWrap(True)
            lbl_s.setStyleSheet("font-size: 12px; color: #71717A; border: none;")
            text_col.addWidget(lbl_s)

        row.addLayout(text_col, 1)
        row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


# Reverse map from Win32 virtual key codes to canonical display token for HotkeyRecorderButton
_VK_TO_NAME: dict[int, str] = {
    **{c: chr(c) for c in range(ord("A"), ord("Z") + 1)},
    **{ord(str(d)): str(d) for d in range(0, 10)},
    **{0x70 + i - 1: f"F{i}" for i in range(1, 13)},
    0x20: "Space",
    0x09: "Tab",
    0x2D: "Insert",
    0x2E: "Delete",
    0x24: "Home",
    0x23: "End",
    0x21: "PageUp",
    0x22: "PageDown",
    0x26: "Up",
    0x28: "Down",
    0x25: "Left",
    0x27: "Right",
    0xC0: "`",
    0xBD: "-",
    0xBB: "=",
    0xDB: "[",
    0xDD: "]",
    0xBA: ";",
    0xDE: "'",
    0xBC: ",",
    0xBE: ".",
    0xBF: "/",
    0xDC: "\\",
}

_QT_KEY_TO_NAME: dict[int, str] = {
    **{getattr(Qt.Key, f"Key_{chr(c)}"): chr(c) for c in range(ord("A"), ord("Z") + 1)},
    **{getattr(Qt.Key, f"Key_{d}"): str(d) for d in range(0, 10)},
    **{getattr(Qt.Key, f"Key_F{i}"): f"F{i}" for i in range(1, 13)},
    int(Qt.Key.Key_Space): "Space",
    int(Qt.Key.Key_Tab): "Tab",
    int(Qt.Key.Key_Insert): "Insert",
    int(Qt.Key.Key_Delete): "Delete",
    int(Qt.Key.Key_Home): "Home",
    int(Qt.Key.Key_End): "End",
    int(Qt.Key.Key_PageUp): "PageUp",
    int(Qt.Key.Key_PageDown): "PageDown",
    int(Qt.Key.Key_Up): "Up",
    int(Qt.Key.Key_Down): "Down",
    int(Qt.Key.Key_Left): "Left",
    int(Qt.Key.Key_Right): "Right",
    int(Qt.Key.Key_QuoteLeft): "`",
    int(Qt.Key.Key_AsciiTilde): "`",
    int(Qt.Key.Key_Minus): "-",
    int(Qt.Key.Key_Equal): "=",
    int(Qt.Key.Key_BracketLeft): "[",
    int(Qt.Key.Key_BracketRight): "]",
    int(Qt.Key.Key_Semicolon): ";",
    int(Qt.Key.Key_Apostrophe): "'",
    int(Qt.Key.Key_Comma): ",",
    int(Qt.Key.Key_Period): ".",
    int(Qt.Key.Key_Slash): "/",
    int(Qt.Key.Key_Backslash): "\\",
}

_MODIFIER_QT_KEYS = {
    int(Qt.Key.Key_Control),
    int(Qt.Key.Key_Shift),
    int(Qt.Key.Key_Alt),
    int(Qt.Key.Key_AltGr),
    int(Qt.Key.Key_Meta),
}


def format_key_event_to_hotkey(
    qt_key: int,
    modifiers: Qt.KeyboardModifier,
    native_vk: int = 0,
) -> tuple[str, str]:
    """
    Convert a Qt key press into `(shortcut_str, error_hint)`.
    - Returns `("", "")` if only modifier keys are held down.
    - Requires at least one modifier (Ctrl/Alt/Shift/Win) unless key is F1..F12.
    """
    if qt_key in _MODIFIER_QT_KEYS:
        return "", ""

    key_name = _VK_TO_NAME.get(native_vk) or _QT_KEY_TO_NAME.get(int(qt_key)) or ""
    if not key_name or key_name.upper() not in VK_MAP:
        return "", "不支持该按键，请使用字母、数字或 F1~F12 组合键"

    mod_parts: list[str] = []
    if modifiers & Qt.KeyboardModifier.ControlModifier:
        mod_parts.append("Ctrl")
    if modifiers & Qt.KeyboardModifier.AltModifier:
        mod_parts.append("Alt")
    if modifiers & Qt.KeyboardModifier.ShiftModifier:
        mod_parts.append("Shift")
    if modifiers & Qt.KeyboardModifier.MetaModifier:
        mod_parts.append("Win")

    is_fn_key = key_name.startswith("F") and key_name[1:].isdigit()
    if not mod_parts and not is_fn_key:
        return "", "请配合 Ctrl / Alt / Shift 使用，或直接按 F1~F12"

    combo = "+".join(mod_parts + [key_name])
    if parse_hotkey(combo) is None:
        return "", f"不支持的快捷键组合：{combo}"
    return combo, ""


class HotkeyRecorderButton(QPushButton):
    """
    Click-to-record global hotkey button:
    - Click once -> highlights blue & prompts '请按下快捷键...'
    - Press any valid key combo -> immediately captures, formats, emits `hotkeyChanged`, and exits recording
    - Press Esc -> cancels and restores previous hotkey
    - Press Backspace -> restores `default_hotkey` immediately
    """

    hotkeyChanged = Signal(str)
    recordingStateChanged = Signal(bool)
    validationError = Signal(str)

    def __init__(
        self,
        shortcut: str = "",
        default_hotkey: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._shortcut = shortcut.strip() or default_hotkey
        self._default_hotkey = default_hotkey or self._shortcut
        self._recording = False

        self.setFixedSize(162, 34)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("点击后直接按下想要的组合键即可修改（Esc 取消，Backspace 恢复默认）")
        self.clicked.connect(self._toggle_recording)
        self._refresh_visual()

    def shortcut(self) -> str:
        return self._shortcut

    def set_shortcut(self, shortcut: str) -> None:
        self._shortcut = shortcut.strip() or self._default_hotkey
        self._refresh_visual()

    def is_recording(self) -> bool:
        return self._recording

    def start_recording(self) -> None:
        if self._recording:
            return
        self._recording = True
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self._refresh_visual()
        self.recordingStateChanged.emit(True)

    def stop_recording(self) -> None:
        if not self._recording:
            return
        self._recording = False
        self._refresh_visual()
        self.recordingStateChanged.emit(False)

    def _toggle_recording(self) -> None:
        if self._recording:
            self.stop_recording()
        else:
            self.start_recording()

    def _refresh_visual(self, live_hint: str = "") -> None:
        if self._recording:
            self.setText(live_hint or "请按下快捷键...")
            self.setStyleSheet(
                "QPushButton { font-family: 'Microsoft YaHei UI', sans-serif; font-size: 12px; font-weight: 600; "
                "color: #1D4ED8; background-color: #EFF6FF; border: 1.8px solid #2563EB; "
                "border-radius: 7px; padding: 0px 10px; }"
            )
        else:
            self.setText(self._shortcut or "点击设置")
            self.setStyleSheet(
                "QPushButton { font-family: 'Cascadia Mono', 'Consolas', 'Microsoft YaHei UI', monospace; "
                "font-size: 12.5px; font-weight: 600; color: #18181B; background-color: #F8FAFC; "
                "border: 1px solid #D4D4D8; border-radius: 7px; padding: 0px 10px; }"
                "QPushButton:hover { background-color: #EFF6FF; border-color: #60A5FA; color: #1D4ED8; }"
            )

    def event(self, e: QEvent) -> bool:
        if self._recording and e.type() == QEvent.Type.ShortcutOverride:
            e.accept()
            return True
        if self._recording and e.type() == QEvent.Type.KeyPress:
            self.keyPressEvent(e)  # capture Tab / Alt+Tab before Qt focus navigation
            return True
        return super().event(e)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._recording:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                self.start_recording()
                event.accept()
                return
            super().keyPressEvent(event)
            return

        event.accept()
        qt_key = int(event.key())
        mods = event.modifiers()

        # Esc (without modifiers) cancels recording cleanly
        if qt_key == int(Qt.Key.Key_Escape) and mods == Qt.KeyboardModifier.NoModifier:
            self.stop_recording()
            return

        # Backspace (without modifiers) restores this slot's default shortcut immediately
        if qt_key == int(Qt.Key.Key_Backspace) and mods == Qt.KeyboardModifier.NoModifier:
            self._shortcut = self._default_hotkey
            self.stop_recording()
            self.hotkeyChanged.emit(self._shortcut)
            return

        # Show live modifier preview while user holds Ctrl / Alt / Shift
        if qt_key in _MODIFIER_QT_KEYS:
            live: list[str] = []
            if mods & Qt.KeyboardModifier.ControlModifier:
                live.append("Ctrl")
            if mods & Qt.KeyboardModifier.AltModifier:
                live.append("Alt")
            if mods & Qt.KeyboardModifier.ShiftModifier:
                live.append("Shift")
            if mods & Qt.KeyboardModifier.MetaModifier:
                live.append("Win")
            if live:
                self._refresh_visual(" + ".join(live) + " + ...")
            return

        combo, err = format_key_event_to_hotkey(qt_key, mods, int(event.nativeVirtualKey()))
        if err:
            self.validationError.emit(err)
            self._refresh_visual("请加 Ctrl/Alt/Shift")
            return

        if combo:
            self._shortcut = combo
            self.stop_recording()
            self.hotkeyChanged.emit(combo)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if self._recording and int(event.key()) in _MODIFIER_QT_KEYS:
            mods = event.modifiers()
            live: list[str] = []
            if mods & Qt.KeyboardModifier.ControlModifier:
                live.append("Ctrl")
            if mods & Qt.KeyboardModifier.AltModifier:
                live.append("Alt")
            if mods & Qt.KeyboardModifier.ShiftModifier:
                live.append("Shift")
            if mods & Qt.KeyboardModifier.MetaModifier:
                live.append("Win")
            self._refresh_visual((" + ".join(live) + " + ...") if live else "请按下快捷键...")
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event) -> None:
        if self._recording:
            self.stop_recording()
        super().focusOutEvent(event)
