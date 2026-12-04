from dataclasses import dataclass
from math import cos, pi, sin

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QPushButton


@dataclass(frozen=True)
class ThemeColors:
    background: str
    sidebar: str
    surface: str
    field: str
    text: str
    secondary: str
    line: str
    accent: str
    hover: str
    selected: str
    accent_text: str
    subtle: str
    danger: str
    disabled: str
    outline: str


LIGHT = ThemeColors(
    background="#f7f4ee", sidebar="#eeeae2", surface="#fffdf8", field="#ffffff",
    text="#25302b", secondary="#53645a", line="#d9ddd5", accent="#2b604c",
    hover="#356f59", selected="#dcebe2", accent_text="#ffffff", subtle="#edf3ee",
    danger="#a33f42", disabled="#69776e", outline="#a7b7ab",
)
DARK = ThemeColors(
    background="#202825", sidebar="#17201d", surface="#29352f", field="#303d36",
    text="#f2f4ef", secondary="#b8c5bc", line="#46564e", accent="#9bd2b5",
    hover="#b1e0c2", selected="#294a3b", accent_text="#10251b", subtle="#35433d",
    danger="#ffaaa8", disabled="#a0aea6", outline="#6c8276",
)


def theme_colors(dark: bool) -> ThemeColors:
    return DARK if dark else LIGHT


def interface_font() -> QFont:
    font = QFont()
    font.setFamilies(["Noto Sans SC", "DengXian", "Microsoft YaHei UI", "Segoe UI"])
    font.setPixelSize(14)
    return font


def surface_icon(symbol: str, dark: bool, size: int = 20) -> QIcon:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(2)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 20, size / 20)
    pen = QPen(QColor(theme_colors(dark).accent), 1.35)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    if symbol in ("cloud", "rain"):
        if symbol == "rain":
            painter.translate(0, -2)
        path = QPainterPath(QPointF(5.5, 15.5))
        path.cubicTo(0.5, 15.5, 1, 9, 5.5, 9)
        path.cubicTo(7.5, 4, 13.5, 5, 14.5, 9.5)
        path.cubicTo(19, 9.5, 20, 15.5, 15, 15.5)
        path.closeSubpath()
        painter.drawPath(path)
        if symbol == "rain":
            painter.drawLines([QLineF(x, 17, x - 1, 19) for x in (7, 11, 15)])
    elif symbol == "sun":
        painter.drawEllipse(QRectF(6.5, 6.5, 7, 7))
        for step in range(8):
            x, y = cos(step * pi / 4), sin(step * pi / 4)
            painter.drawLine(QLineF(10 + 5.5 * x, 10 + 5.5 * y, 10 + 8 * x, 10 + 8 * y))
    elif symbol == "clock":
        painter.drawEllipse(QRectF(2.8, 2.8, 14.4, 14.4))
        painter.drawLines([QLineF(10, 6, 10, 10), QLineF(10, 10, 13, 12)])
    elif symbol == "system":
        painter.drawRoundedRect(QRectF(2.5, 4, 15, 12), 2.5, 2.5)
        path = QPainterPath(QPointF(5, 10))
        path.lineTo(7.5, 10)
        path.lineTo(9, 7.5)
        path.lineTo(11, 12.5)
        path.lineTo(12.5, 10)
        path.lineTo(15, 10)
        painter.drawPath(path)
    elif symbol == "appearance":
        painter.drawEllipse(QRectF(3, 3, 14, 14))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme_colors(dark).accent))
        painter.drawPie(QRectF(3, 3, 14, 14), 90 * 16, 180 * 16)
    else:
        painter.drawRoundedRect(QRectF(3, 3.5, 14, 13), 3, 3)
        painter.drawLines([QLineF(6, 8, 14, 8), QLineF(6, 12, 12, 12)])
    painter.end()
    return QIcon(pixmap)


def set_primary(button: QPushButton, primary: bool):
    role = "primary" if primary else ""
    if button.objectName() != role:
        button.setObjectName(role)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()


def panel_styles(dark: bool) -> str:
    c = theme_colors(dark)

    return f"""
        QWidget#settings, QStackedWidget#pages, QInputDialog {{ background: {c.background}; }}
        QLabel {{ color: {c.text}; }}
        QLabel#pageTitle {{ font-size: 28px; font-weight: 650; }}
        QLabel#sectionTitle, QLabel#sidebarTitle {{ font-size: 14px; font-weight: 650; }}
        QLabel#secondary, QLabel#panelStatus {{ color: {c.secondary}; font-size: 13px; }}
        QLabel#panelStatus {{ padding: 0 26px 12px; }}
        QLabel#metricCaption, QLabel#focusStatus {{ color: {c.accent}; font-weight: 700; }}
        QLabel#systemMetric {{ color: {c.text}; font-size: 21px; font-weight: 700; }}
        QLabel#temperature {{ color: {c.text}; font-size: 61px; font-weight: 700; }}
        QLabel#focusClock {{ color: {c.text}; font-size: 62px; font-weight: 700; }}
        QLabel#weatherSymbol {{ background: {c.surface}; border-radius: 42px; }}
        QFrame#sidebar {{ background: {c.sidebar}; border-right: 1px solid {c.line}; }}
        QFrame#reading, QStackedWidget#reminderView {{
            background: {c.surface}; border: 1px solid {c.line}; border-radius: 14px;
        }}
        QFrame#weatherReading {{ background: {c.selected}; border-radius: 14px; }}
        QListWidget#navigation {{
            background: transparent; border: 0; color: {c.text}; outline: 0; font-weight: 600;
        }}
        QListWidget#navigation::item {{
            padding: 10px 10px; margin-bottom: 4px; border: 2px solid transparent;
            border-radius: 8px;
        }}
        QListWidget#navigation::item:hover {{ background: {c.subtle}; }}
        QListWidget#navigation::item:selected {{ background: {c.selected}; color: {c.text}; }}
        QListWidget#navigation::item:focus {{ border-color: {c.accent}; }}
        QListWidget#reminders {{
            color: {c.text}; background: {c.surface}; border: 2px solid transparent;
            border-radius: 12px; padding: 4px; outline: 0;
        }}
        QListWidget#reminders::item {{ padding: 7px 10px; border-radius: 7px; }}
        QListWidget#reminders::item:hover {{ background: {c.subtle}; }}
        QListWidget#reminders::item:selected {{ background: {c.selected}; color: {c.text}; }}
        QPushButton, QComboBox, QLineEdit, QSpinBox, QDateTimeEdit {{
            color: {c.text}; background: {c.field}; border: 1px solid {c.outline};
            border-radius: 7px; min-height: 23px; padding: 4px 10px;
            selection-color: {c.text}; selection-background-color: {c.selected};
        }}
        QComboBox, QSpinBox, QDateTimeEdit {{ padding-right: 22px; }}
        QComboBox {{ min-width: 72px; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; }}
        QComboBox QAbstractItemView {{
            color: {c.text}; background: {c.field};
            selection-background-color: {c.selected}; selection-color: {c.text};
        }}
        QPushButton {{ font-weight: 600; min-width: 56px; }}
        QPushButton:hover {{ background: {c.subtle}; }}
        QPushButton:pressed {{ background: {c.selected}; }}
        QPushButton#primary, QInputDialog QPushButton:default {{
            background: {c.accent}; color: {c.accent_text}; border-color: {c.accent};
        }}
        QPushButton#primary:hover, QInputDialog QPushButton:default:hover {{
            background: {c.hover}; border-color: {c.hover};
        }}
        QPushButton#primary:pressed {{ background: {c.hover}; border-color: {c.text}; }}
        QPushButton#destructive {{ color: {c.danger}; }}
        QPushButton:disabled, QPushButton#primary:disabled, QPushButton#destructive:disabled {{
            color: {c.disabled}; background: {c.surface}; border-color: {c.line};
        }}
        QPushButton:focus, QPushButton#destructive:focus, QComboBox:focus, QLineEdit:focus,
        QSpinBox:focus, QDateTimeEdit:focus {{
            border: 2px solid {c.accent}; padding: 3px 9px;
        }}
        QComboBox:focus, QSpinBox:focus, QDateTimeEdit:focus {{ padding-right: 21px; }}
        QPushButton#primary:focus, QInputDialog QPushButton:default:focus {{
            border: 2px solid {c.text}; padding: 3px 9px;
        }}
        QListWidget#reminders:focus, QCheckBox:focus {{ border: 2px solid {c.accent}; }}
        QCheckBox {{ color: {c.text}; spacing: 8px; padding: 2px; border: 2px solid transparent; }}
        QCheckBox::indicator {{ width: 16px; height: 16px; }}
        QToolTip {{ color: {c.text}; background: {c.surface}; border: 1px solid {c.line}; padding: 5px 7px; }}
    """


def menu_styles(dark: bool) -> str:
    c = theme_colors(dark)
    return f"""
        QMenu {{ background: {c.surface}; color: {c.text}; border: 1px solid {c.outline}; padding: 5px; }}
        QMenu::item {{ padding: 6px 22px 6px 29px; border-radius: 5px; min-width: 115px; }}
        QMenu::item:selected {{ background: {c.selected}; color: {c.text}; }}
        QMenu::item:disabled {{ color: {c.disabled}; }}
        QMenu::separator {{ height: 1px; background: {c.line}; margin: 4px 5px; }}
        QMenu::indicator {{ width: 14px; height: 14px; margin-left: 5px; }}
    """
