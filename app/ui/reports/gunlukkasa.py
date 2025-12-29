from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QPushButton, QDialog, QLabel, QHeaderView, QDialogButtonBox, QHBoxLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtGui import QTextDocument, QFont, QPainter
from db import get_daily_sale_items

class GunlukKasaReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Saat", "Fiş No", "Ödeme", "Toplam", "İşlem"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.layout.addWidget(self.table)
        
        self._items_cache = []

    def refresh(self, start_dt, end_dt):
        py_date = start_dt.date().toPyDate()
        self._items_cache = get_daily_sale_items(py_date)
        
        sales_map = {}
        for row in self._items_cache:
            sale_id = row.get("sale_id")
            if not sale_id: continue
            
            if sale_id not in sales_map:
                sales_map[sale_id] = {
                    "sale_id": sale_id,
                    "datetime": row.get("datetime", ""),
                    "payment_method": row.get("payment_method", ""),
                    "total": 0.0
                }
            sales_map[sale_id]["total"] += float(row.get("line_total", 0.0) or 0.0)

        sales_list = sorted(sales_map.values(), key=lambda x: x["datetime"], reverse=True)

        self.table.setRowCount(0)
        for sale in sales_list:
            dt_str = sale["datetime"]
            time_str = dt_str[11:19] if len(dt_str) >= 19 else dt_str
            
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(time_str))
            self.table.setItem(row, 1, QTableWidgetItem(str(sale["sale_id"])))
            self.table.setItem(row, 2, QTableWidgetItem(sale["payment_method"]))
            self.table.setItem(row, 3, QTableWidgetItem(f"{sale['total']:.2f}"))
            
            btn = QPushButton("Görüntüle")
            btn.clicked.connect(lambda _, sid=sale["sale_id"]: self._show_details(sid))
            self.table.setCellWidget(row, 4, btn)

    def _show_details(self, sale_id):
        items = [r for r in self._items_cache if r.get("sale_id") == sale_id]
        if not items: return

        dlg = QDialog(self)
        dlg.setWindowTitle(f"Fiş Detayı - #{sale_id}")
        layout = QVBoxLayout(dlg)
        
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["Barkod", "Ürün", "Miktar", "Birim", "Tutar"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        total = 0.0
        for rdata in items:
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, QTableWidgetItem(str(rdata.get("barcode") or "")))
            table.setItem(row, 1, QTableWidgetItem(str(rdata.get("name") or "")))
            table.setItem(row, 2, QTableWidgetItem(str(rdata.get("quantity"))))
            table.setItem(row, 3, QTableWidgetItem(f"{float(rdata.get('unit_price') or 0):.2f}"))
            lt = float(rdata.get('line_total') or 0)
            table.setItem(row, 4, QTableWidgetItem(f"{lt:.2f}"))
            total += lt
            
        layout.addWidget(table)
        
        # Bottom Layout for Buttons
        bottom_layout = QHBoxLayout()
        
        btn_print = QPushButton("Fişi Yazdır")
        btn_print.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        btn_print.clicked.connect(lambda: self._print_receipt(sale_id, items, total))
        
        close_btn = QPushButton("Kapat")
        close_btn.clicked.connect(dlg.close)
        
        bottom_layout.addWidget(btn_print)
        bottom_layout.addStretch()
        bottom_layout.addWidget(close_btn)
        
        layout.addLayout(bottom_layout)
        dlg.resize(700, 400)
        dlg.exec()

    def _print_receipt(self, sale_id, items, total):
        """Generates a plain-text receipt and sends it to the printer."""
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        
        # Open Print Dialog
        dialog = QPrintDialog(printer, self)
        if dialog.exec() != QPrintDialog.DialogCode.Accepted:
            return

        # Prepare Text Document
        doc = QTextDocument()
        font = QFont("Courier New", 10)  # Monospace font is better for receipts
        doc.setDefaultFont(font)
        
        # Get Transaction Date
        dt = items[0].get("datetime", "").replace("T", " ") if items else ""
        pm = items[0].get("payment_method", "")

        # Create Receipt HTML/Text
        html = f"""
        <div style="text-align: center;">
            <h3>BAKKAL POS FIŞI</h3>
            <p>Fiş No: {sale_id}<br>Tarih: {dt}<br>Ödeme: {pm}</p>
        </div>
        <hr>
        <table width="100%">
            <tr>
                <th align="left">Ürün</th>
                <th align="center">Adet</th>
                <th align="right">Tutar</th>
            </tr>
        """
        for it in items:
            html += f"""
            <tr>
                <td>{it.get('name', '')[:18]}</td>
                <td align="center">{it.get('quantity')}</td>
                <td align="right">{float(it.get('line_total', 0)):.2f}</td>
            </tr>
            """
        
        html += f"""
        </table>
        <hr>
        <div style="text-align: right; font-weight: bold; font-size: 14px;">
            TOPLAM: {total:.2f} TL
        </div>
        <div style="text-align: center; margin-top: 20px;">
            <p>Bizi Tercih Ettiğiniz İçin Teşekkürler!</p>
        </div>
        """
        
        doc.setHtml(html)
        doc.print_(printer)