# app/ui/sales_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QFrame, QSizePolicy,
    QTableWidget, QHeaderView, QLineEdit,
    QMessageBox, QTableWidgetItem,
    QDialog, QPlainTextEdit, QDialogButtonBox,
    QInputDialog, QAbstractItemView, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from datetime import datetime

from db import record_sale, get_inventory_item, update_inventory_stock, log_cancellation


def _to_float(text: str) -> float:
    text = (text or "").strip().replace(",", ".")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


class SalesPage(QWidget):
    # 🔔 Other pages (Islemler) can listen to this
    sale_completed = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        # Remember last receipt for "Yazdır"
        self.last_receipt_text: str | None = None
        self.last_sale_id: int | None = None

        # State: Is the refund toggle active?
        self.is_refund_mode_active: bool = False 

        # =============== GLOBAL STYLING ===============
        self.setStyleSheet("""
            QWidget {
                background-color: #1f2529;
                color: #ffffff;
                font-size: 14px;
            }
            QPushButton.NumKey {
                background-color: #1f6c8e;
                border: none;
                color: white;
                font-size: 18px;
                font-weight: bold;
                padding: 6px;
            }
            QPushButton.NumKey:pressed {
                background-color: #15516a;
            }

            /* BLACK TOP BAR */
            QFrame#TopBar {
                background-color: #000000;
            }

            /* BIG TOTAL at top (white) */
            QLabel#TotalLabelText {
                color: #ffffff;
                font-size: 22px;
                font-weight: bold;
            }
            QLabel#TotalLabelAmount {
                color: #ffffff;
                font-size: 28px;
                font-weight: bold;
            }

            /* ===== PAYMENT BUTTONS ===== */

            QPushButton.PayButtonCash { background-color: #c0392b; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            QPushButton.PayButtonCash:checked { background-color: #e74c3c; border: 2px solid #f1c40f; }
            
            QPushButton.PayButtonCard { background-color: #b03a2e; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            QPushButton.PayButtonCard:checked { background-color: #d35400; border: 2px solid #f1c40f; }

            QPushButton.PayButtonCollect { background-color: #27ae60; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            QPushButton.PayButtonDiscount { background-color: #2980b9; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            
            QPushButton.PayButtonRefund { background-color: #f1c40f; border: none; color: #000000; font-size: 14px; font-weight: bold; padding: 8px; }
            /* Stay orange when checked */
            QPushButton.PayButtonRefund:checked { background-color: #e67e22; border: 2px solid #ffffff; color: #000000; }

            QPushButton.PayButtonReprint { background-color: #1f6c8e; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            
            QPushButton.PayButtonDelete { background-color: #c0392b; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }
            QPushButton.PayButtonCancelAll { background-color: #8c2a20; border: none; color: white; font-size: 14px; font-weight: bold; padding: 8px; }

            /* ===== SPECIAL ITEM BUTTONS (Purple) ===== */
            QPushButton.SpecialItemBtn {
                background-color: #8e44ad; /* Purple */
                border: none;
                color: white;
                font-size: 14px;
                font-weight: bold;
                padding: 8px;
            }
            QPushButton.SpecialItemBtn:pressed {
                background-color: #6c3483;
            }

            /* WHITE BOARD */
            QFrame#Board {
                background-color: #ffffff;
                border: 1px solid #111111;
            }

            QTableWidget#LineItemsTable {
                background-color: #ffffff;
                color: #000000;
                gridline-color: #d0d0d0;
                selection-background-color: #d6eaf8;
                selection-color: #000000;
            }
            QHeaderView::section {
                background-color: #1f6c8e;
                color: white;
                font-weight: bold;
                padding: 4px;
                border: 1px solid #d0d0d0;
            }
        """)

        # ================= MAIN LAYOUT (vertical) =================
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # =====================================================
        # 1) BLACK TOP BAR
        # =====================================================
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar_layout = QHBoxLayout(top_bar)
        top_bar_layout.setContentsMargins(8, 4, 8, 4)
        top_bar_layout.setSpacing(16)

        total_label_text = QLabel("Toplam")
        total_label_text.setObjectName("TotalLabelText")
        self.total_label_amount = QLabel("₺0,00")
        self.total_label_amount.setObjectName("TotalLabelAmount")

        total_box = QHBoxLayout()
        total_box.addWidget(total_label_text)
        total_box.addSpacing(12)
        total_box.addWidget(self.total_label_amount)

        top_bar_layout.addLayout(total_box)
        top_bar_layout.addStretch()

        self.btn_nakit_mode = QPushButton("Nakit")
        self.btn_nakit_mode.setProperty("class", "PayButtonCash")
        self.btn_nakit_mode.setCheckable(True)
        self.btn_nakit_mode.setChecked(True)

        self.btn_kart_mode = QPushButton("Kart")
        self.btn_kart_mode.setProperty("class", "PayButtonCard")
        self.btn_kart_mode.setCheckable(True)

        self.btn_nakit_mode.clicked.connect(self._select_cash_mode)
        self.btn_kart_mode.clicked.connect(self._select_card_mode)

        for b in (self.btn_nakit_mode, self.btn_kart_mode):
            b.setMinimumHeight(32)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        mode_row = QHBoxLayout()
        mode_row.addWidget(self.btn_nakit_mode)
        mode_row.addWidget(self.btn_kart_mode)

        top_bar_layout.addLayout(mode_row)
        main_layout.addWidget(top_bar)

        # =====================================================
        # 2) WHITE BOARD
        # =====================================================
        board = QFrame()
        board.setObjectName("Board")
        board_layout = QVBoxLayout(board)
        board_layout.setContentsMargins(8, 8, 8, 8)
        board_layout.setSpacing(6)

        # --- BARCODE + QTY ROW ---
        scan_row = QHBoxLayout()
        lbl_barcode = QLabel("Barkod:")
        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Barkodu tara veya yaz...")
        self.barcode_input.returnPressed.connect(self.add_item_by_barcode)

        lbl_qty = QLabel("Miktar:")
        self.qty_input = QLineEdit("1")
        self.qty_input.setFixedWidth(60)

        btn_add_line = QPushButton("Ekle")
        btn_add_line.clicked.connect(self.add_item_by_barcode)

        scan_row.addWidget(lbl_barcode)
        scan_row.addWidget(self.barcode_input)
        scan_row.addSpacing(12)
        scan_row.addWidget(lbl_qty)
        scan_row.addWidget(self.qty_input)
        scan_row.addStretch()
        scan_row.addWidget(btn_add_line)
        board_layout.addLayout(scan_row)

        # --- TABLE ---
        self.items_table = QTableWidget(0, 6)
        self.items_table.setObjectName("LineItemsTable")
        self.items_table.setHorizontalHeaderLabels([
            "BARKOD", "ÜRÜN ADI", "MİKTAR", "B. FİYATI", "KDV", "TUTAR"
        ])
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.items_table.setMinimumHeight(240)
        
        self.items_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.items_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.items_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)

        self.items_table.cellChanged.connect(self._recalculate_total)
        board_layout.addWidget(self.items_table, 1)

        main_layout.addWidget(board, 5)

        # =====================================================
        # 3) NUM KEYPAD
        # =====================================================
        keypad_layout = QGridLayout()
        keypad_layout.setSpacing(4)
        def add_key(text: str, row: int, col: int, colspan: int = 1):
            btn = QPushButton(text)
            btn.setObjectName("NumKey")
            btn.setProperty("class", "NumKey")
            btn.setMinimumHeight(40)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
            keypad_layout.addWidget(btn, row, col, 1, colspan)
        
        add_key("1",0,0); add_key("2",0,1); add_key("3",0,2); add_key("4",0,3); add_key("5",0,4); add_key("6",0,5)
        add_key("7",1,0); add_key("8",1,1); add_key("9",1,2); add_key("0",1,3); add_key(".",1,4); add_key("★",1,5)
        add_key("↩",2,0, colspan=6)

        keypad_widget = QWidget()
        keypad_widget.setLayout(keypad_layout)
        keypad_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        main_layout.addWidget(keypad_widget)

        # =====================================================
        # 4) SPECIAL ITEMS ROW (IDDAA, LOTO)
        # =====================================================
        special_row = QHBoxLayout()
        special_row.setSpacing(8)

        self.btn_iddaa = QPushButton("İDDAA")
        self.btn_iddaa.setProperty("class", "SpecialItemBtn")
        self.btn_iddaa.clicked.connect(lambda: self._handle_special_item("İDDAA"))

        self.btn_loto = QPushButton("SAYISAL LOTO")
        self.btn_loto.setProperty("class", "SpecialItemBtn")
        self.btn_loto.clicked.connect(lambda: self._handle_special_item("SAYISAL LOTO"))

        for b in (self.btn_iddaa, self.btn_loto):
            b.setMinimumHeight(45)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            special_row.addWidget(b)

        main_layout.addLayout(special_row)

        # =====================================================
        # 5) BOTTOM PAYMENT BUTTONS
        # =====================================================
        pay_row = QHBoxLayout()

        btn_tahsilat = QPushButton("Tahsilat")
        btn_tahsilat.setProperty("class", "PayButtonCollect")
        btn_tahsilat.clicked.connect(self.finalize_sale)

        self.btn_indirim = QPushButton("İndirim")
        self.btn_indirim.setProperty("class", "PayButtonDiscount")
        self.btn_indirim.clicked.connect(self.handle_discount_clicked)

        self.btn_iade = QPushButton("İade Modu")
        self.btn_iade.setProperty("class", "PayButtonRefund")
        self.btn_iade.setCheckable(True) 
        self.btn_iade.clicked.connect(self.handle_refund_clicked)

        self.btn_yazdir = QPushButton("Yazdır")
        self.btn_yazdir.setProperty("class", "PayButtonReprint")
        self.btn_yazdir.clicked.connect(self.show_last_receipt)

        self.btn_delete_selected = QPushButton("Seçili Ürünü Sil")
        self.btn_delete_selected.setProperty("class", "PayButtonDelete")
        self.btn_delete_selected.clicked.connect(self.handle_item_delete_clicked)

        self.btn_cancel_all = QPushButton("Tüm Sepeti İptal")
        self.btn_cancel_all.setProperty("class", "PayButtonCancelAll")
        self.btn_cancel_all.clicked.connect(self.handle_cancel_all_clicked)

        for b in (btn_tahsilat, self.btn_indirim, self.btn_iade, self.btn_yazdir, self.btn_delete_selected, self.btn_cancel_all):
            b.setMinimumHeight(45)
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            pay_row.addWidget(b)

        main_layout.addLayout(pay_row)

        self._refocus_barcode()

    # ------------- GLOBAL SCAN -------------
    def handle_global_barcode(self, barcode: str):
        self.barcode_input.setText(barcode)
        self.add_item_by_barcode()

    def _refocus_barcode(self) -> None:
        if hasattr(self, "barcode_input") and self.barcode_input is not None:
            self.barcode_input.setFocus()
            self.barcode_input.selectAll()

    # ------------- HELPER LOGIC -------------
    def _select_cash_mode(self) -> None:
        self.btn_nakit_mode.setChecked(True)
        self.btn_kart_mode.setChecked(False)
        self._refocus_barcode()

    def _select_card_mode(self) -> None:
        self.btn_kart_mode.setChecked(True)
        self.btn_nakit_mode.setChecked(False)
        self._refocus_barcode()

    def _cell_text(self, row: int, col: int) -> str:
        item = self.items_table.item(row, col)
        return item.text() if item is not None else ""

    def _set_cell(self, row: int, col: int, text: str) -> None:
        self.items_table.setItem(row, col, QTableWidgetItem(text))

    def _compute_subtotal(self) -> float:
        subtotal = 0.0
        for r in range(self.items_table.rowCount()):
            val = self._cell_text(r, 5)
            subtotal += _to_float(val)
        return subtotal

    def _get_current_totals(self) -> tuple[float, float, float]:
        # Subtotal includes the negative values from discount lines
        total = self._compute_subtotal()
        # Discount logic is now integrated into table rows, so pure discount var is 0
        return total, 0.0, total

    def _recalculate_total(self, *_args) -> None:
        _, _, total_amount = self._get_current_totals()
        self.total_label_amount.setText(f"₺{total_amount:,.2f}".replace(",", "."))

    # ------------- SPECIAL ITEMS LOGIC (BIG DIALOG) -------------

    def _get_big_price_input(self, title: str, label_text: str) -> tuple[float, bool]:
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.setModal(True)
        dlg.resize(400, 220)
        
        dlg.setStyleSheet("""
            QDialog { background-color: #2c3e50; color: white; }
            QLabel { font-size: 22px; font-weight: bold; color: white; margin-bottom: 10px; }
            QDoubleSpinBox { 
                font-size: 32px; font-weight: bold; padding: 5px; 
                background-color: white; color: black; 
                border: 2px solid #3498db;
            }
            QPushButton {
                font-size: 18px; font-weight: bold; padding: 10px; min-width: 100px;
                background-color: #3498db; color: white; border: none; border-radius: 4px;
            }
            QPushButton:pressed { background-color: #2980b9; }
        """)

        layout = QVBoxLayout(dlg)
        
        lbl = QLabel(label_text)
        layout.addWidget(lbl)
        
        spin = QDoubleSpinBox()
        spin.setRange(0, 99999.99)
        spin.setDecimals(2)
        spin.setSuffix(" TL")
        spin.setValue(0)
        spin.selectAll() 
        layout.addWidget(spin)
        
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        layout.addWidget(btns)
        
        spin.setFocus()
        
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return spin.value(), True
        return 0.0, False

    def _handle_special_item(self, item_name: str):
        price, ok = self._get_big_price_input(item_name, f"{item_name} Tutarı (TL):")
        if ok and price > 0:
            self.add_special_line_item(item_name, price)
        self._refocus_barcode()

    def add_special_line_item(self, name: str, price: float):
        row = self.items_table.rowCount()
        self.items_table.insertRow(row)
        
        self._set_cell(row, 0, "") 
        self._set_cell(row, 1, name)
        self._set_cell(row, 2, "1")
        self._set_cell(row, 3, f"{price:.2f}")
        self._set_cell(row, 4, "0")
        self._set_cell(row, 5, f"{price:.2f}")
        
        self._recalculate_total()

    # ------------- STANDARD ITEMS -------------

    def add_item_by_barcode(self) -> None:
        barcode = (self.barcode_input.text() or "").strip()
        if not barcode:
            self._refocus_barcode()
            return

        qty = _to_float(self.qty_input.text())
        if qty <= 0: qty = 1.0

        item = get_inventory_item(barcode)
        if item is None:
            QMessageBox.warning(self, "Ürün Bulunamadı", f"Barkod bulunamadı:\n{barcode}")
            self._refocus_barcode()
            return

        name = item["name"]
        unit_price = float(item["sale_price"] or 0.0)
        vat = float(item["vat"] or 0.0)

        # --- REFUND LOGIC (PERSISTENT) ---
        is_refund = self.btn_iade.isChecked()

        if is_refund:
            qty = -qty
            
        line_total = unit_price * qty
        is_new_negative = (qty < 0)

        # --- MERGE LOGIC ---
        existing_row = -1
        for r in range(self.items_table.rowCount()):
            row_barcode = self._cell_text(r, 0)
            
            # Check sign of existing row
            current_row_qty = _to_float(self._cell_text(r, 2))
            is_row_negative = (current_row_qty < 0)

            if row_barcode == barcode and (is_row_negative == is_new_negative):
                existing_row = r
                break

        if existing_row >= 0:
            old_qty = _to_float(self._cell_text(existing_row, 2))
            new_qty = old_qty + qty
            new_line_total = new_qty * unit_price
            
            # Update cells
            self._set_cell(existing_row, 2, f"{new_qty:g}")
            self._set_cell(existing_row, 5, f"{new_line_total:.2f}")
            
            color = Qt.GlobalColor.red if new_qty < 0 else Qt.GlobalColor.black
            for c in range(6):
                if self.items_table.item(existing_row, c):
                    self.items_table.item(existing_row, c).setForeground(color)

        else:
            row = self.items_table.rowCount()
            self.items_table.insertRow(row)
            self._set_cell(row, 0, barcode)
            self._set_cell(row, 1, name)
            self._set_cell(row, 2, f"{qty:g}")
            self._set_cell(row, 3, f"{unit_price:.2f}")
            self._set_cell(row, 4, f"{vat:.0f}")
            self._set_cell(row, 5, f"{line_total:.2f}")

            if qty < 0:
                for c in range(6):
                    if self.items_table.item(row, c):
                        self.items_table.item(row, c).setForeground(Qt.GlobalColor.red)
            else:
                for c in range(6):
                    if self.items_table.item(row, c):
                        self.items_table.item(row, c).setForeground(Qt.GlobalColor.black)

        self.barcode_input.clear()
        self.qty_input.setText("1")
        self._refocus_barcode()
        self._recalculate_total()

    # ------------- FINALIZATION -------------

    def _build_receipt_text(self, sale_id: int, payment_method: str,
                            items: list[dict], total_amount: float) -> str:
        now = datetime.now()
        date_str = now.strftime("%d.%m.%Y %H:%M:%S")

        lines: list[str] = []
        lines.append("      BAKKAL POS")
        lines.append("   ************************")
        lines.append(f"Tarih      : {date_str}")
        lines.append(f"İşlem No   : {sale_id}")
        lines.append(f"Ödeme Tipi: {payment_method}")
        lines.append("   ------------------------")
        lines.append("Ürün              Adet   Tutar")
        lines.append("   ------------------------")

        for it in items:
            name = (it["name"] or "")[:16]
            qty = it["quantity"]
            line_total = it["line_total"]
            lines.append(f"{name:<16} {qty:>4.0f}  {line_total:>7.2f}")

        lines.append("   ------------------------")
        lines.append(f"TOPLAM: {total_amount:.2f} TL")
        lines.append("")
        lines.append("  Teşekkür ederiz!")
        lines.append("   ************************")
        return "\n".join(lines)

    def finalize_sale(self) -> None:
        if self.items_table.rowCount() == 0:
            QMessageBox.information(self, "Tahsilat", "Sepet boş.")
            self._refocus_barcode()
            return

        self._recalculate_total()
        # subtotal is the real total because discounts are rows now
        total_amount, _, _ = self._get_current_totals()
        discount_amount = 0.0 

        payment_method = "NAKIT"
        if hasattr(self, "btn_kart_mode") and self.btn_kart_mode.isChecked():
            payment_method = "KART"

        items: list[dict] = []
        has_refund_items = False
        
        for r in range(self.items_table.rowCount()):
            barcode = self._cell_text(r, 0)
            name = self._cell_text(r, 1)
            qty = _to_float(self._cell_text(r, 2))
            unit_price = _to_float(self._cell_text(r, 3))
            kdv = _to_float(self._cell_text(r, 4))
            line_total = _to_float(self._cell_text(r, 5))

            if qty == 0 and line_total == 0: continue 
            if qty < 0 or line_total < 0: has_refund_items = True

            items.append({
                "barcode": barcode or None,
                "name": name,
                "quantity": qty,
                "unit_price": unit_price,
                "vat": kdv,
                "line_total": line_total or (qty * unit_price),
            })

        if total_amount < 0:
            msg_type = "İADE (Müşteriye Ödeme)"
        elif has_refund_items:
            msg_type = "Satış + İade"
        else:
            msg_type = "Satış"

        msg_total = f"₺{total_amount:,.2f}".replace(",", ".")
        msg = f"{msg_type} toplamı: {msg_total}\nÖdeme: {payment_method}\nOnaylıyor musunuz?"
        
        reply = QMessageBox.question(self, "Onay", msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            self._refocus_barcode()
            return

        note = "KARISIK" if has_refund_items else None

        try:
            sale_id = record_sale(
                datetime.now().isoformat(timespec="seconds"),
                payment_method,
                total_amount,
                discount_amount=discount_amount,
                note=note,
                items=items,
            )
            
            for it in items:
                # If barcode exists, update inventory
                if it["barcode"]: 
                    delta = -float(it["quantity"])
                    update_inventory_stock(it["barcode"], delta)

        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Kayıt hatası:\n{e}")
            self._refocus_barcode()
            return

        self.sale_completed.emit()
        self.last_sale_id = sale_id
        self.last_receipt_text = self._build_receipt_text(sale_id, payment_method, items, total_amount)

        self.items_table.setRowCount(0)
        
        # Reset toggle on finalization
        self.is_refund_mode_active = False
        self.btn_iade.setChecked(False)
        self.barcode_input.setPlaceholderText("Barkodu tara veya yaz...")

        self._recalculate_total()

        QMessageBox.information(self, "İşlem Tamam", f"Fiş No: {sale_id}\nTutar: {msg_total}")
        self._refocus_barcode()

    # ------------- MISC BUTTONS -------------

    def show_last_receipt(self) -> None:
        if not self.last_receipt_text:
            QMessageBox.information(self, "Yazdır", "Fiş yok.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Son Fiş")
        layout = QVBoxLayout(dlg)
        txt = QPlainTextEdit()
        txt.setReadOnly(True)
        txt.setPlainText(self.last_receipt_text)
        txt.setStyleSheet("font-family: monospace; font-size: 11px;")
        layout.addWidget(txt)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(dlg.accept)
        layout.addWidget(buttons)
        dlg.resize(360, 480)
        dlg.exec()
        self._refocus_barcode()

    def handle_discount_clicked(self) -> None:
        if self.items_table.rowCount() == 0: return
        
        # Check current total
        current_total = self._compute_subtotal()
        if current_total <= 0:
             QMessageBox.information(self, "Uyarı", "Toplam tutar pozitif olmalı.")
             return

        val, ok = QInputDialog.getDouble(self, "İndirim", "İndirim Tutarı:", value=0.0, min=0.0, max=current_total, decimals=2)
        if ok and val > 0:
            # ADD A NEW ROW FOR DISCOUNT
            row = self.items_table.rowCount()
            self.items_table.insertRow(row)

            # Columns: Barcode, Name, Qty, UnitPrice, VAT, Total
            self._set_cell(row, 0, "") # No barcode
            self._set_cell(row, 1, "İNDİRİM")
            self._set_cell(row, 2, "1")
            self._set_cell(row, 3, f"-{val:.2f}") # Negative unit price
            self._set_cell(row, 4, "0")
            self._set_cell(row, 5, f"-{val:.2f}") # Negative total

            # Make red
            for c in range(6):
                if self.items_table.item(row, c):
                    self.items_table.item(row, c).setForeground(Qt.GlobalColor.red)
                    font = self.items_table.item(row, c).font()
                    font.setBold(True)
                    self.items_table.item(row, c).setFont(font)

            self._recalculate_total()
        self._refocus_barcode()

    def handle_refund_clicked(self) -> None:
        self.is_refund_mode_active = self.btn_iade.isChecked()
        if self.is_refund_mode_active:
            self.barcode_input.setPlaceholderText("İADE Modu Aktif... (Kapatmak için butona bas)")
        else:
            self.barcode_input.setPlaceholderText("Barkodu tara veya yaz...")
        
        self._refocus_barcode()

    def handle_item_delete_clicked(self) -> None:
        selected_rows = self.items_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "Uyarı", "Lütfen silmek istediğiniz ürünü tablodan seçiniz.")
            self._refocus_barcode()
            return
        
        row_index = selected_rows[0].row()
        item_name = self._cell_text(row_index, 1)
        barcode = self._cell_text(row_index, 0)
        qty = _to_float(self._cell_text(row_index, 2))

        reply = QMessageBox.question(
            self, 
            "Silme Onayı", 
            f"'{item_name}' satırdan silinsin mi?\n(İPTAL raporuna işlenir)", 
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            if barcode:
                log_cancellation(barcode, item_name, qty, reason="Satır Silme")
            
            self.items_table.removeRow(row_index)
            self._recalculate_total()
        
        self._refocus_barcode()

    def handle_cancel_all_clicked(self) -> None:
        if self.items_table.rowCount() == 0: return
        
        if QMessageBox.question(self, "İptal", "Tüm sepet iptal edilecek?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            
            for r in range(self.items_table.rowCount()):
                bc = self._cell_text(r, 0)
                nm = self._cell_text(r, 1)
                q = _to_float(self._cell_text(r, 2))
                if bc: 
                    log_cancellation(bc, nm, q, reason="Tüm Sepet İptal")

            self.items_table.setRowCount(0)
            
            # Reset Refund mode on Cancel All as well
            self.is_refund_mode_active = False
            self.btn_iade.setChecked(False)
            self.barcode_input.setPlaceholderText("Barkodu tara veya yaz...")
            
            self._recalculate_total()
            
        self._refocus_barcode()