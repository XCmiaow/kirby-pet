import os
import sys

# PyInstaller _MEIPASS support
if getattr(sys, "frozen", False):
    os.chdir(sys._MEIPASS)

from PyQt6.QtWidgets import QApplication
from kirby_window import KirbyWindow
from kirby_speech import _load_api_key


def main():
    if not _load_api_key():
        print("提示: 未配置 DeepSeek API 密钥，语音将使用内置短语。")
        print("      复制 config.example.json 为 config.json 并填入密钥即可启用。")

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = KirbyWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
