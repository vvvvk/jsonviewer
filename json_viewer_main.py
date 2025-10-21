import wx
from loguru import logger
import sys
import os
from json_viewer_gui import JsonViewerFrame

# Настройка loguru
logger.add(sys.stdout, format="{time} {level} {message}", level="INFO")
# Опционально: логирование в файл
# logger.add("json_viewer.log", rotation="10 MB", level="DEBUG")


class JsonViewerApp(wx.App):
    def OnInit(self):
        # Проверяем, передан ли файл как аргумент командной строки
        file_to_open = None
        if len(sys.argv) > 1:
            potential_file = sys.argv[1]
            if os.path.isfile(potential_file) and potential_file.lower().endswith('.json'):
                file_to_open = potential_file

        frame = JsonViewerFrame(None)
        frame.Show()

        if file_to_open:
            # Используем wx.CallAfter для вызова метода GUI из основного потока после его инициализации
            wx.CallAfter(frame.load_json, file_to_open)

        return True


def main():
    app = JsonViewerApp()
    app.MainLoop()


if __name__ == '__main__':
    main()