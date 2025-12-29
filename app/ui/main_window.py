# app/ui/main_window.py

import time
from PyQt6.QtWidgets import QMainWindow, QTabWidget
from PyQt6.QtCore import Qt

from ui.inventory_page import InventoryPage
from ui.sales_page import SalesPage
from ui.islemler_page import Islemler


class MainWindow(QMainWindow):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setWindowTitle("Convenience Store POS")
        self.resize(1100, 700)

        # We keep a reference to tabs to switch index later
        self.tabs = QTabWidget()

        # Sales tab
        self.sales_page = SalesPage(self)
        self.tabs.addTab(self.sales_page, "Satış")

        # Inventory tab
        self.inventory_page = InventoryPage(self)
        self.tabs.addTab(self.inventory_page, "Stok/Envanter")

        # İşlemler tab
        self.islemler_page = Islemler(self)
        self.tabs.addTab(self.islemler_page, "İşlemler")

        self.setCentralWidget(self.tabs)

        # 🔔 EN ÖNEMLİ SATIR:
        # Satış tamamlandığında, Günlük Kasa Raporu'nu yenile
        self.sales_page.sale_completed.connect(
            self.islemler_page.refresh_daily_cash_report
        )

        # --- GLOBAL SCANNER BUFFER VARIABLES ---
        self._scan_buffer = ""
        self._last_key_time = 0.0
        # Time threshold (seconds) to distinguish scanner vs manual typing.
        # Scanners are usually super fast (e.g. < 0.05s between keys).
        # We use a slightly looser 0.1s to be safe.
        self._scan_threshold = 0.1 

    # 🔔 GLOBAL KEY EVENT HANDLER
    def keyPressEvent(self, event):
        """
        Intercepts keys to detect barcode scanning from anywhere.
        """
        current_time = time.time()
        
        # 1. Reset buffer if too much time passed since last keystroke (User is typing manually)
        if (current_time - self._last_key_time) > self._scan_threshold:
            self._scan_buffer = ""

        self._last_key_time = current_time

        # 2. Check for Enter/Return (End of scan)
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            if self._scan_buffer:
                # We have a buffer that was typed very quickly.
                # It is likely a barcode scanner.
                self.handle_global_scan(self._scan_buffer)
                self._scan_buffer = ""
                # We consume the event so it doesn't trigger buttons on the current page
                event.accept()
                return
        
        # 3. Accumulate printable characters
        # Only accumulate if text is non-empty and printable
        text = event.text()
        if text and text.isprintable():
            self._scan_buffer += text

        # 4. Pass event to parent (standard behavior) so normal typing still works
        super().keyPressEvent(event)

    def handle_global_scan(self, barcode: str):
        """
        Switches to Sales page and adds the item.
        """
        # Switch to the first tab (Sales Page)
        self.tabs.setCurrentIndex(0)
        
        # Pass the barcode to the sales page logic
        self.sales_page.handle_global_barcode(barcode)
