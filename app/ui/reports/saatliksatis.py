# app/ui/reports/saatliksatis.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLabel, QPushButton, QMessageBox,
    QDialog, QDialogButtonBox, QPlainTextEdit
)
from PyQt6.QtCore import Qt, QDateTime
from db import (
    get_hourly_sales_stats, 
    get_sales_in_hour_slice,
    get_sale_by_id,        # <--- New Import
    get_sale_items_by_id   # <--- New Import
)

class SaatlikSatisReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.lbl_info = QLabel("Bu rapor, seçilen tarih aralığındaki satışları saat dilimlerine göre gruplar.")
        layout.addWidget(self.lbl_info)

        self.table = QTableWidget()
        # Columns: Hour Range, Count, Cash, Card, Total, Action
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Saat Aralığı", "İşlem Adeti", "Nakit", "Kart", "Toplam Ciro", "İşlem"])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Button column
        
        layout.addWidget(self.table)
        
        # Store dates for the details button
        self.last_start_str = ""
        self.last_end_str = ""

    def refresh(self, start_dt: QDateTime, end_dt: QDateTime):
        s_str = start_dt.toString(Qt.DateFormat.ISODate)
        e_str = end_dt.toString(Qt.DateFormat.ISODate)
        
        self.last_start_str = s_str
        self.last_end_str = e_str

        try:
            data = get_hourly_sales_stats(s_str, e_str)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası: {e}")
            return
        
        self.table.setRowCount(0)
        
        if not data:
            return

        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # 1. Hour Range (e.g., '14' -> '14:00 - 15:00')
            h = row_data["hour_block"]
            h_display = f"{h}:00 - {h}:59"
            
            # 2. Count
            count = row_data["txn_count"]
            
            # 3. Totals
            cash = row_data["cash_total"] or 0.0
            card = row_data["card_total"] or 0.0
            total = row_data["grand_total"] or 0.0
            
            self.table.setItem(row, 0, QTableWidgetItem(h_display))
            self.table.setItem(row, 1, QTableWidgetItem(str(count)))
            self.table.setItem(row, 2, QTableWidgetItem(f"₺{cash:,.2f}"))
            self.table.setItem(row, 3, QTableWidgetItem(f"₺{card:,.2f}"))
            
            # Total Column Bold
            item_total = QTableWidgetItem(f"₺{total:,.2f}")
            f = item_total.font()
            f.setBold(True)
            item_total.setFont(f)
            self.table.setItem(row, 4, item_total)

            # 6. Button (Shows list of transactions)
            btn_view = QPushButton("Görüntüle")
            btn_view.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold; padding: 4px;")
            btn_view.clicked.connect(lambda checked, hh=h: self.show_hour_details(hh))
            self.table.setCellWidget(row, 5, btn_view)

    def show_hour_details(self, hour_str: str):
        """Shows a list of transactions for that specific hour."""
        transactions = get_sales_in_hour_slice(self.last_start_str, self.last_end_str, hour_str)
        
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Saat {hour_str}:00 - İşlem Listesi")
        dlg.resize(600, 450)
        
        dlg_layout = QVBoxLayout(dlg)
        
        # Detail Table
        det_table = QTableWidget()
        # Added "Fiş" column
        det_table.setColumnCount(5)
        det_table.setHorizontalHeaderLabels(["Saat", "Ödeme", "Tutar", "Not", "Fiş"])
        
        header = det_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Button
        
        det_table.setRowCount(len(transactions))
        
        for i, tr in enumerate(transactions):
            sale_id = tr["id"]

            # Extract time
            dt_str = str(tr["datetime"]).replace("T", " ")
            time_part = dt_str.split(" ")[1] if " " in dt_str else dt_str
            
            det_table.setItem(i, 0, QTableWidgetItem(time_part))
            det_table.setItem(i, 1, QTableWidgetItem(tr["payment_method"]))
            
            # Color amounts
            amount = tr["total_amount"]
            amt_item = QTableWidgetItem(f"{amount:,.2f}")
            if amount < 0:
                amt_item.setForeground(Qt.GlobalColor.red)
            det_table.setItem(i, 2, amt_item)
            
            det_table.setItem(i, 3, QTableWidgetItem(tr["note"] or ""))

            # --- Second Layer Button: View Receipt ---
            btn_receipt = QPushButton("Fiş Gör")
            btn_receipt.setStyleSheet("background-color: #3498db; color: white; font-weight: bold; padding: 4px;")
            # Capture sale_id
            btn_receipt.clicked.connect(lambda checked, sid=sale_id: self.show_receipt_dialog(sid))
            det_table.setCellWidget(i, 4, btn_receipt)

        dlg_layout.addWidget(det_table)
        
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(dlg.reject)
        dlg_layout.addWidget(btn_box)
        
        dlg.exec()

    def show_receipt_dialog(self, sale_id: int):
        """Fetches full sale details and shows a popup receipt."""
        sale = get_sale_by_id(sale_id)
        items = get_sale_items_by_id(sale_id)

        if not sale:
            QMessageBox.warning(self, "Hata", "Satış kaydı bulunamadı.")
            return

        date_str = str(sale["datetime"]).replace("T", " ")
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
        txt_edit.setStyleSheet("font-family: monospace; font-size: 12px; background-color: #fcfcfc; color: black;")
        layout.addWidget(txt_edit)
        
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(dlg.reject)
        layout.addWidget(btn_box)
        
        dlg.exec()

    def _build_receipt_text(self, sale_id, date_str, payment_method, items, total_amount):
        """Helper to format the receipt string."""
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
            
            suffix = " (IADE)" if qty < 0 else ""
            
            line_str = f"{name:<16} {qty:>4.0f}  {line_total:>7.2f}{suffix}"
            lines.append(line_str)

        lines.append("   ------------------------")
        lines.append(f"TOPLAM: {total_amount:.2f} TL")
        lines.append("")
        lines.append("   ************************")
        return "\n".join(lines)