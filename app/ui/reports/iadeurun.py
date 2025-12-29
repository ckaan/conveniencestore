# app/ui/reports/iadeurun.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLabel, QMessageBox, QPushButton, QDialog, QPlainTextEdit, QDialogButtonBox
)
from PyQt6.QtCore import Qt, QDateTime
from db import get_refunded_items_report, get_sale_by_id, get_sale_items_by_id

class IadeUrunReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.lbl_info = QLabel("Bu rapor, satış içinde 'İade' olarak işaretlenen (negatif) ürünleri listeler.")
        layout.addWidget(self.lbl_info)

        self.table = QTableWidget()
        # Increased column count to 7 to add the Button column
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["Tarih", "Fiş No", "Barkod", "Ürün Adı", "Miktar", "İade Tutarı", "İşlem"])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # Make the button column (last one) smaller (Fixed size)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        
        layout.addWidget(self.table)

    def refresh(self, start_dt: QDateTime, end_dt: QDateTime):
        # Format for DB query
        s_str = start_dt.toString(Qt.DateFormat.ISODate)
        e_str = end_dt.toString(Qt.DateFormat.ISODate)

        try:
            data = get_refunded_items_report(s_str, e_str)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Rapor hatası: {e}")
            return
        
        self.table.setRowCount(0)
        
        if not data:
            return

        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            sale_id = row_data["sale_id"]

            # 1. Date
            raw_date = str(row_data["datetime"])
            display_date = raw_date.replace("T", " ")
            self.table.setItem(row, 0, QTableWidgetItem(display_date))
            
            # 2. Sale ID
            self.table.setItem(row, 1, QTableWidgetItem(str(sale_id)))
            
            # 3. Barcode
            self.table.setItem(row, 2, QTableWidgetItem(str(row_data["barcode"] or "-")))
            
            # 4. Name
            self.table.setItem(row, 3, QTableWidgetItem(str(row_data["name"])))
            
            # 5. Quantity (Red)
            qty_item = QTableWidgetItem(f"{row_data['quantity']:.2f}")
            qty_item.setForeground(Qt.GlobalColor.red)
            self.table.setItem(row, 4, qty_item)
            
            # 6. Total (Red)
            total_item = QTableWidgetItem(f"{row_data['line_total']:.2f} ₺")
            total_item.setForeground(Qt.GlobalColor.red)
            self.table.setItem(row, 5, total_item)

            # 7. "Görüntüle" Button
            btn_view = QPushButton("Görüntüle")
            btn_view.setStyleSheet("background-color: #3498db; color: white; font-weight: bold; padding: 4px;")
            # Use lambda to capture the specific sale_id for this row
            btn_view.clicked.connect(lambda checked, sid=sale_id: self.show_receipt_dialog(sid))
            self.table.setCellWidget(row, 6, btn_view)

    def show_receipt_dialog(self, sale_id: int):
        """Fetches full sale details and shows a popup receipt."""
        sale = get_sale_by_id(sale_id)
        items = get_sale_items_by_id(sale_id)

        if not sale:
            QMessageBox.warning(self, "Hata", "Satış kaydı bulunamadı.")
            return

        # Reconstruct the Receipt Text
        date_str = sale["datetime"].replace("T", " ")
        payment_method = sale["payment_method"]
        total_amount = sale["total_amount"]
        
        receipt_text = self._build_receipt_text(sale_id, date_str, payment_method, items, total_amount)

        # Show Dialog
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Fiş No: {sale_id}")
        dlg.resize(360, 500)
        
        layout = QVBoxLayout(dlg)
        
        txt_edit = QPlainTextEdit()
        txt_edit.setPlainText(receipt_text)
        txt_edit.setReadOnly(True)
        txt_edit.setStyleSheet("font-family: monospace; font-size: 12px; background-color: #fcfcfc;")
        layout.addWidget(txt_edit)
        
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(dlg.reject)
        layout.addWidget(btn_box)
        
        dlg.exec()

    def _build_receipt_text(self, sale_id, date_str, payment_method, items, total_amount):
        """Helper to format the receipt string (same style as SalesPage)."""
        lines = []
        lines.append("      BAKKAL POS")
        lines.append("   ************************")
        lines.append(f"Tarih      : {date_str}")
        lines.append(f"İşlem No   : {sale_id}")
        lines.append(f"Ödeme Tipi : {payment_method}")
        lines.append("   ------------------------")
        lines.append("Ürün              Adet   Tutar")
        lines.append("   ------------------------")

        for it in items:
            name = (it["name"] or "")[:16]
            qty = it["quantity"]
            line_total = it["line_total"]
            
            # Determine if we should mark it visually in text
            suffix = ""
            if qty < 0:
                suffix = " (IADE)"
            
            line_str = f"{name:<16} {qty:>4.0f}  {line_total:>7.2f}{suffix}"
            lines.append(line_str)

        lines.append("   ------------------------")
        lines.append(f"TOPLAM: {total_amount:.2f} TL")
        lines.append("")
        lines.append("   ************************")
        return "\n".join(lines)