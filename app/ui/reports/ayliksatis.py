from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, 
    QHeaderView, QLabel, QPushButton, QMessageBox,
    QDialog, QDialogButtonBox, QPlainTextEdit
)
from PyQt6.QtCore import Qt, QDateTime
from db import (
    get_monthly_group_stats, 
    get_sales_for_month_str,
    get_sale_by_id,
    get_sale_items_by_id
)

class AylikSatisReport(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.lbl_info = QLabel("Aylık Satış Özeti (Sadece Aylık Toplamlar)")
        layout.addWidget(self.lbl_info)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        # Columns focus on Monthly summary
        self.table.setHorizontalHeaderLabels(["Dönem (Ay)", "İşlem Adeti", "Nakit", "Kart", "Toplam Ciro", "Detay"])
        
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) 
        
        layout.addWidget(self.table)

    def _manage_parent_filters(self, hide=True):
        """Hides/Shows filters in the mutual Islemler page to prevent confusion."""
        parent_page = self.window().findChild(QWidget, "IslemlerRoot")
        if parent_page:
            # Finding widgets by the variable names used in Islemler.py
            # Note: We also hide the labels associated with them in the form layout
            if hasattr(parent_page, 'edit_cari'):
                parent_page.edit_cari.setVisible(not hide)
                # Hide the label 'Cari Adı:'
                label_cari = parent_page.findChild(QLabel, "", Qt.FindChildOption.FindDirectChildrenOnly)
                # Since QFormLayout labels are tricky to find, we often toggle the widget itself
                # and its label if we have references. 
            if hasattr(parent_page, 'combo_lokasyon'):
                parent_page.combo_lokasyon.setVisible(not hide)

    def showEvent(self, event):
        """Triggered when this report is selected in the StackedWidget."""
        super().showEvent(event)
        self._manage_parent_filters(hide=True)

    def hideEvent(self, event):
        """Triggered when switching to another report."""
        super().hideEvent(event)
        self._manage_parent_filters(hide=False)

    def refresh(self, start_dt: QDateTime, end_dt: QDateTime):
        # Strictly YYYY-MM-DD for the query
        s_str = start_dt.toString("yyyy-MM-dd")
        e_str = end_dt.toString("yyyy-MM-dd")

        try:
            data = get_monthly_group_stats(s_str, e_str)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı hatası: {e}")
            return
        
        self.table.setRowCount(0)
        if not data: return

        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # 1. Month (Only YYYY-MM)
            self.table.setItem(row, 0, QTableWidgetItem(row_data["month_str"]))
            self.table.setItem(row, 1, QTableWidgetItem(str(row_data["txn_count"])))
            
            cash = row_data["cash_total"] or 0.0
            card = row_data["card_total"] or 0.0
            total = row_data["grand_total"] or 0.0
            
            self.table.setItem(row, 2, QTableWidgetItem(f"₺{cash:,.2f}"))
            self.table.setItem(row, 3, QTableWidgetItem(f"₺{card:,.2f}"))
            
            item_total = QTableWidgetItem(f"₺{total:,.2f}")
            f = item_total.font()
            f.setBold(True)
            item_total.setFont(f)
            self.table.setItem(row, 4, item_total)

            btn_view = QPushButton("İşlemler")
            btn_view.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold;")
            btn_view.clicked.connect(lambda checked, m=row_data["month_str"]: self.show_month_details(m))
            self.table.setCellWidget(row, 5, btn_view)

    def show_month_details(self, month_str: str):
        """Shows list of transactions for that month, NO day or hour shown."""
        transactions = get_sales_for_month_str(month_str)
        
        dlg = QDialog(self)
        dlg.setWindowTitle(f"{month_str} Dönemi Detayı")
        dlg.resize(450, 400)
        
        dlg_layout = QVBoxLayout(dlg)
        det_table = QTableWidget()
        det_table.setColumnCount(3)
        # Removed Date/Hour entirely
        det_table.setHorizontalHeaderLabels(["İşlem No", "Ödeme Tipi", "Tutar"])
        det_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        det_table.setRowCount(len(transactions))
        for i, tr in enumerate(transactions):
            det_table.setItem(i, 0, QTableWidgetItem(f"ID: {tr['id']}"))
            det_table.setItem(i, 1, QTableWidgetItem(tr["payment_method"]))
            
            amount = tr["total_amount"]
            amt_item = QTableWidgetItem(f"₺{amount:,.2f}")
            if amount < 0: amt_item.setForeground(Qt.GlobalColor.red)
            det_table.setItem(i, 2, amt_item)

        dlg_layout.addWidget(det_table)
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btn_box.rejected.connect(dlg.reject)
        dlg_layout.addWidget(btn_box)
        dlg.exec()