# app/ui/inventory_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QFormLayout, QDialogButtonBox, QMessageBox,
    QComboBox, QAbstractItemView
)
from PyQt6.QtCore import Qt

# Ensure these functions exist in your app/db.py
from app.db import (
    insert_inventory_item,
    delete_inventory_item,
    load_all_inventory,
)


def _to_float(text: str) -> float:
    text = (text or "").strip().replace(",", ".")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


class ItemDialog(QDialog):
    def __init__(
        self,
        parent=None,
        *,
        categories=None,
        barcode="",
        name="",
        category="",
        sale_price="",
        purchase_price="",
        stock="",
        min_stock="", # <--- New Parameter
        vat="",
        unit="",
        brand=""
    ):
        super().__init__(parent)
        self.setWindowTitle("Ürün Bilgisi")

        if categories is None:
            categories = []

        layout = QFormLayout(self)

        self.edit_barcode = QLineEdit(barcode)
        self.edit_name = QLineEdit(name)

        # --- KATEGORİ COMBO ---
        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)

        unique_cats = sorted(set(c for c in categories if c.strip()))

        self.category_combo.addItem("-")
        for c in unique_cats:
            self.category_combo.addItem(c)

        if category:
            idx = self.category_combo.findText(category)
            if idx >= 0:
                self.category_combo.setCurrentIndex(idx)
            else:
                self.category_combo.setEditText(category)
        else:
            self.category_combo.setCurrentIndex(0)

        self.edit_sale_price = QLineEdit(sale_price)
        self.edit_purchase_price = QLineEdit(purchase_price)
        self.edit_stock = QLineEdit(stock)
        
        # New Field: Critical Stock
        self.edit_min_stock = QLineEdit(min_stock)
        self.edit_min_stock.setPlaceholderText("0")
        
        self.edit_vat = QLineEdit(vat)
        self.edit_unit = QLineEdit(unit)
        self.edit_brand = QLineEdit(brand)

        self.category_combo.currentTextChanged.connect(
            self._maybe_set_default_vat
        )

        layout.addRow("Barkod:", self.edit_barcode)
        layout.addRow("Ürün Adı:", self.edit_name)
        layout.addRow("Kategori:", self.category_combo)
        layout.addRow("Satış Fiyatı:", self.edit_sale_price)
        layout.addRow("Alış Fiyatı:", self.edit_purchase_price)
        layout.addRow("Stok Miktarı:", self.edit_stock)
        layout.addRow("Kritik Stok:", self.edit_min_stock) # <--- Added
        layout.addRow("KDV %:", self.edit_vat)
        layout.addRow("Birim:", self.edit_unit)
        layout.addRow("Marka:", self.edit_brand)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


    def _maybe_set_default_vat(self, text: str) -> None:
        cat = (text or "").strip().lower()
        default_vat: str | None = None

        if cat in ("yiyecek", "yemek", "gıda", "gida"):
            default_vat = "10"
        elif cat in ("icecek", "içecek", "içecekler", "icecekler"):
            default_vat = "10"
        elif cat in ("alkol", "alkollü içecek", "alkollu icecek"):
            default_vat = "20"
        elif cat in ("sigara", "tütün", "tutun"):
            default_vat = "20"
        else:
            return

        if default_vat is not None:
            self.edit_vat.setText(default_vat)

    def _on_accept(self):
        if not self.edit_barcode.text().strip():
            QMessageBox.warning(self, "Doğrulama", "Barkod boş olamaz.")
            return
        if not self.edit_name.text().strip():
            QMessageBox.warning(self, "Doğrulama", "Ürün adı boş olamaz.")
            return

        try:
            _ = float(self.edit_sale_price.text().replace(",", ".") or "0")
            _ = float(self.edit_purchase_price.text().replace(",", ".") or "0")
            _ = float(self.edit_vat.text().replace(",", ".") or "0")
            _ = float(self.edit_stock.text().replace(",", ".") or "0")
            _ = float(self.edit_min_stock.text().replace(",", ".") or "0") # Check min stock
        except ValueError:
            QMessageBox.warning(
                self,
                "Doğrulama",
                "Fiyatlar, KDV ve Stok sayısal değer olmalıdır.",
            )
            return
        self.accept()

    def get_values(self):
        return (
            self.edit_barcode.text().strip(),
            self.edit_name.text().strip(),
            self.category_combo.currentText().strip(),
            self.edit_sale_price.text().strip(),
            self.edit_purchase_price.text().strip(),
            self.edit_stock.text().strip(),
            self.edit_min_stock.text().strip(), # Return min stock
            self.edit_vat.text().strip(),
            self.edit_unit.text().strip(),
            self.edit_brand.text().strip(),
        )


class InventoryPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        # ---------- styling ----------
        self.setObjectName("InventoryRoot")
        self.setStyleSheet("""
            QWidget#InventoryRoot {
                background-color: #ecf0f1;
                color: #2c3e50;
                font-size: 13px;
            }
            QLabel#InventoryTitle {
                font-size: 22px;
                font-weight: bold;
                color: #2c3e50;
            }
            QPushButton {
                background-color: #1f6c8e;
                border-radius: 4px;
                border: none;
                color: #ffffff;
                padding: 6px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #15516a;
            }
            QPushButton#DeleteButton {
                background-color: #c0392b;
            }
            QPushButton#DeleteButton:hover {
                background-color: #922b21;
            }
            QLineEdit#SearchBox {
                background-color: #ffffff;
                border: 1px solid #bdc3c7;
                padding: 4px;
                color: #2c3e50;
            }
            QTableWidget {
                background-color: #ffffff;
                alternate-background-color: #f7f9f9;
                gridline-color: #d0d0d0;
                color: #2c3e50;
            }
            QHeaderView::section {
                background-color: #1f6c8e;
                color: #ffffff;
                padding: 4px;
                border: 1px solid #d0d0d0;
                font-weight: bold;
            }
            QLabel#StatusLabel {
                color: #7f8c8d;
            }
            QLabel[role="TotalsCaption"] {
                font-size: 12px;
                color: #7f8c8d;
            }
            QLabel[role="TotalsValue"] {
                font-size: 18px;
                font-weight: bold;
                color: #2c3e50;
            }
        """)

        self.base_categories: set[str] = {"Sigara", "Alkol", "Yiyecek", "Icecek"}
        self.categories: set[str] = set(self.base_categories)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        # --- top bar: buttons + search ---
        top_bar = QHBoxLayout()
        self.btn_add = QPushButton("Ürün Ekle")
        self.btn_edit = QPushButton("Ürün Düzenle")
        self.btn_delete = QPushButton("Ürün Sil")
        self.btn_delete.setObjectName("DeleteButton")

        self.btn_refresh = QPushButton("Yenile")
        self.btn_refresh.setStyleSheet("background-color: #27ae60;")

        top_bar.addWidget(self.btn_add)
        top_bar.addWidget(self.btn_edit)
        top_bar.addWidget(self.btn_delete)
        top_bar.addWidget(self.btn_refresh) 
        top_bar.addStretch()

        search_label = QLabel("🔍 Ara:")
        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchBox")
        self.search_input.setPlaceholderText("İsme, barkoda veya kategoriye göre ara...")
        self.search_input.setFixedWidth(260)

        top_bar.addWidget(search_label)
        top_bar.addWidget(self.search_input)
        main_layout.addLayout(top_bar)

        # --- Table ---
        self.table = QTableWidget(0, 10, self) # 10 Columns
        self.table.setHorizontalHeaderLabels([
            "Barkodu",
            "Ürün Adı",
            "Satış Fiyatı",
            "Alış Fiyatı",
            "Stok Miktarı",
            "Kritik Stok", # New Column Header
            "KDV %",
            "Birim",
            "Kategori",
            "Marka",
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        main_layout.addWidget(self.table)

        # --- Totals row ---
        totals_row = QHBoxLayout()

        def make_total_block(caption: str):
            box = QVBoxLayout()
            lbl_cap = QLabel(caption)
            lbl_cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_cap.setProperty("role", "TotalsCaption")

            lbl_val = QLabel("0")
            lbl_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_val.setProperty("role", "TotalsValue")

            box.addWidget(lbl_cap)
            box.addWidget(lbl_val)
            return box, lbl_val

        miktar_box, self.lbl_total_items = make_total_block("Miktar")
        stok_box, self.lbl_total_stock = make_total_block("Stok Miktarı")
        satis_box, self.lbl_total_sales = make_total_block("Satış Toplamı")
        alis_box, self.lbl_total_purchases = make_total_block("Alış Toplamı")

        totals_row.addLayout(miktar_box)
        totals_row.addStretch()
        totals_row.addLayout(stok_box)
        totals_row.addStretch()
        totals_row.addLayout(satis_box)
        totals_row.addStretch()
        totals_row.addLayout(alis_box)

        main_layout.addLayout(totals_row)

        # --- Status label ---
        self.status_label = QLabel("0 ürün")
        self.status_label.setObjectName("StatusLabel")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        main_layout.addWidget(self.status_label)

        # connections
        self.btn_add.clicked.connect(self.add_item)
        self.btn_edit.clicked.connect(self.edit_item)
        self.btn_delete.clicked.connect(self.delete_item)
        self.btn_refresh.clicked.connect(self.refresh_data) 
        self.search_input.textChanged.connect(self.apply_filter)
        self.search_input.returnPressed.connect(self.handle_barcode_scan)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)

        # Initial load
        self.refresh_data()

    # ---------- AUTO-REFRESH ON VIEW ----------
    def showEvent(self, event) -> None:
        """
        This function is called automatically every time
        the user clicks on the Inventory tab/page.
        """
        super().showEvent(event)
        self.refresh_data()

    # ---------- core actions ----------

    def refresh_data(self) -> None:
        """Loads all inventory items from the database into the table."""
        self.table.setRowCount(0)
        
        try:
            items = load_all_inventory() # Fetch from DB
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veritabanı okunamadı: {e}")
            return

        for item in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            def safe_str(k): return str(item.get(k) or "")
            def safe_fmt(val, fmt="{:.2f}"): return fmt.format(float(val or 0))

            barcode = safe_str("barcode")
            name = safe_str("name")
            sale = safe_fmt(item.get("sale_price"))
            purchase = safe_fmt(item.get("purchase_price"))
            
            # Stock and Min Stock
            stock_val = float(item.get("stock") or 0)
            stock = f"{stock_val:g}"
            
            min_stock_val = float(item.get("min_stock") or 0)
            min_stock = f"{min_stock_val:g}"
            
            vat = safe_fmt(item.get("vat"), "{:.0f}")
            unit = safe_str("unit")
            category = safe_str("category")
            brand = safe_str("brand")

            self._set_row(row, barcode, name, sale, purchase,
                          stock, min_stock, vat, unit, category, brand)

        self._collect_categories()
        self.update_status()

    def add_item(self) -> None:
        dialog = ItemDialog(self, categories=sorted(self.categories))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            v = dialog.get_values()
            
            insert_inventory_item(
                v[0], v[1], v[2],
                _to_float(v[3]), _to_float(v[4]),
                _to_float(v[5]), _to_float(v[6]), # Stock, MinStock
                _to_float(v[7]), v[8], v[9],
            )
            self.refresh_data()

    def edit_item(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Düzenle", "Lütfen düzenlemek için bir satır seçin.")
            return

        values = self._get_row(row)
        # Note: _get_row order must match table columns
        (barcode, name, sale, purchase, stock, min_stock, vat, unit, category, brand) = values

        dialog = ItemDialog(
            self,
            categories=sorted(self.categories),
            barcode=barcode,
            name=name,
            category=category,
            sale_price=sale,
            purchase_price=purchase,
            stock=stock,
            min_stock=min_stock, # Pass to dialog
            vat=vat,
            unit=unit,
            brand=brand,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            v = dialog.get_values()

            insert_inventory_item(
                v[0], v[1], v[2],
                _to_float(v[3]), _to_float(v[4]),
                _to_float(v[5]), _to_float(v[6]), # Stock, MinStock
                _to_float(v[7]), v[8], v[9],
            )
            self.refresh_data()

    def delete_item(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Sil", "Lütfen silmek için bir satır seçin.")
            return

        barcode = self._item_text(row, 0)
        name = self._item_text(row, 1)
        reply = QMessageBox.question(
            self,
            "Onay",
            f"Bu ürünü silmek istiyor musunuz?\n{barcode} - {name}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            delete_inventory_item(barcode)
            self.refresh_data()

    def apply_filter(self, text: str) -> None:
        text = text.strip().lower()
        for row in range(self.table.rowCount()):
            barcode = self._item_text(row, 0).lower()
            name = self._item_text(row, 1).lower()
            category = self._item_text(row, 8).lower()
            brand = self._item_text(row, 9).lower()

            match = (
                text == "" or
                text in barcode or
                text in name or
                text in category or
                text in brand
            )
            self.table.setRowHidden(row, not match)
        self.update_status()

    def handle_barcode_scan(self) -> None:
        code = self.search_input.text().strip()
        if not code:
            return

        found_row = -1
        for r in range(self.table.rowCount()):
            if self._item_text(r, 0) == code:
                found_row = r
                break

        if found_row >= 0:
            self.table.setCurrentRow(found_row)
            item = self.table.item(found_row, 0)
            if item is not None:
                self.table.scrollToItem(
                    item, QAbstractItemView.ScrollHint.PositionCenter
                )

    def update_status(self) -> None:
        total_rows = self.table.rowCount()
        visible_rows = sum(
            not self.table.isRowHidden(r) for r in range(total_rows)
        )
        if total_rows == visible_rows:
            self.status_label.setText(f"{total_rows} ürün")
        else:
            self.status_label.setText(f"{visible_rows} / {total_rows} ürün gösteriliyor")
        self._recalc_totals()

    # ---------- helpers ----------

    def _item_text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text() if item is not None else ""

    def _set_row(self, row: int, barcode: str, name: str,
                 sale_price: str, purchase_price: str,
                 stock: str, min_stock: str, vat: str, unit: str,
                 category: str, brand: str) -> None:
        self.table.setItem(row, 0, QTableWidgetItem(barcode))
        self.table.setItem(row, 1, QTableWidgetItem(name))
        self.table.setItem(row, 2, QTableWidgetItem(sale_price))
        self.table.setItem(row, 3, QTableWidgetItem(purchase_price))
        
        # Stock Items with color logic
        stock_item = QTableWidgetItem(stock)
        min_stock_item = QTableWidgetItem(min_stock)
        
        # Highlight Red if Low Stock
        if _to_float(stock) <= _to_float(min_stock) and _to_float(min_stock) > 0:
            stock_item.setForeground(Qt.GlobalColor.red)
            min_stock_item.setForeground(Qt.GlobalColor.red)
            
        self.table.setItem(row, 4, stock_item)
        self.table.setItem(row, 5, min_stock_item)
        
        self.table.setItem(row, 6, QTableWidgetItem(vat))
        self.table.setItem(row, 7, QTableWidgetItem(unit))
        self.table.setItem(row, 8, QTableWidgetItem(category))
        self.table.setItem(row, 9, QTableWidgetItem(brand))

    def _get_row(self, row: int):
        return (
            self._item_text(row, 0),
            self._item_text(row, 1),
            self._item_text(row, 2),
            self._item_text(row, 3),
            self._item_text(row, 4),
            self._item_text(row, 5),
            self._item_text(row, 6),
            self._item_text(row, 7),
            self._item_text(row, 8),
            self._item_text(row, 9),
        )

    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        _ = col
        self.table.selectRow(row)
        self.edit_item()

    def _collect_categories(self) -> None:
        self.categories = set(self.base_categories)
        for r in range(self.table.rowCount()):
            cat = self._item_text(r, 8).strip() # Category is index 8 now
            if cat:
                self.categories.add(cat)

    def _recalc_totals(self) -> None:
        total_items = 0
        total_stock = 0.0
        total_sales = 0.0
        total_purchases = 0.0

        for r in range(self.table.rowCount()):
            if self.table.isRowHidden(r):
                continue
            total_items += 1
            stock = _to_float(self._item_text(r, 4))
            sale_price = _to_float(self._item_text(r, 2))
            purchase_price = _to_float(self._item_text(r, 3))
            
            total_stock += stock
            total_sales += sale_price * stock
            total_purchases += purchase_price * stock

        self.lbl_total_items.setText(str(total_items))
        self.lbl_total_stock.setText(f"{total_stock:g}")
        self.lbl_total_sales.setText(f"{total_sales:,.2f} ₺".replace(",", "."))
        self.lbl_total_purchases.setText(f"{total_purchases:,.2f} ₺".replace(",", "."))