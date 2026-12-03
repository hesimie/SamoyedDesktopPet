from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QScrollArea, QVBoxLayout

from panel_theme import interface_font, theme_colors


class SpeechBubble(QDialog):
    acknowledged = Signal()

    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAccessibleName("桌宠气泡")
        self.setFont(interface_font())
        self.tail_x = 112
        self.tail_on_top = False
        self.title = QLabel()
        self.title.setObjectName("bubbleTitle")
        self.body = QLabel()
        self.body.setTextFormat(Qt.TextFormat.PlainText)
        self.body.setWordWrap(True)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.body)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.confirm = QPushButton("知道了")
        self.confirm.clicked.connect(self.accept)
        self.confirm.setAutoDefault(False)
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setSpacing(7)
        self.layout_box.addWidget(self.title)
        self.layout_box.addWidget(self.scroll)
        self.layout_box.addWidget(self.confirm, alignment=Qt.AlignmentFlag.AlignRight)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        self.apply_theme()

    def apply_theme(self, scheme=None):
        if scheme is None:
            scheme = QGuiApplication.styleHints().colorScheme()
        colors = theme_colors(scheme == Qt.ColorScheme.Dark)
        self.surface = QColor(colors.surface)
        self.border = QColor(colors.outline)
        self.setStyleSheet(f"""
            QLabel {{ color: {colors.text}; background: transparent; }}
            QLabel#bubbleTitle {{ color: {colors.accent}; font-size: 13px; font-weight: 700; }}
            QPushButton {{
                color: {colors.accent}; background: {colors.selected};
                border: 2px solid transparent; border-radius: 7px; padding: 4px 11px;
                font-size: 13px; font-weight: 600;
            }}
            QPushButton:hover {{ background: {colors.accent}; color: {colors.accent_text}; }}
            QPushButton:pressed {{ background: {colors.hover}; }}
            QPushButton:focus {{ border-color: {colors.accent}; }}
            QPushButton:hover:focus {{ border-color: {colors.text}; }}
            QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
            QScrollBar:vertical {{ width: 8px; background: transparent; }}
            QScrollBar::handle:vertical {{
                min-height: 22px; background: {colors.outline}; border-radius: 4px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {colors.accent}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
                background: transparent;
            }}
        """)
        self.update()

    def text(self):
        return self.body.text()

    def accept(self):
        if self.confirm.isVisible():
            self.acknowledged.emit()

    def reject(self):
        self.accept()

    def present(self, title: str, text: str, acknowledge: bool, pet: QRect, area: QRect):
        self.title.setText(title)
        if self.body.text() != text:
            self.body.setText(text)
            self.scroll.verticalScrollBar().setValue(0)
        self.confirm.setVisible(acknowledge)
        width = min(270, area.width())
        self.setFixedWidth(width)
        self.scroll.setFixedHeight(min(self.body.heightForWidth(max(1, width - 32)) + 2, 144))
        self.layout_box.setContentsMargins(16, 12, 16, 22)
        height = self.sizeHint().height()
        self.tail_on_top = pet.top() - height - 3 < area.top() and (
            area.bottom() - pet.bottom() > pet.top() - area.top()
        )
        if self.tail_on_top:
            self.layout_box.setContentsMargins(16, 22, 16, 12)
        x = max(area.left(), min(pet.center().x() - width // 2, area.right() - width + 1))
        y = pet.bottom() + 4 if self.tail_on_top else pet.top() - height - 3
        y = max(area.top(), min(y, area.bottom() - height + 1))
        self.tail_x = max(22, min(pet.center().x() - x, width - 22))
        self.setFixedHeight(height)
        self.move(QPoint(x, y))
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        inset = 10 if self.tail_on_top else 1
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(1, inset, self.width() - 2, self.height() - 11), 12, 12)
        tail = QPainterPath()
        edge = inset + 1 if self.tail_on_top else self.height() - 11
        tip = 1 if self.tail_on_top else self.height() - 1
        tail.moveTo(self.tail_x - 9, edge)
        tail.lineTo(self.tail_x, tip)
        tail.lineTo(self.tail_x + 9, edge)
        tail.closeSubpath()
        painter.setPen(QPen(self.border, 1))
        painter.setBrush(self.surface)
        painter.drawPath(shape.united(tail))
