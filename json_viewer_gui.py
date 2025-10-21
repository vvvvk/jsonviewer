import wx
import json
import threading
import time
import re
from loguru import logger

# Коды событий для поиска
wx.NewEventType()
EVT_SEARCH_FIND = wx.NewEventType()
EVT_SEARCH_FIND_NEXT = wx.NewEventType()
EVT_SEARCH_FIND_ALL = wx.NewEventType()

# wxPython EventBinder для наших новых событий
EVT_SEARCH_FIND_EVT = wx.PyEventBinder(EVT_SEARCH_FIND, 1)
EVT_SEARCH_FIND_NEXT_EVT = wx.PyEventBinder(EVT_SEARCH_FIND_NEXT, 1)
EVT_SEARCH_FIND_ALL_EVT = wx.PyEventBinder(EVT_SEARCH_FIND_ALL, 1)


class SearchEvent(wx.PyCommandEvent):
    def __init__(self, event_type, id, text='', case_sensitive=False, whole_word=False):
        super().__init__(event_type, id)
        self.text = text
        self.case_sensitive = case_sensitive
        self.whole_word = whole_word


class JsonViewerFrame(wx.Frame):
    def __init__(self, *args, **kw):
        super(JsonViewerFrame, self).__init__(*args, **kw)

        self.SetTitle("JSON Viewer")
        self.SetSize(800, 600)
        self.Centre()

        # Панель для размещения элементов
        panel = wx.Panel(self)

        # Создаем вертикальныйSizer для основного макета
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Панель инструментов для кнопок и поиска
        toolbar_sizer = wx.BoxSizer(wx.HORIZONTAL)

        # Кнопка открытия файла
        self.open_button = wx.Button(panel, label='Open JSON')
        toolbar_sizer.Add(self.open_button, 0, wx.ALL, 5)

        # Разделитель
        toolbar_sizer.AddSpacer(10)

        # Элементы поиска
        search_label = wx.StaticText(panel, label="Search:")
        toolbar_sizer.Add(search_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        self.search_ctrl = wx.TextCtrl(panel, style=wx.TE_PROCESS_ENTER)
        toolbar_sizer.Add(self.search_ctrl, 1, wx.EXPAND | wx.ALL, 5)

        self.find_next_button = wx.Button(panel, label='Find Next')
        toolbar_sizer.Add(self.find_next_button, 0, wx.ALL, 5)

        # Флаг чувствительности к регистру
        self.case_sensitive_cb = wx.CheckBox(panel, label="Match Case")
        toolbar_sizer.Add(self.case_sensitive_cb, 0, wx.ALL, 5)

        # Добавляем панель инструментов в основнойSizer
        main_sizer.Add(toolbar_sizer, 0, wx.EXPAND)

        # Текстовое поле для отображения JSON
        self.text_ctrl = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL)
        # Устанавливаем моноширинный шрифт для лучшего форматирования
        font = wx.Font(10, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        self.text_ctrl.SetFont(font)
        main_sizer.Add(self.text_ctrl, 1, wx.EXPAND | wx.ALL, 5)

        # Статусная строка
        self.CreateStatusBar()
        self.SetStatusText("Ready. Open a JSON file.")

        panel.SetSizer(main_sizer)

        # Привязка событий
        self.open_button.Bind(wx.EVT_BUTTON, self.on_open_file)
        self.Bind(wx.EVT_MENU, self.on_open_file, id=wx.ID_OPEN)
        self.search_ctrl.Bind(wx.EVT_TEXT_ENTER, self.on_search_enter)
        self.find_next_button.Bind(wx.EVT_BUTTON, self.on_find_next_click)

        # Инициализация переменных
        self.file_path = None
        self.json_content = ""
        self.search_results = []
        self.current_search_index = -1

        # Настройка горячих клавиш
        accel_entries = [
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('O'), wx.ID_OPEN),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('F'), wx.ID_FIND)
        ]
        self.SetAcceleratorTable(wx.AcceleratorTable(accel_entries))

    def on_open_file(self, event):
        """Обработчик открытия файла."""
        with wx.FileDialog(self, "Open JSON file", wildcard="JSON files (*.json)|*.json",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as fileDialog:

            if fileDialog.ShowModal() == wx.ID_CANCEL:
                return

            pathname = fileDialog.GetPath()
            logger.info(f"Opening file: {pathname}")
            self.SetStatusText(f"Loading {pathname}...")

            # Запускаем загрузку в отдельном потоке
            threading.Thread(target=self.load_json, args=(pathname,), daemon=True).start()

    def load_json(self, path):
        """Метод для загрузки и парсинга JSON в отдельном потоке."""
        try:
            start_time = time.time()
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.json_content = json.dumps(data, indent=2, ensure_ascii=False)
            load_time = time.time() - start_time
            logger.info(f"JSON loaded successfully from {path} in {load_time:.2f} seconds.")

            # Обновляем GUI в основном потоке
            wx.CallAfter(self.display_json, path)

        except json.JSONDecodeError as e:
            error_msg = f"Error decoding JSON: {e}"
            logger.error(error_msg)
            wx.CallAfter(wx.MessageBox, error_msg, "JSON Error", wx.OK | wx.ICON_ERROR, self)
            wx.CallAfter(self.SetStatusText, "Error loading JSON file.")
        except Exception as e:
            error_msg = f"Error loading file: {e}"
            logger.error(error_msg)
            wx.CallAfter(wx.MessageBox, error_msg, "File Error", wx.OK | wx.ICON_ERROR, self)
            wx.CallAfter(self.SetStatusText, "Error loading file.")

    def display_json(self, path):
        """Отображает форматированный JSON в текстовом поле."""
        self.text_ctrl.SetValue(self.json_content)
        self.file_path = path
        self.SetTitle(f"JSON Viewer - {self.file_path}")
        self.SetStatusText(f"Loaded: {self.file_path} | Size: {len(self.json_content)} chars")

        # Сбросить результаты поиска при загрузке нового файла
        self.search_results = []
        self.current_search_index = -1

    def on_search_enter(self, event):
        """Обработка нажатия Enter в поле поиска."""
        self.on_find_next_click(event)

    def on_find_next_click(self, event):
        """Поиск следующего вхождения."""
        search_text = self.search_ctrl.GetValue()
        if not search_text:
            self.text_ctrl.SetInsertionPoint(0) # Сбросить курсор
            return

        case_sensitive = self.case_sensitive_cb.GetValue()

        # Если это новый текст поиска, или результаты пусты, инициируем новый поиск
        if self.search_results == [] or search_text != self.current_search_text:
            self.current_search_text = search_text
            self.find_all_occurrences(search_text, case_sensitive)

        if self.search_results:
            # Перейти к следующему результату
            self.current_search_index = (self.current_search_index + 1) % len(self.search_results)
            start_pos, end_pos = self.search_results[self.current_search_index]
            self.text_ctrl.SetSelection(start_pos, end_pos)
            self.text_ctrl.ShowPosition(start_pos) # Прокрутить к позиции
            self.SetStatusText(f"Found: {self.current_search_index + 1} of {len(self.search_results)}")
        else:
            self.SetStatusText("Not found")

    def find_all_occurrences(self, search_text, case_sensitive):
        """Находит все вхождения текста в содержимом."""
        self.search_results = []
        content = self.text_ctrl.GetValue()
        if not content or not search_text:
            return

        # Подготовить строку для поиска
        search_str = search_text
        content_to_search = content
        if not case_sensitive:
            search_str = search_str.lower()
            content_to_search = content_to_search.lower()

        start = 0
        while True:
            pos = content_to_search.find(search_str, start)
            if pos == -1:
                break
            self.search_results.append((pos, pos + len(search_text)))
            start = pos + 1

        logger.debug(f"Found {len(self.search_results)} occurrences for '{search_text}'")
