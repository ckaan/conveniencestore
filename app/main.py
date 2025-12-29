# app/main.py
import sys
import os
from pathlib import Path

# Add the current directory (app/) to sys.path so it can find ui/ and db/
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow
from db import init_db

# ... rest of your main code

def main():
    # 1) Ensure DB + tables exist
    init_db()

    # 2) Normal Qt boot
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
