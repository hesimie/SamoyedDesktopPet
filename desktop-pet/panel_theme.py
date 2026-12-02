from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def navigation_icon(row: int, dark: bool) -> QIcon:
    pixmap = QPixmap(40, 40)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(2)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#9fbff7" if dark else "#365eaa"), 1.5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    if row == 0:
        path = QPainterPath(QPointF(5.5, 15.5))
        path.cubicTo(0.5, 15.5, 1, 9, 5.5, 9)
        path.cubicTo(7.5, 4, 13.5, 5, 14.5, 9.5)
        path.cubicTo(19, 9.5, 20, 15.5, 15, 15.5)
        path.closeSubpath()
        painter.drawPath(path)
    elif row == 1:
        painter.drawEllipse(QRectF(2.8, 2.8, 14.4, 14.4))
        painter.drawLines([QLineF(10, 6, 10, 10), QLineF(10, 10, 13, 12)])
    else:
        painter.drawRoundedRect(QRectF(3, 3.5, 14, 13), 3, 3)
        painter.drawLines([QLineF(6, 8, 14, 8), QLineF(6, 12, 12, 12)])
    painter.end()
    return QIcon(pixmap)


def panel_styles(dark: bool) -> str:
    if dark:
        background, sidebar, surface, field = "#24252a", "#1c1d21", "#2f3138", "#363840"
        text, secondary, line = "#f2f3f7", "#b6bac7", "#484b55"
        accent, hover, selected, accent_text = "#86b1ff", "#a6c5ff", "#354967", "#12203a"
        subtle, danger, disabled = "#3d414b", "#ff9da8", "#989ca8"
    else:
        background, sidebar, surface, field = "#fcfcfe", "#f0f2f7", "#f1f4fa", "#ffffff"
        text, secondary, line = "#20232b", "#535a6a", "#d4d9e4"
        accent, hover, selected, accent_text = "#235bbd", "#194d9f", "#dce8ff", "#ffffff"
        subtle, danger, disabled = "#e8edf6", "#a32c3a", "#646b7a"

    return f"""
        QWidget#settings, QStackedWidget#pages {{ background: {background}; }}
        QWidget#settings {{
            color: {text};
            font-family: "Segoe UI Variable Text", "Microsoft YaHei UI", "Segoe UI";
            font-size: 14px;
        }}
        QLabel {{ color: {text}; }}
        QLabel#pageTitle {{ font-size: 30px; font-weight: 650; padding-bottom: 4px; }}
        QLabel#secondary {{ color: {secondary}; font-size: 13px; }}
        QLabel#metricCaption {{ color: {secondary}; font-weight: 600; }}
        QLabel#temperature {{ font-size: 60px; font-weight: 600; }}
        QLabel#focusClock {{ font-size: 62px; font-weight: 600; }}
        QLabel#panelStatus {{ color: {secondary}; font-size: 13px; padding: 0 28px 16px; }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; }}
        QFrame#reading {{ background: {surface}; border: none; border-radius: 18px; }}
        QListWidget#navigation {{
            background: {sidebar}; border: 0; border-right: 1px solid {line};
            padding: 24px 11px; color: {text}; outline: 0; font-weight: 600;
        }}
        QListWidget#navigation::item {{
            padding: 10px 14px; margin-bottom: 4px; border: 1px solid transparent;
            border-radius: 9px;
        }}
        QListWidget#navigation::item:hover {{ background: {subtle}; }}
        QListWidget#navigation::item:selected {{ background: {selected}; color: {text}; }}
        QListWidget#navigation::item:focus {{ border-color: {accent}; }}
        QListWidget#reminders {{
            color: {text}; background: {field}; border: 1px solid {line};
            border-radius: 10px; padding: 4px; outline: 0;
        }}
        QListWidget#reminders::item {{ padding: 7px 8px; border-radius: 6px; }}
        QListWidget#reminders::item:selected {{ background: {selected}; color: {text}; }}
        QPushButton, QComboBox, QLineEdit, QSpinBox, QDateTimeEdit {{
            color: {text}; background: {field}; border: 1px solid {line};
            border-radius: 8px; min-height: 23px; padding: 5px 10px;
            selection-color: {text}; selection-background-color: {selected};
        }}
        QComboBox, QSpinBox, QDateTimeEdit {{ padding-right: 22px; }}
        QComboBox {{ min-width: 72px; }}
        QComboBox QAbstractItemView {{ color: {text}; background: {field}; selection-background-color: {selected}; selection-color: {text}; }}
        QPushButton {{ font-weight: 600; }}
        QPushButton:hover {{ background: {subtle}; }}
        QPushButton:pressed {{ background: {selected}; }}
        QPushButton#primary {{ background: {accent}; color: {accent_text}; border-color: {accent}; }}
        QPushButton#primary:hover {{ background: {hover}; border-color: {hover}; }}
        QPushButton#primary:pressed {{ background: {hover}; border-color: {text}; }}
        QPushButton#destructive {{ color: {danger}; }}
        QPushButton:disabled, QPushButton#primary:disabled, QPushButton#destructive:disabled {{
            color: {disabled}; background: {surface}; border-color: {line};
        }}
        QPushButton:focus, QPushButton#primary:focus, QComboBox:focus, QLineEdit:focus,
        QSpinBox:focus, QDateTimeEdit:focus, QListWidget#reminders:focus, QCheckBox:focus {{
            border: 2px solid {accent};
        }}
        QPushButton#primary:focus {{ border-color: {text}; }}
        QCheckBox {{ color: {text}; spacing: 8px; padding: 2px; border: 2px solid transparent; }}
    """
