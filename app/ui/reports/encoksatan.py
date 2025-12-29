# app/ui/reports/encoksatan.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLabel, QMessageBox
)
from PyQt6.QtCore import Qt, QDateTime
from db import get_best_sellers

class EnCokSatilanlarReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.lbl_info = QLabel("Bu rapor, seçilen tarih aralığında en çok satılan ürünleri (Miktara göre) listeler.")
        layout.addWidget(self.lbl_info)

        self.table = QTableWidget()
        # Columns: Rank, Barcode, Name, Total Qty, Total Revenue
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["#", "Barkod", "Ürün Adı", "Top. Miktar", "Top. Tutar"])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # Make Rank column small
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        
        layout.addWidget(self.table)

    def refresh(self, start_dt: QDateTime, end_dt: QDateTime):
        s_str = start_dt.toString(Qt.DateFormat.ISODate)
        e_str = end_dt.toString(Qt.DateFormat.ISODate)

        try:
            # Get top 100 items
            data = get_best_sellers(s_str, e_str, limit=100)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası: {e}")
            return
        
        self.table.setRowCount(0)
        
        if not data:
            return

        for i, row_data in enumerate(data):
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # 1. Rank (1, 2, 3...)
            self.table.setItem(row, 0, QTableWidgetItem(str(i + 1)))
            
            # 2. Barcode
            self.table.setItem(row, 1, QTableWidgetItem(str(row_data["barcode"] or "-")))
            
            # 3. Name
            self.table.setItem(row, 2, QTableWidgetItem(str(row_data["name"])))
            
            # 4. Total Quantity (Bold)
            qty = row_data["total_qty"]
            qty_item = QTableWidgetItem(f"{qty:.2f}")
            f = qty_item.font()
            f.setBold(True)
            qty_item.setFont(f)
            self.table.setItem(row, 3, qty_item)
            
            # 5. Total Revenue
            rev = row_data["total_revenue"]
            self.table.setItem(row, 4, QTableWidgetItem(f"₺{rev:,.2f}"))