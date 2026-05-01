import sys

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

from kirby_states import CORE_STATES, SKIN_STATES, STATE_LABELS
from kirby_widget import BUBBLE_PAD, KirbyWidget


class KirbyWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("星之卡比")

        self.kirby = KirbyWidget()
        self.setCentralWidget(self.kirby)
        self.setFixedSize(self.kirby.pet_size, self.kirby.pet_size + BUBBLE_PAD)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.width() - self.kirby.pet_size - 20, screen.height() - self.kirby.pet_size - BUBBLE_PAD - 40)

        self._setup_tray()
        QTimer.singleShot(0, self._hide_window_frame)

    def _hide_window_frame(self):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            hwnd = int(self.winId())

            # 禁用 Windows 11 圆角
            DWMWA_WINDOW_CORNER_PREFERENCE = 33
            DWMWCP_DONOTROUND = 1
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_WINDOW_CORNER_PREFERENCE,
                ctypes.byref(ctypes.c_int(DWMWCP_DONOTROUND)),
                ctypes.sizeof(ctypes.c_int),
            )

            # 禁用 DWM 非客户区渲染（移除阴影和边框）
            DWMWA_NCRENDERING_POLICY = 2
            DWMNCRP_DISABLED = 1
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, DWMWA_NCRENDERING_POLICY,
                ctypes.byref(ctypes.c_int(DWMNCRP_DISABLED)),
                ctypes.sizeof(ctypes.c_int),
            )

            # 确保分层窗口透明
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style | WS_EX_LAYERED)
        except Exception:
            pass

    def _make_tray_icon(self):
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(255, 182, 193))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(2, 2, 28, 28)
        painter.end()
        return QIcon(pixmap)

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self._make_tray_icon(), self)
        self.tray.setContextMenu(self._build_menu())
        self.tray.setToolTip("星之卡比")
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _build_menu(self):
        menu = QMenu(self)

        toggle_action = QAction("显示 / 隐藏", self)
        toggle_action.triggered.connect(self._toggle_visible)
        menu.addAction(toggle_action)

        wake_action = QAction("唤醒", self)
        wake_action.triggered.connect(self.kirby.wake)
        menu.addAction(wake_action)

        sleep_action = QAction("睡觉", self)
        sleep_action.triggered.connect(lambda: self.kirby.set_state("sleep"))
        menu.addAction(sleep_action)

        preview_menu = menu.addMenu("状态预览")
        for state in CORE_STATES:
            action = QAction(STATE_LABELS.get(state, state), self)
            action.triggered.connect(lambda checked=False, name=state: self.kirby.set_state(name, 1800))
            preview_menu.addAction(action)

        skin_menu = menu.addMenu("皮肤切换")
        default_skin = QAction("默认", self)
        default_skin.triggered.connect(lambda: self.kirby.apply_skin(None))
        skin_menu.addAction(default_skin)
        for state in SKIN_STATES:
            action = QAction(STATE_LABELS.get(state, state), self)
            action.triggered.connect(lambda checked=False, name=state: self.kirby.apply_skin(name))
            skin_menu.addAction(action)

        menu.addSeparator()

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)

        return menu

    def _toggle_visible(self):
        self.setVisible(not self.isVisible())

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_visible()

    def contextMenuEvent(self, event):
        self._build_menu().exec(event.globalPos())
