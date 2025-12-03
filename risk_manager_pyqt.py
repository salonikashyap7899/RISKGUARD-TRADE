"""
Risk Manager - PyQt5 single-file application with Advanced Candlestick Chart
PROFESSIONAL DARK THEME APPLIED via Qt Style Sheets (QSS).

Features implemented:
- Enforces 1% risk per trade (configurable account balance / UNUTILISED CAPITAL)
- SL Method toggle includes: SL Points and SL % Movement.
- CALCULATES position size (units/lot) using new formulas (SL Points + 20, SL% + 0.2%).
- SUGGESTS leverage based on position notional / account balance (rounded to 0.5)
- DISPLAYS Max Leverage (100 / SL%) for SL % Movement mode.
- Supports setting Take Profit (TP) levels (TP 1 Price, TP 1 % Position, TP 2 Price).
- Simplified UI with concise labels and required toggles (Symbol, SL Method, Side, Order Type).
- Blocks execution if Position/Lot Size or Leverage exceeds suggested 1% risk limits.
- Daily limits: max 4 trades per day overall, max 2 trades per symbol per day
- Persists trade history and daily stats in a local JSON file (trades.json)
- INTEGRATED: Matplotlib/mplfinance Candlestick Chart with dynamically updating symbols.

Requirements:
- Python 3.8+
- PyQt5: pip install PyQt5
- Matplotlib, NumPy, Pandas, mplfinance: pip install matplotlib numpy pandas mplfinance

Run:
python risk_manager_pyqt.py
"""

import sys
import json
import os
from datetime import datetime
from math import ceil
import numpy as np 
import pandas as pd 

# Matplotlib/Mplfinance Imports
import mplfinance as mpf
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QComboBox, QDoubleSpinBox,
    QPushButton, QGridLayout, QMessageBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QHBoxLayout, QGroupBox, QFileDialog, QHeaderView, QSplitter
)

DATA_FILE = "trades.json"
DAILY_MAX_TRADES = 4
DAILY_MAX_PER_SYMBOL = 2
RISK_PERCENT = 1.0  # fixed 1%

# List of symbols to simulate fetching from a broker API
BROKER_SYMBOLS = ["BTCUSD", "ETHUSD", "SOLUSD", "XAUUSD", "EURUSD"]


# --- ENHANCED DARK THEME QSS STYLE SHEET ---
QSS_STYLE = """
/* General Application and Window Styles */
QWidget {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a1a1a, stop:1 #2d2d2d);
    color: #e0e0e0;
    font-size: 14px;
    font-family: 'Segoe UI', Arial, sans-serif;
    border: none;
}

/* Group Box Styling */
QGroupBox {
    border: 2px solid qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00aaff, stop:1 #007acc);
    margin-top: 25px;
    padding: 15px;
    border-radius: 8px;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #252525, stop:1 #1e1e1e);
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 5px 10px;
    color: #00aaff;
    font-weight: bold;
    font-size: 18px;
    background-color: #1e1e1e;
    border-radius: 4px;
    margin-left: 5px;
}

/* Input Fields (QLineEdit, QDoubleSpinBox, QComboBox) */
QLineEdit, QDoubleSpinBox, QComboBox {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3a3a3a, stop:1 #2b2b2b);
    border: 1px solid #555555;
    padding: 8px;
    border-radius: 5px;
    selection-background-color: #00aaff;
    color: #ffffff;
    font-weight: 500;
}

QLineEdit:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 2px solid #00aaff;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #404040, stop:1 #333333);
}

QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    border: 1px solid #555555;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4a4a4a, stop:1 #3c3c3c);
    width: 18px;
    border-radius: 3px;
}

QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #555555, stop:1 #474747);
}

QComboBox::drop-down {
    border: none;
    background: #555555;
    width: 20px;
}

QComboBox::down-arrow {
    image: url(down_arrow.png); /* Placeholder; in real app, use an icon */
    width: 12px;
    height: 12px;
}

/* Push Button Styling (Default) */
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4a4a4a, stop:1 #3a3a3a);
    border: 1px solid #666666;
    padding: 10px 15px;
    border-radius: 6px;
    color: #ffffff;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #555555, stop:1 #454545);
    border: 1px solid #777777;
}

QPushButton:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #333333, stop:1 #2a2a2a);
    border: 1px solid #888888;
}

/* Primary Execution Button */
QPushButton#ExecuteButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #00aaff, stop:1 #0088cc);
    font-weight: bold;
    font-size: 16px;
    padding: 12px 20px;
    border: 2px solid #00aaff;
}

QPushButton#ExecuteButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #0099ee, stop:1 #0077bb);
}

QPushButton#ExecuteButton:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #007acc, stop:1 #0066aa);
}

/* Warning/Reset Button */
QPushButton#ResetButton {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ff6347, stop:1 #e65239);
    border: 2px solid #ff6347;
}

QPushButton#ResetButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e65239, stop:1 #d4412e);
}

QPushButton#ResetButton:pressed {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #cc3d2a, stop:1 #b83324);
}

/* Table Widget Styling */
QTableWidget {
    gridline-color: #555555;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #252525, stop:1 #1e1e1e);
    border: 2px solid #555555;
    border-radius: 6px;
    alternate-background-color: #2a2a2a;
}

QHeaderView::section {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #3a3a3a, stop:1 #2b2b2b);
    color: #ffffff;
    padding: 8px;
    border: 1px solid #555555;
    font-weight: bold;
    font-size: 13px;
    text-align: center;
}

QTableWidget::item {
    padding: 8px;
    border-bottom: 1px solid #444444;
}

QTableWidget::item:selected {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #00aaff, stop:1 #0088cc);
    color: #1e1e1e;
    font-weight: bold;
}

/* Info Label */
QLabel#InfoLabel {
    border: 2px solid qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4a4a4a, stop:1 #666666);
    padding: 12px;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2b2b2b, stop:1 #1e1e1e);
    border-radius: 6px;
    margin-top: 15px;
    color: #e0e0e0;
    font-size: 13px;
    line-height: 1.4;
}

/* Footer Label */
QLabel#footer {
    color: #888888;
    font-size: 12px;
    font-style: italic;
    margin-top: 10px;
}

/* QLabel for headers and general */
QLabel {
    color: #cccccc;
}

QLabel#HeaderLabel {
    color: #00aaff;
    font-size: 28px;
    font-weight: bold;
    text-align: center;
    margin-bottom: 10px;
    text-shadow: 1px 1px 2px #000000;
}
"""
# ----------------------------------------


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"trades": [], "stats": {}}
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except Exception:
        # Handle corrupted file by returning initial structure
        return {"trades": [], "stats": {}}


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


# --- Matplotlib Candlestick Widget Class (Modified to accept symbol) ---
class MatplotlibWidget(QWidget):
    def __init__(self, initial_symbol="BTCUSD", parent=None):
        super(MatplotlibWidget, self).__init__(parent)
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        
        self.fig = None
        self.canvas = None
        
        # Plot the chart for the initial symbol
        self.plot_chart(initial_symbol)

    def generate_simulated_data(self, symbol):
        """Generates synthetic OHLCV data that looks like a crypto chart, varied by symbol."""
        # Use a deterministic seed based on the symbol for consistent, but different, data
        np.random.seed(sum(ord(c) for c in symbol)) 
        dates = pd.date_range(start='2025-01-01', periods=80, freq='H') 
        
        # Base price logic: High-priced symbols vs low-priced symbols
        if 'BTC' in symbol:
            base_price = 27000.00
            volatility = 50.0 
        elif 'ETH' in symbol:
            base_price = 1800.00
            volatility = 15.0
        elif 'SOL' in symbol:
            base_price = 35.00
            volatility = 1.5
        elif 'XAU' in symbol: # Gold/Metals
            base_price = 1900.00
            volatility = 2.0
        elif 'EUR' in symbol: # Forex
            base_price = 1.0800 
            volatility = 0.0005 
        else: # Default 
            base_price = 1.0000 
            volatility = 0.0005 

        price_changes = np.random.randn(80).cumsum() * 0.1
        prices = base_price + price_changes * volatility * 10 
        
        df = pd.DataFrame(index=dates)
        df['Close'] = prices
        df['Open'] = df['Close'].shift(1).fillna(base_price) 
        
        # Add random noise for high/lows relative to price level
        high_noise = np.random.uniform(0.0001 * base_price, 0.001 * base_price, 80)
        low_noise = np.random.uniform(0.0001 * base_price, 0.001 * base_price, 80)
        
        df['High'] = df[['Open', 'Close']].max(axis=1) + high_noise
        df['Low'] = df[['Open', 'Close']].min(axis=1) - low_noise
        df['Volume'] = np.random.randint(5000, 15000, 80)
        
        return df[['Open', 'High', 'Low', 'Close', 'Volume']]

    def plot_chart(self, symbol):
        """Generates data and plots candlestick chart using mplfinance."""
        
        data = self.generate_simulated_data(symbol)
        
        if self.canvas:
            self.layout.removeWidget(self.canvas)
            self.canvas.deleteLater()
            del self.fig 
            
        data['MA20'] = data['Close'].rolling(window=20).mean()
        
        mc = mpf.make_marketcolors(up='g', down='r', wick='w', edge='w', volume={'up':'g','down':'r'}, ohlc='i')
        s = mpf.make_mpf_style(
            base_mpf_style='binance', marketcolors=mc, rc={'figure.facecolor':'#1e1e1e'}, 
            gridcolor='#555555', y_on_right=True
        )

        self.fig, self.axlist = mpf.plot(
            data, type='candle', style=s, volume=True, mav=(20), 
            addplot=[mpf.make_addplot(data['MA20'], color='#f2a365')], 
            title=f'{symbol} Candlestick Chart (Simulated)', # Dynamic Title
            show_nontrading=True, returnfig=True, figratio=(12, 8)
        )
        
        for ax in self.axlist:
            ax.set_facecolor('#1e1e1e')
            ax.tick_params(colors='#cccccc')
            ax.title.set_color('#00aaff')

        self.canvas = FigureCanvas(self.fig)
        self.layout.addWidget(self.canvas)
        self.fig.tight_layout()
        self.canvas.draw()
        
# ----------------------------------------


class RiskManagerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Risk Manager")
        self.resize(1400, 800) 
        self.setMinimumSize(1200, 700)
        
        self.data = load_data()
        self.today = datetime.utcnow().date().isoformat()

        if "stats" not in self.data:
            self.data["stats"] = {}
        if self.today not in self.data["stats"]:
            self.data["stats"][self.today] = {"total": 0, "by_symbol": {}}

        self.unutilised_capital = 0.0

        self.init_ui()
        self.recalculate()
        self.refresh_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Simplified Header
        header = QLabel("RISK MANAGER")
        header.setObjectName("HeaderLabel")
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        splitter = QSplitter(Qt.Horizontal)

        # ------------------- TRADE PARAMETERS (Left Group) -------------------
        form_group = QGroupBox("TRADE PARAMETERS")
        form_group.setObjectName("FormGroup")
        form_layout = QGridLayout()
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(15, 30, 15, 15)

        # --- Row 0: Balance & Symbol ---
        form_layout.addWidget(QLabel("Balance:"), 0, 0)
        self.balance_input = QDoubleSpinBox()
        self.balance_input.setRange(1, 10_000_000_000)
        self.balance_input.setValue(10000.00)
        self.balance_input.setDecimals(2)
        self.balance_input.setToolTip("Total capital. Assumed fully unutilised for risk calculation.")
        self.balance_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.balance_input, 0, 1)

        form_layout.addWidget(QLabel("Symbol:"), 0, 2)
        self.symbol_input = QComboBox()
        self.symbol_input.addItems(BROKER_SYMBOLS)
        self.symbol_input.setToolTip("Select the trading symbol (simulated broker feed).")
        # Connect to both recalculate (for risk) and chart update
        self.symbol_input.currentIndexChanged.connect(self.recalculate)
        self.symbol_input.currentIndexChanged.connect(self.update_chart_display) # <-- CHART UPDATE CONNECTION
        form_layout.addWidget(self.symbol_input, 0, 3)

        # --- Row 1: Side & Order Type ---
        form_layout.addWidget(QLabel("Side:"), 1, 0)
        self.side_input = QComboBox()
        self.side_input.addItems(["LONG", "SHORT"])
        self.side_input.setToolTip("Trade direction.")
        self.side_input.currentIndexChanged.connect(self.recalculate)
        form_layout.addWidget(self.side_input, 1, 1)

        form_layout.addWidget(QLabel("Order Type:"), 1, 2)
        self.order_type_input = QComboBox()
        self.order_type_input.addItems(["MARKET", "LIMIT"])
        self.order_type_input.setToolTip("Select order type.")
        form_layout.addWidget(self.order_type_input, 1, 3)

        # --- Row 2: Entry Price & SL Method ---
        form_layout.addWidget(QLabel("Entry Price:"), 2, 0)
        self.entry_input = QDoubleSpinBox()
        self.entry_input.setRange(0.0000001, 1_000_000_000)
        self.entry_input.setValue(27050.00) 
        self.entry_input.setDecimals(8)
        self.entry_input.setToolTip("Entry price for the trade.")
        self.entry_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.entry_input, 2, 1)

        form_layout.addWidget(QLabel("SL Method:"), 2, 2)
        self.sl_method_input = QComboBox()
        self.sl_method_input.addItems(["SL Points", "SL % Movement"]) 
        self.sl_method_input.setToolTip("Choose Stop Loss calculation method.")
        self.sl_method_input.currentIndexChanged.connect(self.recalculate)
        form_layout.addWidget(self.sl_method_input, 2, 3)

        # --- Row 3: Stop Loss Input & Max Leverage ---
        self.sl_label_dynamic = QLabel("Stop Loss (Points):") 
        form_layout.addWidget(self.sl_label_dynamic, 3, 0)
        self.sl_input = QDoubleSpinBox()
        self.sl_input.setRange(0.0000001, 1_000_000_000)
        self.sl_input.setValue(100.0)
        self.sl_input.setDecimals(4)
        self.sl_input.setToolTip("Enter the Stop Loss value (Points or %).")
        self.sl_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.sl_input, 3, 1)

        form_layout.addWidget(QLabel("Max Leverage:"), 3, 2)
        self.max_leverage_info = QLineEdit()
        self.max_leverage_info.setReadOnly(True)
        self.max_leverage_info.setStyleSheet("color: #ffcc00; font-weight: bold;")
        self.max_leverage_info.setToolTip("100 / (SL % movement). Only for SL % Mode.")
        form_layout.addWidget(self.max_leverage_info, 3, 3)
        
        # --- Row 4: TP 1 Price & TP 1 % Position ---
        form_layout.addWidget(QLabel("TP 1 Price:"), 4, 0)
        self.tp1_price = QDoubleSpinBox()
        self.tp1_price.setRange(0, 1_000_000_000)
        self.tp1_price.setValue(0.0)
        self.tp1_price.setDecimals(8)
        form_layout.addWidget(self.tp1_price, 4, 1)

        form_layout.addWidget(QLabel("TP 1 % of Position:"), 4, 2)
        self.tp1_percent = QDoubleSpinBox()
        self.tp1_percent.setRange(0, 100)
        self.tp1_percent.setValue(0.0)
        self.tp1_percent.setDecimals(1)
        form_layout.addWidget(self.tp1_percent, 4, 3)

        # --- Row 5: TP 2 Price ---
        form_layout.addWidget(QLabel("TP 2 Price (Full Exit):"), 5, 0)
        self.tp2_price = QDoubleSpinBox()
        self.tp2_price.setRange(0, 1_000_000_000)
        self.tp2_price.setValue(0.0)
        self.tp2_price.setDecimals(8)
        form_layout.addWidget(self.tp2_price, 5, 1)
        
        # --- Row 6: Suggested Outputs ---
        form_layout.addWidget(QLabel("Suggested Lot:"), 6, 0)
        self.suggested_units = QLineEdit()
        self.suggested_units.setReadOnly(True)
        self.suggested_units.setStyleSheet("color: #7aff00; font-weight: bold;")
        form_layout.addWidget(self.suggested_units, 6, 1)
        
        form_layout.addWidget(QLabel("Suggested Leverage:"), 6, 2)
        self.suggested_leverage = QLineEdit()
        self.suggested_leverage.setReadOnly(True)
        self.suggested_leverage.setStyleSheet("color: #7aff00; font-weight: bold;")
        form_layout.addWidget(self.suggested_leverage, 6, 3)


        # --- Row 7: Override Inputs (Simplified Labels) ---
        form_layout.addWidget(QLabel("Position/Lot Size:"), 7, 0)
        self.units_override = QDoubleSpinBox()
        self.units_override.setRange(0, 1_000_000_000)
        self.units_override.setValue(0.0)
        self.units_override.setDecimals(4)
        self.units_override.setToolTip("Enter desired lot size. 0 means use suggested value.")
        self.units_override.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.units_override, 7, 1)

        form_layout.addWidget(QLabel("Leverage:"), 7, 2)
        self.leverage_override = QDoubleSpinBox()
        self.leverage_override.setRange(0, 100)
        self.leverage_override.setValue(0.0)
        self.leverage_override.setDecimals(1)
        self.leverage_override.setToolTip("Enter desired leverage. 0 means use suggested value.")
        self.leverage_override.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.leverage_override, 7, 3)

        # --- Row 8: Execution Button ---
        self.execute_button = QPushButton("PLACE ORDER")
        self.execute_button.setObjectName("ExecuteButton")
        self.execute_button.clicked.connect(self.execute_trade)
        form_layout.addWidget(self.execute_button, 8, 0, 1, 4) 

        form_group.setLayout(form_layout)

        # ------------------- Stats and Info Group -------------------
        info_group = QGroupBox("DAILY LIMITS & RISK SUMMARY")
        info_layout = QVBoxLayout()
        info_layout.setContentsMargins(15, 30, 15, 15)

        self.info_label = QLabel()
        self.info_label.setObjectName("InfoLabel")
        self.info_label.setWordWrap(True)
        info_layout.addWidget(self.info_label)

        reset_layout = QHBoxLayout()
        self.reset_button = QPushButton("RESET DAILY STATS")
        self.reset_button.setObjectName("ResetButton")
        self.reset_button.clicked.connect(self.reset_daily_stats)
        reset_layout.addWidget(self.reset_button)
        info_layout.addLayout(reset_layout)

        info_group.setLayout(info_layout)

        # Group both forms into a vertical container
        input_container = QWidget()
        input_vbox = QVBoxLayout()
        input_vbox.addWidget(form_group)
        input_vbox.addWidget(info_group)
        input_vbox.addStretch(1) 
        input_container.setLayout(input_vbox)

        # ------------------- Chart and History (Right side) -------------------
        right_widget = QWidget()
        right_vbox = QVBoxLayout()
        right_vbox.setSpacing(10)

        # Chart Group: Chart initialization uses the currently selected symbol
        chart_group = QGroupBox("CHART")
        chart_layout = QVBoxLayout()
        # Initialize the chart with the current symbol
        self.chart_widget = MatplotlibWidget(self.symbol_input.currentText()) 
        chart_layout.addWidget(self.chart_widget)
        chart_group.setLayout(chart_layout)
        right_vbox.addWidget(chart_group, 2) 

        # Trade History Table
        history_group = QGroupBox("TODAY'S TRADE LOG")
        history_layout = QVBoxLayout()
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(8)
        self.history_table.setHorizontalHeaderLabels(
            ["Time", "Symbol", "Side", "Entry", "SL", "Units", "Leverage", "Risk ($)"]
        )
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.setAlternatingRowColors(True)
        history_layout.addWidget(self.history_table)
        history_group.setLayout(history_layout)
        right_vbox.addWidget(history_group, 1) 

        right_widget.setLayout(right_vbox)

        # Add the input container and right widget to the splitter
        splitter.addWidget(input_container)
        splitter.addWidget(right_widget)

        splitter.setSizes([450, 950])

        main_layout.addWidget(splitter)

        # Footer
        footer = QLabel(f"Risk Manager v1.0 | Risk: {RISK_PERCENT:.1f}% per trade | Data: {DATA_FILE}")
        footer.setObjectName("footer")
        footer.setAlignment(Qt.AlignRight)
        main_layout.addWidget(footer)

        self.setLayout(main_layout)

    # --- New Method to Update Chart ---
    def update_chart_display(self):
        """Calls the chart widget to update the plot based on the selected symbol."""
        selected_symbol = self.symbol_input.currentText()
        self.chart_widget.plot_chart(selected_symbol)
        
    # --- CORE LOGIC METHODS ---

    def recalculate(self):
        """Calculates suggested position size and leverage based on 1% risk and selected SL method."""
        try:
            # --- 0. Initial Setup ---
            balance = self.balance_input.value()
            entry = self.entry_input.value()
            sl_input_value = self.sl_input.value()
            side = self.side_input.currentText()
            symbol = self.symbol_input.currentText().upper()
            sl_mode = self.sl_method_input.currentText() 

            self.unutilised_capital = balance
            risk_amount = self.unutilised_capital * (RISK_PERCENT / 100.0)

            # Reset dynamic labels/fields
            self.max_leverage_info.setText("N/A")
            sl_distance = 0.0
            
            # --- 1. Dynamic UI Update and Stop Loss Distance Calculation ---
            if sl_mode == "SL Points":
                self.sl_label_dynamic.setText("Stop Loss (Points):")
                self.sl_input.setDecimals(4) 
                self.sl_input.setValue(max(0.0001, self.sl_input.value())) 
                
                # Formula: (Sl points + 20 points)
                sl_distance = sl_input_value + 20.0 
                
            elif sl_mode == "SL % Movement":
                self.sl_label_dynamic.setText("Stop Loss (% Movement):")
                self.sl_input.setDecimals(2)
                self.sl_input.setValue(max(0.01, self.sl_input.value())) 
                
                # Formula: (Sl% movement + 0.2%)
                sl_percent_total = sl_input_value + 0.2
                
                # Max Leverage Feature 
                if sl_input_value > 0:
                    max_leverage = 100.0 / sl_input_value
                    self.max_leverage_info.setText(f"{max_leverage:.1f}x")
                
                # SL distance (in currency terms)
                sl_distance = (sl_percent_total / 100.0) * entry


            if sl_distance <= 0:
                self.suggested_units.setText("SL Error")
                self.suggested_leverage.setText("N/A")
                self.execute_button.setEnabled(False)
                self.info_label.setText(
                    f"<b style='color:#ff6347;'>RISK CALCULATION ERROR:</b> "
                    f"Stop Loss input is invalid or too small."
                )
                return

            # --- 2. Calculate Suggested Units (Position Size / Lot Size) ---
            suggested_units_val = risk_amount / sl_distance
            self.suggested_units.setText(f"{suggested_units_val:,.4f}")

            # --- 3. Calculate Suggested Leverage ---
            position_notional = suggested_units_val * entry
            suggested_leverage_val = position_notional / balance
            
            # Round leverage up to the nearest 0.5
            rounded_leverage = ceil(suggested_leverage_val * 2) / 2.0
            
            self.suggested_leverage.setText(f"{rounded_leverage:.1f}x")
            
            # --- 4. Check Overrides and Limits ---
            units_override_val = self.units_override.value()
            leverage_override_val = self.leverage_override.value()

            # Units/Leverage to use for validation/summary (use override if > 0)
            units_to_use = units_override_val if units_override_val > 0 else suggested_units_val
            leverage_to_use = leverage_override_val if leverage_override_val > 0 else rounded_leverage
            
            is_valid = True
            msg = ""
            limit_msg = ""
            
            # Override Check (only block if override *exceeds* suggested)
            if units_override_val > suggested_units_val * 1.0001: 
                is_valid = False
                msg = f"Position/Lot Size ({units_override_val:,.4f}) **exceeds** Max Suggested ({suggested_units_val:,.4f}) set by 1% risk."
            elif leverage_override_val > rounded_leverage * 1.0001:
                is_valid = False
                msg = f"Leverage ({leverage_override_val:.1f}x) **exceeds** Max Suggested ({rounded_leverage:.1f}x) based on 1% risk."
            elif units_to_use <= 0 or leverage_to_use <= 0:
                 is_valid = False
                 msg = "Position/Lot Size and Leverage must be positive values."
            else:
                msg = (
                    f"Lot Size: {units_to_use:,.4f}, "
                    f"Leverage: {leverage_to_use:.1f}x. Max Risk: <b>${risk_amount:,.2f}</b> (1% of Unutilised Capital)."
                )
                
            # Daily Limit Check
            daily_stats = self.data["stats"].get(self.today, {"total": 0, "by_symbol": {}})
            current_trades = daily_stats["total"]
            symbol_trades = daily_stats["by_symbol"].get(symbol, 0)

            if current_trades >= DAILY_MAX_TRADES:
                is_valid = False
                limit_msg = f"DAILY LIMIT REACHED: Max {DAILY_MAX_TRADES} total trades."
            elif symbol_trades >= DAILY_MAX_PER_SYMBOL:
                is_valid = False
                limit_msg = f"SYMBOL LIMIT REACHED: Max {DAILY_MAX_PER_SYMBOL} trades for {symbol}."
            
            # Final UI Update
            if not is_valid:
                self.execute_button.setEnabled(False)
                final_msg_color = '#ff6347'
                final_msg_header = "BLOCKED"
                final_msg_content = limit_msg or msg
            else:
                self.execute_button.setEnabled(True)
                final_msg_color = '#7aff00'
                final_msg_header = "READY"
                final_msg_content = msg
            
            # Construct the Info Label text
            final_msg = (
                f"<b style='color:{final_msg_color};'>{final_msg_header}:</b> {final_msg_content}"
                f"<hr style='border: 1px solid #444444; margin: 5px 0;'>"
                f"Current Daily Trades: <b>{current_trades}/{DAILY_MAX_TRADES}</b>. "
                f"{symbol} Trades: <b>{symbol_trades}/{DAILY_MAX_PER_SYMBOL}</b>."
            )
            self.info_label.setText(final_msg)
            
        except Exception as e:
            self.suggested_units.setText("Error")
            self.suggested_leverage.setText("N/A")
            self.execute_button.setEnabled(False)
            self.info_label.setText(f"<b style='color:#ff6347;'>CALCULATION ERROR:</b> {e}")


    def execute_trade(self):
        """Simulates trade execution and logs to history."""
        
        if not self.execute_button.isEnabled():
            QMessageBox.critical(self, "Execution Blocked", "Trade cannot be executed due to risk or daily limit violations.")
            self.recalculate()
            return

        try:
            balance = self.balance_input.value()
            risk_amount = balance * (RISK_PERCENT / 100.0)
            
            try:
                suggested_units_val = float(self.suggested_units.text().replace(',', ''))
                rounded_leverage = float(self.suggested_leverage.text().replace('x', ''))
            except ValueError:
                QMessageBox.critical(self, "Execution Error", "Invalid calculated units or leverage. Cannot execute.")
                return

            # Use override values if set, otherwise use suggested values.
            units_to_use = self.units_override.value() if self.units_override.value() > 0 else suggested_units_val
            leverage_to_use = self.leverage_override.value() if self.leverage_override.value() > 0 else rounded_leverage

            trade = {
                "timestamp": datetime.now().isoformat(),
                "symbol": self.symbol_input.currentText().upper(),
                "side": self.side_input.currentText(),
                "order_type": self.order_type_input.currentText(),
                "entry_price": self.entry_input.value(),
                "stop_loss": self.sl_input.value(), 
                "sl_mode": self.sl_method_input.currentText(),
                "units": units_to_use,
                "leverage": leverage_to_use,
                "tp1_price": self.tp1_price.value(),
                "tp1_percent": self.tp1_percent.value(),
                "tp2_price": self.tp2_price.value(),
                "risk_usd": risk_amount
            }
            
            self.data["trades"].append(trade)
            
            # Update Daily Stats
            today_stats = self.data["stats"].get(self.today, {"total": 0, "by_symbol": {}})
            today_stats["total"] += 1
            symbol = trade["symbol"]
            today_stats["by_symbol"][symbol] = today_stats["by_symbol"].get(symbol, 0) + 1
            self.data["stats"][self.today] = today_stats
            
            save_data(self.data)
            self.refresh_ui()
            self.recalculate()
            
            QMessageBox.information(
                self, 
                "Order Placed", 
                f"Order for {trade['units']:,.4f} {trade['symbol']} placed at {leverage_to_use:.1f}x leverage.\n"
                f"SL Mode: {trade['sl_mode']}. Max Risk: ${trade['risk_usd']:,.2f}"
            )
            
        except Exception as e:
            QMessageBox.critical(self, "Execution Error", f"An error occurred during execution: {e}")

    def refresh_ui(self):
        """Updates the trade history table with the current data."""
        self.history_table.setRowCount(0)
        
        # Display the 20 most recent trades
        for row, trade in enumerate(reversed(self.data["trades"][-20:])):
            self.history_table.insertRow(row)
            time_str = datetime.fromisoformat(trade["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")

            self.history_table.setItem(row, 0, QTableWidgetItem(time_str))
            self.history_table.setItem(row, 1, QTableWidgetItem(trade["symbol"]))
            self.history_table.setItem(row, 2, QTableWidgetItem(trade["side"]))
            
            sl_mode = trade.get("sl_mode", "Points")
            sl_value = trade["stop_loss"]
            
            if sl_mode == "SL % Movement":
                sl_display = f"{sl_value:,.2f}%"
            else: # SL Points
                sl_display = f"{sl_value:,.2f} Pts"
                
            self.history_table.setItem(row, 3, QTableWidgetItem(f"{trade['entry_price']:,.4f}"))
            self.history_table.setItem(row, 4, QTableWidgetItem(sl_display)) 
            self.history_table.setItem(row, 5, QTableWidgetItem(f"{trade['units']:,.4f}"))
            self.history_table.setItem(row, 6, QTableWidgetItem(f"{trade['leverage']:.1f}x"))
            self.history_table.setItem(row, 7, QTableWidgetItem(f"${trade['risk_usd']:,.2f}"))
            
            # Color code based on side
            color = Qt.darkGreen if trade["side"] == "LONG" else Qt.darkRed
            for col in range(self.history_table.columnCount()):
                item = self.history_table.item(row, col)
                if item:
                    item.setForeground(color)

    def reset_daily_stats(self):
        """Resets the daily trade count."""
        reply = QMessageBox.question(
            self, 
            'Reset Daily Stats',
            "Are you sure you want to reset today's trade count and symbol limits? This will NOT delete trade history.", 
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.data["stats"][self.today] = {"total": 0, "by_symbol": {}}
            save_data(self.data)
            self.recalculate()
            QMessageBox.information(self, "Reset Complete", "Daily trade statistics have been reset.")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE)
    
    # Check for library dependencies before showing the main window
    try:
        # Check if the MatplotlibWidget can be instantiated before showing the main window
        _ = MatplotlibWidget() 
    except Exception as e:
        QMessageBox.critical(None, "Library Error", 
                             f"A required library (Matplotlib, mplfinance, Pandas, or NumPy) failed to load.\n"
                             f"Please ensure all requirements are installed: pip install PyQt5 matplotlib numpy pandas mplfinance\n"
                             f"Error: {e}")
        sys.exit(1)


    main_window = RiskManagerApp()
    main_window.show()
    sys.exit(app.exec_())