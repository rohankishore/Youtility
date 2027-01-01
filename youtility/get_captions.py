import json
import os
import random
import xml.etree.ElementTree as ET

import yt_dlp
from yt_dlp.utils import DownloadError
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QComboBox, QFileDialog, QHBoxLayout, \
    QSpacerItem, QListWidgetItem
from qfluentwidgets import (LineEdit,
                            StrongBodyLabel, MessageBox, ListWidget, PushButton, PrimaryPushButton)

from consts import msgs, extension

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "resources", "misc", "config.json"), "r") as themes_file:
    _themes = json.load(themes_file)

def_sub_format = _themes["def_sub_format"]


class CaptionsFetchThread(QThread):
    captions_ready = pyqtSignal(list)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
                info = ydl.extract_info(self.url, download=False)
            captions = info.get('subtitles') or info.get('automatic_captions') or {}
            language_names = []
            for code, entries in captions.items():
                name = entries[0].get('name', code) if entries else code
                if name not in language_names:
                    language_names.append(name)
            self.captions_ready.emit(language_names)
        except (DownloadError, Exception):
            pass


class DownloaderThread(QThread):
    download_finished = pyqtSignal()

    def __init__(self, link, dwnld_list_widget,
                 main_window, save_path, ext, caption_list=None, folder_path=None):
        super().__init__()
        self.link = link
        self.caption_list = caption_list
        self.download_list_widget = dwnld_list_widget
        self.folder_path = folder_path
        self.save_path = save_path
        self.main_window = main_window
        self.ext = ext

    def run(self):
        def get_gif():
            gifs = ["loading.gif", "loading_2.gif"]
            gif = random.choice(gifs)
            gif_path = "resources/misc/" + gif
            return gif_path

        caption_file_path = ""
        if self.ext == "XML":
            caption_file_path = os.path.join(self.save_path, "captions.xml")
        else:
            caption_file_path = os.path.join(self.save_path, "captions.srt")

        # Ensure the directory exists, create it if it doesn't
        os.makedirs(self.save_path, exist_ok=True)

        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
            info = ydl.extract_info(self.link, download=False)
        title = info.get('title', 'Untitled')

        self.list_item = QListWidgetItem("Downloading: " + title + " :Captions")
        self.download_list_widget.addItem(self.list_item)

        captions = info.get('subtitles') or info.get('automatic_captions') or {}
        lang_get = self.caption_list.currentText()
        lang = next(
            (code for code, entries in captions.items()
             if entries and entries[0].get('name', code) == lang_get),
            lang_get,
        )

        sub_format = 'srt' if self.ext == "SRT" else 'ttml/srv1/best'
        yt_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': [lang],
            'subtitlesformat': sub_format,
            'outtmpl': os.path.join(self.save_path, 'captions.%(ext)s'),
        }
        with yt_dlp.YoutubeDL(yt_opts) as ydl:
            ydl.download([self.link])

        self.download_finished.emit()
        self.list_item.setText((title + " :Captions" + " - Downloaded"))

    def convert_xml_string_to_srt(self, xml_string):
        root = ET.fromstring(xml_string)

        srt_content = ""
        count = 1
        for child in root.findall('.//p'):
            start = int(child.attrib.get('t', 0)) / 1000  # Convert milliseconds to seconds
            duration = int(child.attrib.get('d', 0)) / 1000  # Convert milliseconds to seconds

            if start != 0 and duration != 0:
                start_time = self.convert_time_format(start)
                end_time = self.convert_time_format(start + duration)

                srt_content += str(count) + '\n'
                srt_content += start_time + ' --> ' + end_time + '\n'
                srt_content += child.text.strip() + '\n\n'

                count += 1

        return srt_content.strip()

    def convert_time_format(self, seconds):
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        return "{:02d}:{:02d}:{:06.3f}".format(int(hours), int(minutes), seconds)


class CaptionWidget(QWidget):
    def __init__(self):
        super().__init__()

        spacer_item_small = QSpacerItem(0, 10)
        spacer_item_medium = QSpacerItem(0, 20)

        self.setObjectName("Captions")
        self.caption_list = None

        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(24, 20, 24, 20)
        self.main_layout.setSpacing(10)
        self.main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # YouTube Link Entry
        self.link_layout = QHBoxLayout()
        self.main_layout.addLayout(self.link_layout)
        self.link_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.link_entry = LineEdit(self)
        self.link_entry.textChanged.connect(self.trigger_captions_list)
        self.link_entry.setPlaceholderText("Enter YouTube Video Link: ")
        self.link_layout.addWidget(self.link_entry)

        self.main_layout.addSpacerItem(spacer_item_small)

        # Option menu for Quality
        self.quality_layout = QHBoxLayout()
        self.options_layout = QHBoxLayout()
        self.main_layout.addLayout(self.quality_layout)
        self.main_layout.addLayout(self.options_layout)
        self.ext_menu = QComboBox()
        self.ext_menu.addItems(["XML", "SRT"])
        self.ext_menu.setCurrentText(def_sub_format)
        self.quality_layout.addWidget(self.ext_menu)
        self.options_layout.addSpacerItem(spacer_item_medium)

        self.main_layout.addSpacerItem(spacer_item_small)

        self.captions_layout = QHBoxLayout()
        self.captions_layout.addSpacerItem(spacer_item_medium)
        self.main_layout.addLayout(self.captions_layout)

        # Download Button
        self.button_layout = QVBoxLayout()
        self.main_layout.addLayout(self.button_layout)
        self.button_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.download_button = PrimaryPushButton()
        self.download_button.setText("Download")
        self.download_button.clicked.connect(self.download)
        self.convert_captions = PushButton()
        self.convert_captions.setText("Convert Existing XML Captions to SRT")
        self.convert_captions.clicked.connect(self.convert_existing_captions)
        self.button_layout.addWidget(self.download_button)
        self.button_layout.addWidget(self.convert_captions)

        # GIF Loading Screen
        self.gif_layout = QHBoxLayout()
        self.main_layout.addLayout(self.gif_layout)

        # Progress Area
        self.count_layout = QHBoxLayout()
        # Create a QListWidget to display downloading status
        self.download_list_widget = ListWidget()
        self.count_layout.addWidget(self.download_list_widget)
        self.main_layout.addLayout(self.count_layout)

        self.setLayout(self.main_layout)
        self.caption_list = None  # Define the caption_list attribute

    def trigger_captions_list(self):
        link = self.link_entry.text()
        if link == "":
            msg = random.choice(msgs)
            w = MessageBox(
                'No URL Found',
                msg,
                self
            )
            w.yesButton.setText('Alright Genius 🤓')
            w.cancelButton.setText('Yeah let me try again 🤝')

            if w.exec():
                pass

        else:
            url = link.strip()
            if not url.startswith(('http://', 'https://')):
                return
            self._captions_thread = CaptionsFetchThread(url)
            self._captions_thread.captions_ready.connect(self._on_captions_ready)
            self._captions_thread.start()

    def _on_captions_ready(self, language_names):
        self.caption_label = StrongBodyLabel('Caption Language', self)
        self.captions_layout.addWidget(self.caption_label)
        self.caption_list = QComboBox()
        self.caption_list.addItems(language_names)
        self.captions_layout.addWidget(self.caption_list)

    def download(self):

        link = self.link_entry.text()
        ext = self.ext_menu.currentText()

        title = ""
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
                info = ydl.extract_info(link, download=False)
            title = info.get('title', 'Untitled')
        except (DownloadError, Exception):
            title = "Untitled"

        # Open file dialog to get save path
        save_path, _ = QFileDialog.getSaveFileName(self, "Save file", title)

        self.downloader_thread = DownloaderThread(
            link=link,
            save_path=save_path,  # Pass the save path here
            dwnld_list_widget=self.download_list_widget,
            main_window=self,
            caption_list=self.caption_list,
            ext=ext
        )
        # self.downloader_thread.download_finished.connect(self.show_download_finished_message)
        self.downloader_thread.start()

    def convert_xml_string_to_srt(self, xml_string):
        root = ET.fromstring(xml_string)

        srt_content = ""
        count = 1
        for child in root.findall('.//p'):
            start = int(child.attrib.get('t', 0)) / 1000  # Convert milliseconds to seconds
            duration = int(child.attrib.get('d', 0)) / 1000  # Convert milliseconds to seconds

            if start != 0 and duration != 0:
                start_time = self.convert_time_format(start)
                end_time = self.convert_time_format(start + duration)

                srt_content += str(count) + '\n'
                srt_content += start_time + ' --> ' + end_time + '\n'
                srt_content += child.text.strip() + '\n\n'

                count += 1

        return srt_content.strip()

    def convert_time_format(self, seconds):
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        return "{:02d}:{:02d}:{:06.3f}".format(int(hours), int(minutes), seconds)

    def convert_existing_captions(self):
        options = QFileDialog.Option.DontUseNativeDialog
        file_filter = ";XML Files (*.xml)"
        file_filter_save_xml = "Subtitle Files (*.srt);;"
        filename, _ = QFileDialog.getOpenFileName(self, 'Select SRT/XML File', '', file_filter, options=options)
        if filename:
            if ".xml" in filename:
                with open(filename, 'r', encoding='utf-8') as xml_file:
                    xml_string = xml_file.read()
                srt_string = self.convert_xml_string_to_srt(xml_string=xml_string)
                save_filename, _ = QFileDialog.getSaveFileName(self, 'Save File', '', file_filter_save_xml, options=options)
                if save_filename:
                    print('Selected save location:', save_filename)
                    with open((save_filename+".srt"), 'w', encoding='utf-8') as file:
                        file.write(srt_string)
                    print('SRT file created and content written.')