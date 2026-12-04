from __future__ import annotations

from datetime import datetime, timedelta
from html import escape
from uuid import uuid4

from PySide6.QtCore import QDateTime, QObject, QPoint, QRect, QRunnable, QSignalBlocker, QSize, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app_state import StateStore
from focus_controls import DEFAULT_MINUTES, FocusControls
from panel_theme import interface_font, panel_styles, set_primary, surface_icon, theme_colors
from reminders import Reminder, ReminderScheduler
from system_metrics import SystemMetrics
from weather import PRESET_CITIES, WeatherResult, WeatherService


THEME_OPTIONS = (
    ("system", "跟随系统", Qt.ColorScheme.Unknown),
    ("light", "浅色", Qt.ColorScheme.Light),
    ("dark", "深色", Qt.ColorScheme.Dark),
)
THEME_SCHEMES = {mode: scheme for mode, _, scheme in THEME_OPTIONS}


class WeatherRequest(QRunnable):
    class Signals(QObject):
        finished = Signal(str, object)

    def __init__(self, service: WeatherService, city: str):
        super().__init__()
        self.service = service
        self.city = city
        self.signals = self.Signals()

    def run(self):
        self.signals.finished.emit(self.city, self.service.fetch(self.city))


class SettingsPanel(QWidget):
    default_minutes_changed = Signal(int)
    rain_changed = Signal(bool)
    weather_started = Signal(str)
    weather_resolved = Signal(object)

    def __init__(
        self,
        state_store: StateStore,
        weather_service: WeatherService,
        reminder_scheduler: ReminderScheduler,
        parent: QWidget | None = None,
    ):
        super().__init__(parent, Qt.WindowType.Window)
        self.setFont(interface_font())
        self.state_store = state_store
        self.weather_service = weather_service
        self.scheduler = reminder_scheduler
        self.rainy = False
        self.setWindowTitle("萨摩耶桌宠 · 设置")
        self.resize(700, 510)
        self.setObjectName("settings")
        state = self.state_store.load()
        self.weather_cache = state.get("weather_cache")
        if not isinstance(self.weather_cache, dict):
            self.weather_cache = {}

        self.city_combo = QComboBox()
        self.city_combo.addItems(PRESET_CITIES)
        self.city_combo.setAccessibleName("天气城市")
        self.refresh_button = QPushButton("刷新天气")
        self.refresh_button.clicked.connect(self.refresh_weather)
        self.weather_label = QLabel()
        self.weather_label.setTextFormat(Qt.TextFormat.PlainText)
        self.weather_label.setWordWrap(True)
        self.weather_label.setObjectName("secondary")
        self.weather_temperature = QLabel("—")
        self.weather_temperature.setObjectName("temperature")
        self.weather_temperature.setAccessibleName("当前气温（摄氏度）")
        self.weather_symbol = QLabel()
        self.weather_symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.weather_symbol.setObjectName("weatherSymbol")
        self.weather_symbol.setFixedSize(84, 84)
        self.weather_symbol_name = "cloud"
        self.weather_summary = QLabel("当前气温")
        self.weather_summary.setObjectName("metricCaption")
        attribution = QLabel()
        self.attribution = attribution
        attribution.setOpenExternalLinks(True)
        attribution.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByKeyboard
                                            | Qt.TextInteractionFlag.LinksAccessibleByMouse)

        self.focus_minutes = QSpinBox()
        self.focus_minutes.setRange(1, 1440)
        self.focus_minutes.setSuffix(" 分钟")
        self.focus_minutes.setKeyboardTracking(False)
        self.focus_clock = QLabel("25:00")
        self.focus_clock.setObjectName("focusClock")
        clock_font = QFont("Segoe UI Variable Display")
        clock_font.setFeature(QFont.Tag("tnum"), 1)
        self.focus_clock.setFont(clock_font)
        self.focus_status = QLabel("准备开始")
        self.focus_start = QPushButton("开始专注")
        self.focus_start.setObjectName("primary")
        self.focus_pause = QPushButton("暂停")
        self.focus_cancel = QPushButton("取消")
        self.focus_custom = QPushButton("自定义时长…")

        self.title_input = QLineEdit()
        self.title_input.setMaxLength(120)
        self.title_input.setPlaceholderText("例如：喝水")
        self.due_input = QDateTimeEdit()
        self.due_input.setCalendarPopup(True)
        self.due_input.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.reset_due_input()
        self.repeat_check = QCheckBox("每日重复")
        self.add_button = QPushButton("添加提醒")
        self.add_button.setObjectName("primary")
        self.edit_button = QPushButton("保存修改")
        self.delete_button = QPushButton("删除选中")
        self.delete_button.setObjectName("destructive")
        self.reminder_list = QListWidget()
        self.reminder_list.setObjectName("reminders")
        self.reminder_list.setAccessibleName("日常提醒列表")
        self.reminder_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.empty_reminders = QLabel("还没有提醒")
        self.empty_reminders.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_reminders.setObjectName("secondary")
        self.reminder_view = QStackedWidget()
        self.reminder_view.setObjectName("reminderView")
        self.reminder_view.addWidget(self.empty_reminders)
        self.reminder_view.addWidget(self.reminder_list)
        self.reminder_view.setMinimumHeight(100)
        self.status_label = QLabel()
        self.status_label.setObjectName("secondary")
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)

        weather, weather_layout = self.make_page("天气")
        reading = QFrame()
        reading.setObjectName("weatherReading")
        reading_layout = QVBoxLayout(reading)
        reading_layout.setContentsMargins(22, 19, 22, 19)
        reading_layout.setSpacing(6)
        weather_metric = QHBoxLayout()
        weather_text = QVBoxLayout()
        weather_text.setSpacing(0)
        weather_text.addWidget(self.weather_summary)
        weather_text.addWidget(self.weather_temperature)
        weather_metric.addLayout(weather_text, 1)
        weather_metric.addWidget(self.weather_symbol)
        reading_layout.addLayout(weather_metric)
        reading_layout.addWidget(self.weather_label)
        weather_layout.addWidget(reading)
        city_label = QLabel("城市")
        city_label.setBuddy(self.city_combo)
        weather_row = QHBoxLayout()
        weather_row.addWidget(city_label)
        weather_row.addWidget(self.city_combo)
        weather_row.addStretch()
        weather_row.addWidget(self.refresh_button)
        weather_layout.addLayout(weather_row)
        weather_layout.addStretch()
        weather_layout.addWidget(attribution)

        focus, focus_layout = self.make_page("专注")
        timer_box = QFrame()
        timer_box.setObjectName("reading")
        timer_layout = QVBoxLayout(timer_box)
        timer_layout.setContentsMargins(22, 20, 22, 20)
        timer_layout.setSpacing(6)
        self.focus_status.setObjectName("focusStatus")
        timer_layout.addWidget(self.focus_status)
        timer_layout.addWidget(self.focus_clock)
        timer_actions = QHBoxLayout()
        timer_actions.setSpacing(8)
        for button in (self.focus_start, self.focus_pause, self.focus_cancel):
            timer_actions.addWidget(button)
        timer_actions.addStretch()
        timer_layout.addLayout(timer_actions)
        focus_layout.addWidget(timer_box)
        focus_options = QHBoxLayout()
        shortcut = QLabel("快捷时长")
        shortcut.setBuddy(self.focus_minutes)
        focus_options.addWidget(shortcut)
        focus_options.addWidget(self.focus_minutes)
        focus_options.addStretch()
        focus_options.addWidget(self.focus_custom)
        focus_layout.addLayout(focus_options)
        focus_layout.addStretch()

        reminders, reminder_layout = self.make_page("提醒")
        reminder_layout.addWidget(self.reminder_view, 1)
        editor = QFrame()
        editor.setObjectName("reading")
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(16, 12, 16, 12)
        editor_layout.setSpacing(8)
        self.editor_title = QLabel("新建提醒")
        self.editor_title.setObjectName("sectionTitle")
        editor_layout.addWidget(self.editor_title)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)
        form.addRow("提醒内容", self.title_input)
        form.addRow("提醒时间", self.due_input)
        form.addRow(self.repeat_check)
        editor_layout.addLayout(form)
        reminder_buttons = QHBoxLayout()
        reminder_buttons.addWidget(self.add_button)
        reminder_buttons.addWidget(self.edit_button)
        reminder_buttons.addStretch()
        reminder_buttons.addWidget(self.delete_button)
        editor_layout.addLayout(reminder_buttons)
        reminder_layout.addWidget(editor)

        self.system_page, system_layout = self.make_page("系统状态")
        metrics = QGridLayout()
        metrics.setSpacing(12)
        self.status_cpu = self.add_metric(metrics, 0, 0, "CPU 使用率")
        self.status_memory = self.add_metric(metrics, 0, 1, "内存使用率")
        self.status_network = self.add_metric(metrics, 1, 0, "网速（下载 / 上传）", 2)
        self.status_battery = self.add_metric(metrics, 2, 0, "电池状态", 2)
        metrics.setColumnStretch(0, 1)
        metrics.setColumnStretch(1, 1)
        system_layout.addLayout(metrics)
        system_layout.addStretch()
        self.system_metrics = SystemMetrics()
        self.metrics_timer = QTimer(self)
        self.metrics_timer.setInterval(1000)
        self.metrics_timer.timeout.connect(self.refresh_system_metrics)

        appearance, appearance_layout = self.make_page("外观")
        theme_card = QFrame()
        theme_card.setObjectName("reading")
        theme_layout = QVBoxLayout(theme_card)
        theme_layout.setContentsMargins(18, 14, 18, 14)
        theme_layout.setSpacing(8)
        theme_row = QHBoxLayout()
        theme_label = QLabel("颜色主题")
        theme_label.setObjectName("sectionTitle")
        self.theme_combo = QComboBox()
        self.theme_combo.setMinimumWidth(140)
        self.theme_combo.setAccessibleName("颜色主题")
        theme_label.setBuddy(self.theme_combo)
        for mode, label, _ in THEME_OPTIONS:
            self.theme_combo.addItem(label, mode)
        saved_theme = self.theme_combo.findData(state.get("theme"))
        self.theme_combo.setCurrentIndex(max(0, saved_theme))
        self.theme_mode = self.theme_combo.currentData()
        theme_row.addWidget(theme_label)
        theme_row.addStretch(1)
        theme_row.addWidget(self.theme_combo)
        theme_layout.addLayout(theme_row)
        theme_note = QLabel("应用到设置窗口、桌宠菜单和消息气泡。")
        theme_note.setObjectName("secondary")
        theme_note.setWordWrap(True)
        theme_layout.addWidget(theme_note)
        appearance_layout.addWidget(theme_card)
        appearance_layout.addStretch()

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(148)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 24, 12, 12)
        sidebar_layout.setSpacing(18)
        brand = QHBoxLayout()
        brand.setContentsMargins(5, 0, 0, 0)
        brand.setSpacing(6)
        mark = QLabel()
        mark.setPixmap(self.windowIcon().pixmap(32, 32))
        brand.addWidget(mark)
        brand_label = QLabel("萨摩耶桌宠")
        brand_label.setObjectName("sidebarTitle")
        brand.addWidget(brand_label, 1)
        sidebar_layout.addLayout(brand)

        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setAccessibleName("功能导航")
        self.navigation.setIconSize(QSize(20, 20))
        self.navigation.addItems(("天气", "专注", "提醒", "系统状态", "外观"))
        for row in range(self.navigation.count()):
            self.navigation.item(row).setSizeHint(QSize(0, 44))
        sidebar_layout.addWidget(self.navigation, 1)
        self.pages = QStackedWidget()
        self.pages.setObjectName("pages")
        for page in (weather, focus, reminders, self.system_page, appearance):
            self.pages.addWidget(page)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.update_metrics_timer)
        self.navigation.setCurrentRow(0)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)
        content.addWidget(self.pages, 1)
        content.addWidget(self.status_label)
        self.status_label.setObjectName("panelStatus")
        self.status_label.hide()
        layout.addLayout(content, 1)
        QWidget.setTabOrder(self.navigation, self.city_combo)
        QWidget.setTabOrder(self.refresh_button, self.attribution)
        QWidget.setTabOrder(self.focus_cancel, self.focus_minutes)
        QWidget.setTabOrder(self.focus_minutes, self.focus_custom)
        QWidget.setTabOrder(self.reminder_list, self.title_input)

        QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        QGuiApplication.styleHints().setColorScheme(THEME_SCHEMES[self.theme_mode])
        self.apply_theme()
        self.theme_combo.currentIndexChanged.connect(self.change_theme)

        self.add_button.clicked.connect(self.add_reminder)
        self.edit_button.clicked.connect(self.edit_selected)
        self.delete_button.clicked.connect(self.delete_selected)
        self.reminder_list.currentRowChanged.connect(self.load_selected)

        city = state.get("city")
        if not isinstance(city, str) or city not in PRESET_CITIES:
            city = "上海"
        self.city_combo.setCurrentText(city)
        minutes = state.get("focus_minutes", DEFAULT_MINUTES)
        if type(minutes) is not int or not 1 <= minutes <= 1440:
            minutes = DEFAULT_MINUTES
        self.focus_minutes.setValue(minutes)
        self.city_combo.currentTextChanged.connect(self.change_city)
        self.focus_minutes.valueChanged.connect(self.change_focus_minutes)
        self.show_cached_weather()
        self.refresh_reminders()
        self.load_selected(-1)

    @staticmethod
    def make_page(title: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)
        return page, layout

    @staticmethod
    def add_metric(grid: QGridLayout, row: int, column: int, title: str, span: int = 1) -> QLabel:
        card = QFrame()
        card.setObjectName("reading")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(3)
        caption = QLabel(title)
        caption.setObjectName("metricCaption")
        value = QLabel("—")
        value.setObjectName("systemMetric")
        value.setAccessibleName(title)
        layout.addWidget(caption)
        layout.addWidget(value)
        grid.addWidget(card, row, column, 1, span)
        return value

    def showEvent(self, event):
        super().showEvent(event)
        self.update_metrics_timer()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.metrics_timer.stop()

    def update_metrics_timer(self):
        if self.isVisible() and self.pages.currentWidget() is self.system_page:
            if not self.metrics_timer.isActive():
                self.system_metrics.reset()
                self.refresh_system_metrics()
                self.metrics_timer.start()
        else:
            self.metrics_timer.stop()

    def refresh_system_metrics(self):
        snapshot = self.system_metrics.sample()
        self.status_cpu.setText(snapshot.cpu_text)
        self.status_memory.setText(snapshot.memory_text)
        self.status_network.setText(snapshot.network_text)
        self.status_battery.setText(snapshot.battery_text)

    def apply_theme(self, scheme=None):
        if scheme is None:
            scheme = QGuiApplication.styleHints().colorScheme()
        dark = scheme == Qt.ColorScheme.Dark
        self.setStyleSheet(panel_styles(dark))
        self.dark = dark
        for row, symbol in enumerate(("cloud", "clock", "reminder", "system", "appearance")):
            self.navigation.item(row).setIcon(surface_icon(symbol, dark))
        self.set_weather_symbol(self.weather_symbol_name)
        self.attribution.setText(
            f'天气数据由 <a href="https://open-meteo.com/" '
            f'style="color:{theme_colors(dark).accent}">Open-Meteo</a> 提供'
        )

    def set_weather_symbol(self, symbol: str):
        self.weather_symbol_name = symbol
        self.weather_symbol.setPixmap(surface_icon(symbol, self.dark, 42).pixmap(42, 42))

    def fit_to_screen(self, area: QRect):
        frame = self.frameGeometry()
        frame_margin = frame.size() - self.size()
        available = area.size() - frame_margin
        self.resize(self.size().boundedTo(available))
        frame = self.frameGeometry()
        x = min(max(frame.left(), area.left()), area.right() - frame.width() + 1)
        y = min(max(frame.top(), area.top()), area.bottom() - frame.height() + 1)
        self.move(QPoint(max(x, area.left()), max(y, area.top())))

    def bind_focus(self, focus: FocusControls):
        self.focus = focus
        self.focus_start.clicked.connect(focus.start_preset)
        self.focus_custom.clicked.connect(focus.open_custom_duration)
        self.focus_pause.clicked.connect(self.toggle_focus_pause)
        self.focus_cancel.clicked.connect(focus.cancel)
        focus.status_changed.connect(self.refresh_focus)
        self.refresh_focus()

    def toggle_focus_pause(self):
        if self.focus.timer.paused:
            self.focus.resume()
        else:
            self.focus.pause()

    def refresh_focus(self):
        timer = self.focus.timer
        seconds = timer.remaining_seconds if timer.active else self.focus.default_minutes * 60
        minutes, seconds = divmod(seconds, 60)
        clock = f"{minutes:02d}:{seconds:02d}"
        if self.focus_clock.text() != clock:
            self.focus_clock.setText(clock)
        self.focus_status.setText("已暂停" if timer.paused else "专注中" if timer.active else "准备开始")
        set_primary(self.focus_start, not timer.active)
        set_primary(self.focus_pause, timer.active)
        self.focus_start.setEnabled(not timer.active)
        self.focus_custom.setEnabled(not timer.active)
        self.focus_pause.setText("继续" if timer.paused else "暂停")
        self.focus_pause.setEnabled(timer.active)
        self.focus_cancel.setEnabled(timer.active)

    def save_values(self, **values) -> bool:
        state = self.state_store.load()
        state.update(values)
        try:
            self.state_store.save(state)
        except OSError:
            self.show_status("无法保存设置，请检查本地数据目录的写入权限。")
            return False
        return True

    def change_city(self, city: str):
        self.save_values(city=city)
        self.show_cached_weather()

    def change_theme(self):
        mode = self.theme_combo.currentData()
        if not self.save_values(theme=mode):
            with QSignalBlocker(self.theme_combo):
                self.theme_combo.setCurrentIndex(self.theme_combo.findData(self.theme_mode))
            return
        self.theme_mode = mode
        self.show_status("")
        QGuiApplication.styleHints().setColorScheme(THEME_SCHEMES[mode])

    def show_status(self, text: str):
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

    def change_focus_minutes(self, minutes: int):
        if self.save_values(focus_minutes=minutes):
            self.default_minutes_changed.emit(minutes)

    def refresh_weather(self):
        if not self.refresh_button.isEnabled():
            return
        city = self.city_combo.currentText()
        self.refresh_button.setEnabled(False)
        self.show_cached_weather()
        self.weather_started.emit(city)
        request = WeatherRequest(self.weather_service, city)
        request.signals.finished.connect(self.weather_finished)
        QThreadPool.globalInstance().start(request)

    def show_cached_weather(self):
        city = self.city_combo.currentText()
        try:
            result = WeatherResult.from_record(city, self.weather_cache.get(city))
        except (KeyError, TypeError, ValueError, OverflowError):
            self.set_rain(False)
            self.set_weather_symbol("cloud")
            self.weather_temperature.setText("—")
            self.weather_summary.setText(f"{city} · 当前气温")
            self.weather_label.setText("尚无天气数据。" if self.refresh_button.isEnabled() else "正在查询天气…")
        else:
            self.display_weather(result)
            if not self.refresh_button.isEnabled():
                self.weather_label.setText(self.weather_label.text() + "\n正在查询天气…")

    @Slot(str, object)
    def weather_finished(self, city: str, result: WeatherResult):
        self.refresh_button.setEnabled(True)
        if not result.error:
            self.weather_cache[city] = result.to_record()
            self.save_values(weather_cache=self.weather_cache)
        if city != self.city_combo.currentText():
            self.show_cached_weather()
            return
        if result.error:
            try:
                result = WeatherResult.from_record(city, self.weather_cache.get(city))
            except (KeyError, TypeError, ValueError, OverflowError):
                self.set_rain(False)
                self.weather_label.setText("天气查询失败，暂无缓存。")
                self.weather_resolved.emit(result)
                return
            self.display_weather(result)
            self.weather_label.setText("天气查询失败，显示缓存。\n" + self.weather_label.text())
            self.weather_resolved.emit(result)
            return
        self.display_weather(result)
        self.weather_resolved.emit(result)

    def display_weather(self, result: WeatherResult):
        self.set_rain(result.is_rainy)
        symbol = "cloud"
        if result.is_rainy:
            symbol = "rain"
        elif result.weather_code == 0 or result.weather_text == "晴朗":
            symbol = "sun"
        self.set_weather_symbol(symbol)
        cache = "（缓存）" if result.from_cache else ""
        updated = result.observed_at.astimezone().strftime("%Y-%m-%d %H:%M")
        self.weather_temperature.setText(f"{result.temperature_c:.1f}°")
        self.weather_summary.setText(f"{result.city} · {result.weather_text}{cache} · 当前气温")
        self.weather_label.setText(
            f"今日最低 {result.low_c:.1f}°C  最高 {result.high_c:.1f}°C\n更新时间 {updated}"
        )

    def set_rain(self, rainy: bool):
        if self.rainy != rainy:
            self.rainy = rainy
            self.rain_changed.emit(rainy)

    def reset_due_input(self):
        due = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=5)
        self.due_input.setDateTime(QDateTime(due))

    def refresh_reminders(self):
        selected = self.reminder_list.currentRow()
        with QSignalBlocker(self.reminder_list):
            self.reminder_list.clear()
            for reminder in self.scheduler.reminders:
                time = reminder.next_due.strftime("%Y-%m-%d %H:%M") if reminder.next_due else "已完成"
                repeat = " · 每日" if reminder.repeat_daily else ""
                item = QListWidgetItem(f"{reminder.title}  ·  {time}{repeat}")
                item.setToolTip(f"{escape(reminder.title)}<br>{time}{repeat}")
                self.reminder_list.addItem(item)
            if 0 <= selected < self.reminder_list.count():
                self.reminder_list.setCurrentRow(selected)
        self.reminder_view.setCurrentIndex(int(bool(self.scheduler.reminders)))

    def load_selected(self, row: int):
        self.editor_title.setText("编辑提醒" if row >= 0 else "新建提醒")
        set_primary(self.add_button, row < 0)
        set_primary(self.edit_button, row >= 0)
        self.edit_button.setEnabled(row >= 0)
        self.delete_button.setEnabled(row >= 0)
        if row >= 0:
            reminder = self.scheduler.reminders[row]
            self.title_input.setText(reminder.title)
            self.due_input.setDateTime(QDateTime(reminder.next_due or reminder.due_at))
            self.repeat_check.setChecked(reminder.repeat_daily)

    def read_reminder(self, reminder_id: str) -> Reminder | None:
        title = self.title_input.text().strip()
        if not title:
            self.show_status("请填写提醒标题。")
            return None
        due = self.due_input.dateTime().toPython().replace(second=0, microsecond=0, tzinfo=None)
        return Reminder(reminder_id, title, due, self.repeat_check.isChecked())

    def save_reminders(self, reminders: list[Reminder], message: str):
        if self.save_values(reminders=[reminder.to_dict() for reminder in reminders]):
            self.scheduler.reminders[:] = reminders
            self.refresh_reminders()
            self.reminder_list.setCurrentRow(-1)
            self.load_selected(-1)
            self.title_input.clear()
            self.repeat_check.setChecked(False)
            self.reset_due_input()
            self.show_status(message)

    def add_reminder(self):
        reminder = self.read_reminder(uuid4().hex)
        if reminder is not None:
            self.save_reminders([*self.scheduler.reminders, reminder], "提醒已添加。")

    def edit_selected(self):
        row = self.reminder_list.currentRow()
        if row >= 0:
            reminders = self.scheduler.reminders.copy()
            reminder = self.read_reminder(reminders[row].id)
            if reminder is not None:
                reminders[row] = reminder
                self.save_reminders(reminders, "提醒已修改。")

    def delete_selected(self):
        row = self.reminder_list.currentRow()
        if row >= 0:
            reminders = self.scheduler.reminders.copy()
            reminders.pop(row)
            self.save_reminders(reminders, "提醒已删除。")
