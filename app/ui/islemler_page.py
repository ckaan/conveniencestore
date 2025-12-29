# app/ui/islemler_page.py

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QFormLayout,
    QFrame, QLabel, QLineEdit, QComboBox,
    QDateTimeEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QRadioButton, QButtonGroup, QAbstractItemView,
    QPushButton, QStackedWidget
)
from PyQt6.QtCore import Qt, QDateTime, QTime, QDate

# --- RAPOR MODÜLLERİ ---
# CHANGE THESE: Use the full absolute path
from ui.reports.gunlukkasa import GunlukKasaReport
from ui.reports.iadeurun import IadeUrunReport
from ui.reports.saatliksatis import SaatlikSatisReport
from ui.reports.encoksatan import EnCokSatilanlarReport
from ui.reports.minimumitem import MinimumStokReport
from ui.reports.ayliksatis import AylikSatisReport

class Islemler(QWidget):
    """
    Rapor / İşlemler ekranı - Koyu Tema ve Ayrı Saat Filtresi ile.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setObjectName("IslemlerRoot")
        self._setup_style()

        # ---------- RAPOR CONFIGURASYONU ----------
        self.report_map = {
            "Aylık Satış Raporu": AylikSatisReport(),
            "En Çok Satılanlar": EnCokSatilanlarReport(),
            "Günlük Kasa Raporu": GunlukKasaReport(),
            "İade Gelen Ürünler": IadeUrunReport(),
            "Saatlik Satış ve Tahsilat Raporu": SaatlikSatisReport(),
            "Minimum Seviyenin Altına Düşen Stoklar": MinimumStokReport(),
        }

        # ========== ANA DÜZEN (Layout) ==========
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        # =========================================
        # SOL PANEL: MENÜ LİSTESİ
        # =========================================
        left_panel = QFrame()
        left_panel.setObjectName("LeftPanel")
        left_panel.setMinimumWidth(260)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(8, 8, 8, 8)

        list_title = QLabel("Raporlar")
        list_title.setObjectName("ListTitle")
        left_layout.addWidget(list_title)

        self.nav_table = QTableWidget(0, 1)
        self.nav_table.setHorizontalHeaderLabels(["Rapor Adı"])
        self.nav_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.nav_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.nav_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.nav_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        left_layout.addWidget(self.nav_table)

        self.status_label = QLabel("0 rapor")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        left_layout.addWidget(self.status_label)
        main_layout.addWidget(left_panel)

        # =========================================
        # SAĞ PANEL: FİLTRELER VE RAPOR (STACK)
        # =========================================
        right_panel = QFrame()
        right_panel.setObjectName("RightPanel")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(16, 16, 16, 16)

        filter_title = QLabel("Rapor Parametreleri")
        filter_title.setObjectName("FilterTitle")
        right_layout.addWidget(filter_title)

        self.lbl_selected_report = QLabel("Seçili Rapor: -")
        self.lbl_selected_report.setObjectName("SelectedReportLabel")
        right_layout.addWidget(self.lbl_selected_report)

        # --- Filtre Formu ---
        self.form_container = QWidget()
        self.form_layout = QFormLayout(self.form_container)
        self.form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        # 1. Başlangıç Tarihi (Saat Gösterimi Kaldırıldı)
        self.dt_start = QDateTimeEdit()
        self.dt_start.setCalendarPopup(True)
        self.dt_start.setDisplayFormat("dd.MM.yyyy")
        self.dt_start.setDate(QDate.currentDate())
        self.form_layout.addRow("Başlangıç Tarihi:", self.dt_start)

        # 2. Bitiş Tarihi (Saat Gösterimi Kaldırıldı)
        self.dt_end = QDateTimeEdit()
        self.dt_end.setCalendarPopup(True)
        self.dt_end.setDisplayFormat("dd.MM.yyyy")
        self.dt_end.setDate(QDate.currentDate())
        self.form_layout.addRow("Bitiş Tarihi:", self.dt_end)

        # 3. SAAT FİLTRESİ (Ayrı Metin Kutusu)
        self.edit_hour_filter = QLineEdit()
        self.edit_hour_filter.setPlaceholderText("Örn: 09:00 - 18:00")
        self.edit_hour_filter.setText("00:00 - 23:59")
        self.form_layout.addRow("Saat Aralığı:", self.edit_hour_filter)

        # Yenile Butonu
        self.btn_refresh = QPushButton("Raporu Getir")
        self.btn_refresh.setMinimumHeight(35)
        self.btn_refresh.setStyleSheet("background-color: #2980b9; color: white; font-weight: bold;")
        self.btn_refresh.clicked.connect(self._refresh_active_report)
        self.form_layout.addRow("", self.btn_refresh)

        right_layout.addWidget(self.form_container)
        right_layout.addSpacing(10)

        # --- QStackedWidget ---
        self.results_stack = QStackedWidget()
        self.ordered_report_names = sorted(self.report_map.keys())
        
        self.nav_table.setRowCount(0)
        for name in self.ordered_report_names:
            widget = self.report_map[name]
            self.results_stack.addWidget(widget)
            row = self.nav_table.rowCount()
            self.nav_table.insertRow(row)
            self.nav_table.setItem(row, 0, QTableWidgetItem(name))

        self.status_label.setText(f"{len(self.ordered_report_names)} rapor")
        right_layout.addWidget(self.results_stack, 1)

        right_layout.addStretch()
        main_layout.addWidget(right_panel, 1)

        # Sinyaller
        self.nav_table.cellClicked.connect(self._on_report_selected)

        if self.nav_table.rowCount() > 0:
            self.nav_table.selectRow(0)
            self._on_report_selected(0, 0)

    def _setup_style(self):
        self.setStyleSheet("""
            /* Root background and default text color */
            QWidget#IslemlerRoot {
                background-color: #1f2529;
                color: #ecf0f1;
                font-size: 13px;
            }

            /* Left Menu Panel */
            QFrame#LeftPanel {
                background-color: #222930;
                border-right: 1px solid #111111;
            }

            /* Right Content Panel */
            QFrame#RightPanel {
                background-color: #1f2529;
            }

            /* All Labels */
            QLabel {
                color: #ecf0f1;
            }

            /* Section Titles */
            QLabel#ListTitle, QLabel#FilterTitle {
                font-size: 18px;
                font-weight: bold;
                color: #ecf0f1;
            }

            /* The Yellow Highlighted Selected Report Label */
            QLabel#SelectedReportLabel {
                font-size: 16px;
                font-weight: bold;
                color: #f1c40f;
            }

            /* Dark themed Inputs (Date, Text, Combo) */
            QLineEdit, QComboBox, QDateTimeEdit {
                background-color: #2c3e50;
                color: #ffffff;
                border: 1px solid #34495e;
                padding: 4px;
                border-radius: 2px;
            }

            /* Table Styles (Navigation Table & Report Tables) */
            QTableWidget {
                background-color: #2c3e50;
                alternate-background-color: #34495e;
                color: #ecf0f1;
                gridline-color: #1f2529;
                border: 1px solid #111111;
            }

            /* Table Headers (The Teal color) */
            QHeaderView::section {
                background-color: #1f6c8e;
                color: #ffffff;
                padding: 4px;
                font-weight: bold;
                border: 1px solid #1a5276;
            }

            /* Selected row in the navigation table */
            QTableWidget::item:selected {
                background-color: #2980b9;
                color: white;
            }

            /* Primary Action Button (Blue) */
            QPushButton {
                background-color: #2980b9;
                color: white;
                font-weight: bold;
                border: none;
                border-radius: 4px;
                padding: 5px;
            }

            QPushButton:hover {
                background-color: #3498db;
            }
        """)

    def _on_report_selected(self, row, col):
        if row < 0: return
        item = self.nav_table.item(row, 0)
        report_name = item.text()
        
        # This triggers the Yellow color defined in CSS #SelectedReportLabel
        self.lbl_selected_report.setText(f"Seçili Rapor: {report_name}")
        self.results_stack.setCurrentIndex(row)

        # Logic to hide/show fields
        is_monthly = (report_name == "Aylık Satış Raporu")
        
        self.lbl_cari.setVisible(not is_monthly)
        self.edit_cari.setVisible(not is_monthly)
        self.lbl_lokasyon.setVisible(not is_monthly)
        self.combo_lokasyon.setVisible(not is_monthly)
        
        self.lbl_hours.setVisible(is_monthly)
        self.edit_hours.setVisible(is_monthly)

        # Formatting date displays
        if is_monthly:
            self.dt_start.setDisplayFormat("MM.yyyy")
            self.dt_end.setDisplayFormat("MM.yyyy")
        else:
            self.dt_start.setDisplayFormat("dd.MM.yyyy HH:mm")
            self.dt_end.setDisplayFormat("dd.MM.yyyy HH:mm")
        
        self._refresh_active_report()

    def _on_report_selected(self, row, col):
        if row < 0: return
        item = self.nav_table.item(row, 0)
        report_name = item.text()
        self.lbl_selected_report.setText(f"Seçili Rapor: {report_name}")
        self.results_stack.setCurrentIndex(row)

        if report_name == "Aylık Satış Raporu":
            self.dt_start.setDisplayFormat("MM.yyyy")
            self.dt_end.setDisplayFormat("MM.yyyy")
            self.edit_hour_filter.setEnabled(False)
        else:
            self.dt_start.setDisplayFormat("dd.MM.yyyy")
            self.dt_end.setDisplayFormat("dd.MM.yyyy")
            self.edit_hour_filter.setEnabled(True)
        
        self._refresh_active_report()

    def _refresh_active_report(self):
        current_widget = self.results_stack.currentWidget()
        if hasattr(current_widget, "refresh"):
            # Raporun refresh metoduna tarihleri gönderiyoruz
            current_widget.refresh(
                self.dt_start.dateTime(),
                self.dt_end.dateTime()
            )

    def refresh_daily_cash_report(self):
        current_idx = self.results_stack.currentIndex()
        if current_idx >= 0:
            current_name = self.ordered_report_names[current_idx]
            if current_name == "Günlük Kasa Raporu":
                self._refresh_active_report()