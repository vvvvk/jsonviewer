import wx
import wx.dataview as dv  # Для TreeListCtrl
import json
import threading
import time
from loguru import logger


class JsonViewerFrame(wx.Frame):
    def __init__(self, *args, **kw):
        super(JsonViewerFrame, self).__init__(*args, **kw)

        self.SetTitle("JSON Viewer (Tree)")
        self.SetSize(1000, 700)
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

        # TreeListCtrl для отображения JSON как дерева
        self.tree_ctrl = dv.TreeListCtrl(panel, style=wx.BORDER_THEME | dv.TL_DEFAULT_STYLE)
        self.tree_ctrl.AppendColumn("Key", width=200)
        self.tree_ctrl.AppendColumn("Value", width=600)

        main_sizer.Add(self.tree_ctrl, 1, wx.EXPAND | wx.ALL, 5)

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
        self.json_data = None       # Хранит оригинальный Python-объект
        self.search_results = []
        self.current_search_index = -1
        self.all_items_list = []    # Список всех элементов для быстрого поиска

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

            # Запускаем загрузку и построение дерева в основном потоке, но с обновлениями интерфейса
            self.load_and_build_tree(pathname)

    def load_and_build_tree(self, path):
        """Загружает JSON и строит дерево."""
        try:
            start_time = time.time()
            with open(path, 'r', encoding='utf-8') as f:
                self.json_data = json.load(f)
            load_time = time.time() - start_time
            logger.info(f"JSON loaded successfully from {path} in {load_time:.2f} seconds.")

            # Очищаем старое дерево и список элементов
            self.tree_ctrl.DeleteAllItems()
            self.all_items_list = []

            # Получаем корневой элемент (обычно это просто контейнер)
            root_item = self.tree_ctrl.GetRootItem()
            if not root_item.IsOk():
                # Создаем фиктивный корневой элемент, чтобы можно было добавлять дочерние
                root_item = self.tree_ctrl.AddRoot("Root")
                self.tree_ctrl.SetItemText(root_item, 1, "") # Значение корня пустое

            # Рекурсивно заполняем дерево
            self.populate_tree(self.json_data, root_item)

            # Сворачиваем корень, если он не нужен
            self.tree_ctrl.Collapse(root_item)

            self.file_path = path
            self.SetTitle(f"JSON Viewer - {self.file_path}")
            self.SetStatusText(f"Loaded: {self.file_path} | Items: {len(self.all_items_list)}")

            # Сбросить результаты поиска при загрузке нового файла
            self.search_results = []
            self.current_search_index = -1
            self.current_search_text = ""

        except json.JSONDecodeError as e:
            error_msg = f"Error decoding JSON: {e}"
            logger.error(error_msg)
            wx.MessageBox(error_msg, "JSON Error", wx.OK | wx.ICON_ERROR, self)
            self.SetStatusText("Error loading JSON file.")
        except Exception as e:
            error_msg = f"Error loading file: {e}"
            logger.error(error_msg)
            wx.MessageBox(error_msg, "File Error", wx.OK | wx.ICON_ERROR, self)
            self.SetStatusText("Error loading file.")

    def populate_tree(self, data, parent_item):
        """Рекурсивно заполняет TreeListCtrl данными."""
        if isinstance(data, dict):
            for key, value in data.items():
                # Добавляем узел для ключа-значения
                item = self.tree_ctrl.AppendItem(parent_item, key)
                # Если значение простое, выводим его в колонке "Value"
                if isinstance(value, (str, int, float, bool)) or value is None:
                    self.tree_ctrl.SetItemText(item, 1, str(value))
                else:
                    # Если значение сложное (dict/list), выводим тип
                    self.tree_ctrl.SetItemText(item, 1, f"<{type(value).__name__}>")
                    # Рекурсивно добавляем дочерние элементы
                    self.populate_tree(value, item)
                self.all_items_list.append(item)

        elif isinstance(data, list):
            for i, value in enumerate(data):
                # Используем индекс как "ключ"
                key_str = f"[{i}]"
                item = self.tree_ctrl.AppendItem(parent_item, key_str)
                if isinstance(value, (str, int, float, bool)) or value is None:
                    self.tree_ctrl.SetItemText(item, 1, str(value))
                else:
                    self.tree_ctrl.SetItemText(item, 1, f"<{type(value).__name__}>")
                    self.populate_tree(value, item)
                self.all_items_list.append(item)
        # Для простых значений на верхнем уровне (хотя в JSON корень обычно dict или list)
        else:
            item = self.tree_ctrl.AppendItem(parent_item, "root_value")
            self.tree_ctrl.SetItemText(item, 1, str(data))
            self.all_items_list.append(item)

    def on_search_enter(self, event):
        """Обработка нажатия Enter в поле поиска."""
        self.on_find_next_click(event)

    def on_find_next_click(self, event):
        """Поиск следующего вхождения."""
        search_text = self.search_ctrl.GetValue()
        if not search_text:
            # Сбросить выделение, если поле пустое
            self.tree_ctrl.Unselect()
            self.current_search_index = -1
            self.search_results = []
            return

        case_sensitive = self.case_sensitive_cb.GetValue()

        # Если это новый текст поиска, инициируем новый поиск
        if search_text != self.current_search_text:
            self.current_search_text = search_text
            self.find_all_occurrences_in_tree(search_text, case_sensitive)

        if self.search_results:
            # Перейти к следующему результату
            self.current_search_index = (self.current_search_index + 1) % len(self.search_results)
            found_item = self.search_results[self.current_search_index]
            # Разворачиваем все родительские узлы
            self.expand_item_to_root(found_item)
            # Выделяем и прокручиваем к найденному элементу
            self.tree_ctrl.Select(found_item)
            self.tree_ctrl.EnsureVisible(found_item)
            self.SetStatusText(f"Found: {self.current_search_index + 1} of {len(self.search_results)}")
        else:
            self.SetStatusText("Not found")
            self.tree_ctrl.Unselect()

    def find_all_occurrences_in_tree(self, search_text, case_sensitive):
        """Находит все вхождения текста в ключах и значениях дерева."""
        self.search_results = []
        search_str = search_text if case_sensitive else search_text.lower()

        for item in self.all_items_list:
            # Получаем текст ключа и значения
            key_text = self.tree_ctrl.GetItemText(item, 0)
            value_text = self.tree_ctrl.GetItemText(item, 1)

            search_key = key_text if case_sensitive else key_text.lower()
            search_val = value_text if case_sensitive else value_text.lower()

            # Проверяем, содержится ли искомый текст в ключе или значении
            if search_str in search_key or search_str in search_val:
                self.search_results.append(item)

        logger.debug(f"Found {len(self.search_results)} matching items for '{search_text}'")

    def expand_item_to_root(self, item):
        """Рекурсивно разворачивает элемент и всех его родителей."""
        parent = self.tree_ctrl.GetItemParent(item)
        if parent.IsOk():
            self.expand_item_to_root(parent)    # Сначала рекурсивно вверх
        self.tree_ctrl.Expand(item)             # Потом разворачиваем текущий
