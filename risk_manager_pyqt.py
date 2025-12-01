"""
Risk Manager - PyQt5 single-file application with Advanced Candlestick Chart
PROFESSIONAL DARK THEME APPLIED via Qt Style Sheets (QSS).

Features implemented:
- Enforces 1% risk per trade (configurable account balance)
- Requires Stop Loss (SL) before executing a trade
- Calculates position size (units) based on 1% risk.
- Suggests leverage based on position notional / account balance (rounded to 0.5)
- Optional overrides for units and leverage, but blocks execution if they exceed suggested values
- Daily limits: max 4 trades per day overall, max 2 trades per symbol per day
- Persists trade history and daily stats in a local JSON file (trades.json)
- INTEGRATED: Matplotlib/mplfinance Candlestick Chart with simulated data.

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


# --- Matplotlib Candlestick Widget Class ---
class MatplotlibWidget(QWidget):
    def __init__(self, parent=None):
        super(MatplotlibWidget, self).__init__(parent)
        self.layout = QVBoxLayout()
        self.setLayout(self.layout)
        
        self.fig = None
        self.canvas = None
        
        self.data = self.generate_simulated_data() 
        self.plot_chart(self.data)

    def generate_simulated_data(self):
        """Generates synthetic OHLCV data that looks like a crypto chart."""
        dates = pd.date_range(start='2025-01-01', periods=80, freq='H') 
        
        base_price = 27000.00
        volatility = 50.0 
        price_changes = np.random.randn(80).cumsum() * 0.1
        prices = base_price + price_changes * volatility * 10 
        
        df = pd.DataFrame(index=dates)
        df['Close'] = prices
        df['Open'] = df['Close'].shift(1).fillna(base_price) 
        df['High'] = df[['Open', 'Close']].max(axis=1) + np.random.uniform(5, 20, 80)
        df['Low'] = df[['Open', 'Close']].min(axis=1) - np.random.uniform(5, 20, 80)
        df['Volume'] = np.random.randint(5000, 15000, 80)
        
        return df[['Open', 'High', 'Low', 'Close', 'Volume']]

    def plot_chart(self, data):
        """Plots candlestick chart using mplfinance."""
        
        if self.canvas:
            self.layout.removeWidget(self.canvas)
            self.canvas.deleteLater()
            del self.fig 
            
        data['MA20'] = data['Close'].rolling(window=20).mean()
        
        # Use mplfinance to create the figure and axes with dark theme matching
        mc = mpf.make_marketcolors(
            up='g', down='r', 
            wick='w', edge='w', 
            volume={'up':'g','down':'r'}, 
            ohlc='i'
        )
        s = mpf.make_mpf_style(
            base_mpf_style='binance', 
            marketcolors=mc, 
            rc={'figure.facecolor':'#1e1e1e'}, 
            gridcolor='#555555', 
            y_on_right=True
        )

        self.fig, self.axlist = mpf.plot(
            data, 
            type='candle', 
            style=s,
            volume=True,
            mav=(20), 
            addplot=[mpf.make_addplot(data['MA20'], color='#f2a365')], 
            title='BTCUSD Candlestick (Simulated Live Data)',
            show_nontrading=True,
            returnfig=True,
            figratio=(12, 8)
        )
        
        # Additional customization for a true dark theme
        for ax in self.axlist:
            ax.set_facecolor('#1e1e1e')
            ax.tick_params(colors='#cccccc')
            ax.spines['bottom'].set_color('#555555')
            ax.spines['top'].set_color('#555555')
            ax.spines['right'].set_color('#555555')
            ax.spines['left'].set_color('#555555')
            ax.xaxis.label.set_color('#cccccc')
            ax.yaxis.label.set_color('#cccccc')
            ax.title.set_color('#00aaff')

        self.canvas = FigureCanvas(self.fig)
        self.layout.addWidget(self.canvas)
        self.fig.tight_layout()
        self.canvas.draw()
        
# ----------------------------------------


class RiskManagerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Professional Risk Manager - 1% Fixed Risk")
        self.resize(1400, 800) 
        self.setMinimumSize(1200, 700)
        
        self.data = load_data()
        self.today = datetime.utcnow().date().isoformat()

        if "stats" not in self.data:
            self.data["stats"] = {}
        if self.today not in self.data["stats"]:
            self.data["stats"][self.today] = {"total": 0, "by_symbol": {}}

        self.init_ui()
        self.recalculate()
        self.refresh_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Enhanced Header
        header = QLabel("RISK CONTROL DASHBOARD")
        header.setObjectName("HeaderLabel")
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        # Use QSplitter for resizable sections
        splitter = QSplitter(Qt.Horizontal)

        # ------------------- Form Group (Input) -------------------
        form_group = QGroupBox("POSITION SIZING")
        form_group.setObjectName("FormGroup")
        form_layout = QGridLayout()
        form_layout.setSpacing(12)
        form_layout.setContentsMargins(15, 30, 15, 15)

        # (Row 0) Account balance & Symbol
        form_layout.addWidget(QLabel("Account Balance (USD):"), 0, 0)
        self.balance_input = QDoubleSpinBox()
        self.balance_input.setRange(1, 10_000_000_000)
        self.balance_input.setValue(10000.00)
        self.balance_input.setDecimals(2)
        self.balance_input.setToolTip("Enter your total account balance in USD.")
        self.balance_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.balance_input, 0, 1)

        form_layout.addWidget(QLabel("Symbol:"), 0, 2)
        self.symbol_input = QLineEdit("BTCUSD")
        self.symbol_input.setToolTip("Enter the trading symbol (e.g., BTCUSD).")
        self.symbol_input.textChanged.connect(self.recalculate)
        form_layout.addWidget(self.symbol_input, 0, 3)

        # (Row 1) Side & Entry price
        form_layout.addWidget(QLabel("Side:"), 1, 0)
        self.side_input = QComboBox()
        self.side_input.addItems(["LONG", "SHORT"])
        self.side_input.setToolTip("Select the trade direction.")
        self.side_input.currentIndexChanged.connect(self.recalculate)
        form_layout.addWidget(self.side_input, 1, 1)

        form_layout.addWidget(QLabel("Entry Price:"), 1, 2)
        self.entry_input = QDoubleSpinBox()
        self.entry_input.setRange(0.0000001, 1_000_000_000)
        self.entry_input.setValue(27050.00) 
        self.entry_input.setDecimals(8)
        self.entry_input.setToolTip("Enter the entry price for the trade.")
        self.entry_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.entry_input, 1, 3)

        # (Row 2) Stop loss & Suggested units
        form_layout.addWidget(QLabel("Stop Loss (SL):"), 2, 0)
        self.sl_input = QDoubleSpinBox()
        self.sl_input.setRange(0.0000001, 1_000_000_000)
        self.sl_input.setValue(26950.00) 
        self.sl_input.setDecimals(8)
        self.sl_input.setToolTip("Enter the stop loss price (required).")
        self.sl_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.sl_input, 2, 1)

        form_layout.addWidget(QLabel("Suggested Units (1%):"), 2, 2)
        self.suggested_units = QLineEdit()
        self.suggested_units.setReadOnly(True)
        self.suggested_units.setStyleSheet("color: #7aff00; font-weight: bold;")
        self.suggested_units.setToolTip("Calculated units based on 1% risk.")
        form_layout.addWidget(self.suggested_units, 2, 3)

        # (Row 3) Suggested leverage & Override Units
        form_layout.addWidget(QLabel("Suggested Leverage:"), 3, 0)
        self.suggested_leverage = QLineEdit()
        self.suggested_leverage.setReadOnly(True)
        self.suggested_leverage.setStyleSheet("color: #7aff00; font-weight: bold;")
        self.suggested_leverage.setToolTip("Suggested leverage based on notional.")
        form_layout.addWidget(self.suggested_leverage, 3, 1) # <--- Replaces the fragmented line

        form_layout.addWidget(QLabel("Override Units:"), 3, 2)
        self.units_override = QDoubleSpinBox()
        self.units_override.setRange(0, 1_000_000_000)
        self.units_override.setValue(0.0)
        self.units_override.setDecimals(4)
        self.units_override.setToolTip("Optional: Enter units (must not exceed suggested). 0 to use suggested.")
        self.units_override.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.units_override, 3, 3)

        # (Row 4) Override Leverage & Execute Button
        form_layout.addWidget(QLabel("Override Leverage:"), 4, 0)
        self.leverage_override = QDoubleSpinBox()
        self.leverage_override.setRange(0, 100)
        self.leverage_override.setValue(0.0)
        self.leverage_override.setDecimals(1)
        self.leverage_override.setToolTip("Optional: Enter leverage (must not exceed suggested). 0 to use suggested.")
        self.leverage_override.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.leverage_override, 4, 1)

        self.execute_button = QPushButton("EXECUTE TRADE (1% RISK)")
        self.execute_button.setObjectName("ExecuteButton")
        self.execute_button.clicked.connect(self.execute_trade)
        form_layout.addWidget(self.execute_button, 4, 2, 1, 2) # Span across two columns

        form_group.setLayout(form_layout)

        # ------------------- Stats and Info Group -------------------
        info_group = QGroupBox("DAILY LIMITS & STATS")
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
        input_vbox.addStretch(1) # Pushes content to the top
        input_container.setLayout(input_vbox)

        # ------------------- Chart and History (Right side) -------------------
        right_widget = QWidget()
        right_vbox = QVBoxLayout()
        right_vbox.setSpacing(15)

        # Chart
        chart_group = QGroupBox("INTEGRATED CANDLESTICK CHART (Simulated)")
        chart_layout = QVBoxLayout()
        self.chart_widget = MatplotlibWidget()
        chart_layout.addWidget(self.chart_widget)
        chart_group.setLayout(chart_layout)
        right_vbox.addWidget(chart_group)

        # Trade History Table
        history_group = QGroupBox("TRADE HISTORY")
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
        right_vbox.addWidget(history_group)

        right_widget.setLayout(right_vbox)

        # Add the input container and right widget to the splitter
        splitter.addWidget(input_container)
        splitter.addWidget(right_widget)

        # Set initial sizes for the splitter sections
        splitter.setSizes([450, 950]) # Approx 1:2 ratio

        main_layout.addWidget(splitter)

        # Footer
        footer = QLabel(f"Risk Manager v1.0 | Risk: {RISK_PERCENT:.1f}% per trade | Data: {DATA_FILE}")
        footer.setObjectName("footer")
        footer.setAlignment(Qt.AlignRight)
        main_layout.addWidget(footer)

        self.setLayout(main_layout)

    # --- CORE LOGIC METHODS ---

    def recalculate(self):
        """Calculates suggested position size and leverage based on 1% risk."""
        try:
            balance = self.balance_input.value()
            entry = self.entry_input.value()
            sl = self.sl_input.value()
            side = self.side_input.currentText()
            symbol = self.symbol_input.text().upper()
            
            # 1. Calculate Risk Amount (1% of Balance)
            risk_amount = balance * (RISK_PERCENT / 100.0)
            
            # 2. Calculate Stop Loss Distance
            if side == "LONG":
                sl_distance = entry - sl
            else: # SHORT
                sl_distance = sl - entry

            if sl_distance <= 0:
                self.suggested_units.setText("SL Error")
                self.suggested_leverage.setText("N/A")
                self.execute_button.setEnabled(False)
                self.info_label.setText(
                    f"<b style='color:#ff6347;'>RISK CALCULATION ERROR:</b> "
                    f"Stop Loss ({sl:,.2f}) must be placed correctly for a {side} trade relative to Entry ({entry:,.2f})."
                )
                return

            # 3. Calculate Suggested Units (Position Size)
            suggested_units_val = risk_amount / sl_distance
            self.suggested_units.setText(f"{suggested_units_val:,.4f}")

            # 4. Calculate Suggested Leverage
            position_notional = suggested_units_val * entry
            suggested_leverage_val = position_notional / balance
            
            # Round leverage up to the nearest 0.5
            rounded_leverage = ceil(suggested_leverage_val * 2) / 2.0
            
            self.suggested_leverage.setText(f"{rounded_leverage:.1f}x")
            
            # 5. Check Overrides and Limits
            units_to_use = self.units_override.value() if self.units_override.value() > 0 else suggested_units_val
            leverage_to_use = self.leverage_override.value() if self.leverage_override.value() > 0 else rounded_leverage
            
            is_valid = True
            msg = ""
            limit_msg = ""
            
            # Override Check
            if units_to_use > suggested_units_val * 1.0001: # Small buffer for float comparison
                is_valid = False
                msg = f"Override Units ({units_to_use:,.4f}) **exceeds** Max ({suggested_units_val:,.4f})."
            elif leverage_to_use > rounded_leverage * 1.0001:
                is_valid = False
                msg = f"Override Leverage ({leverage_to_use:.1f}x) **exceeds** Suggested ({rounded_leverage:.1f}x)."
            elif units_to_use <= 0 or leverage_to_use <= 0:
                 is_valid = False
                 msg = "Units and Leverage must be positive values."
            else:
                msg = (
                    f"Units: {units_to_use:,.4f}, "
                    f"Leverage: {leverage_to_use:.1f}x. Max Risk: <b>${risk_amount:,.2f}</b>."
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
                final_msg_header = "READY TO EXECUTE"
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
        
        # Re-check validation one last time (prevents execution on stale valid state)
        if not self.execute_button.isEnabled():
            QMessageBox.critical(self, "Execution Blocked", "Trade cannot be executed due to risk or daily limit violations.")
            self.recalculate()
            return

        try:
            balance = self.balance_input.value()
            risk_amount = balance * (RISK_PERCENT / 100.0)
            
            # Use calculated or overridden values
            suggested_units_val = float(self.suggested_units.text().replace(',', ''))
            rounded_leverage = float(self.suggested_leverage.text().replace('x', ''))

            units_to_use = self.units_override.value() if self.units_override.value() > 0 else suggested_units_val
            leverage_to_use = self.leverage_override.value() if self.leverage_override.value() > 0 else rounded_leverage

            trade = {
                "timestamp": datetime.now().isoformat(),
                "symbol": self.symbol_input.text().upper(),
                "side": self.side_input.currentText(),
                "entry_price": self.entry_input.value(),
                "stop_loss": self.sl_input.value(),
                "units": units_to_use,
                "leverage": leverage_to_use,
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
            self.recalculate() # Re-evaluate limits after execution
            
            QMessageBox.information(
                self, 
                "Trade Executed", 
                f"Trade for {trade['units']:,.4f} {trade['symbol']} executed with {leverage_to_use:.1f}x leverage.\n"
                f"Max Risk: ${trade['risk_usd']:,.2f}"
            )
            
        except Exception as e:
            QMessageBox.critical(self, "Execution Error", f"An error occurred during execution: {e}")

    def refresh_ui(self):
        """Updates the trade history table with the current data."""
        self.history_table.setRowCount(0)
        
        # Display the 20 most recent trades
        for row, trade in enumerate(reversed(self.data["trades"][-20:])):
            self.history_table.insertRow(row)
            # Use locale-independent formatting for display consistency
            time_str = datetime.fromisoformat(trade["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")

            self.history_table.setItem(row, 0, QTableWidgetItem(time_str))
            self.history_table.setItem(row, 1, QTableWidgetItem(trade["symbol"]))
            self.history_table.setItem(row, 2, QTableWidgetItem(trade["side"]))
            self.history_table.setItem(row, 3, QTableWidgetItem(f"{trade['entry_price']:,.4f}"))
            self.history_table.setItem(row, 4, QTableWidgetItem(f"{trade['stop_loss']:,.4f}"))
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
            # Re-initialize today's stats to empty
            self.data["stats"][self.today] = {"total": 0, "by_symbol": {}}
            save_data(self.data)
            self.recalculate() # Refresh UI with new limits
            QMessageBox.information(self, "Reset Complete", "Daily trade statistics have been reset.")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS_STYLE) # Apply dark theme globally
    
    # Check for pandas/numpy/mplfinance compatibility issue on some systems
    try:
        # Check if the MatplotlibWidget can be instantiated before showing the main window
        # This helps catch library dependency issues early.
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