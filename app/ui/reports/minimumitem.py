# app/ui/reports/minimumstok.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLabel, QMessageBox
)
from PyQt6.QtCore import Qt
from db import get_low_stock_items

class MinimumStokReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.lbl_info = QLabel("Bu rapor, stoğu kritik seviyenin (Minimum Stok) altına düşen ürünleri listeler.")
        layout.addWidget(self.lbl_info)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Barkod", "Ürün Adı", "Kategori", "Mevcut Stok", "Kritik Sınır", "Durum"])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        layout.addWidget(self.table)

    def refresh(self, start_dt, end_dt):
        # This report doesn't rely on dates; it looks at the CURRENT state of the inventory database.
        try:
            # Queries the 'inventory' table: WHERE stock <= min_stock
            data = get_low_stock_items()
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası: {e}")
            return
        
        self.table.setRowCount(0)
        
        if not data:
            return

        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # 1. Basic Info
            self.table.setItem(row, 0, QTableWidgetItem(str(row_data["barcode"])))
            self.table.setItem(row, 1, QTableWidgetItem(str(row_data["name"])))
            self.table.setItem(row, 2, QTableWidgetItem(str(row_data["category"])))
            
            # 2. Stock Logic
            curr = float(row_data["stock"])
            min_s = float(row_data["min_stock"])
            
            # 3. Current Stock Cell (Red & Bold)
            item_curr = QTableWidgetItem(f"{curr:g}")
            item_curr.setForeground(Qt.GlobalColor.red)
            item_curr.setFont(self.font()) 
            f = item_curr.font(); f.setBold(True); item_curr.setFont(f)
            self.table.setItem(row, 3, item_curr)
            
            # 4. Minimum Threshold
            self.table.setItem(row, 4, QTableWidgetItem(f"{min_s:g}"))
            
            # 5. Missing Amount Calculation
            # If I have 3, and min is 10, I am missing 7.
            missing = min_s - curr
            status = f"{missing:g} adet eksik"
            self.table.setItem(row, 5, QTableWidgetItem(status))