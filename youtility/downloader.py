import json
import os
import random
import subprocess
import threading
import sys
import yt_dlp
from yt_dlp.utils import DownloadError
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGroupBox, QComboBox, QFileDialog, QHBoxLayout, \
    QSpacerItem, QLabel, QListWidgetItem, QProgressBar
from qfluentwidgets import (LineEdit,
                            StrongBodyLabel, MessageBox, CheckBox, ListWidget, PushButton, PrimaryPushButton, ComboBox, ProgressBar)

from consts import msgs, extension
from sponsorblock import DEFAULT_CATEGORIES, SponsorBlockOptionsWidget, sponsorblock_postprocessors

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "resources", "misc", "config.json"), "r") as themes_file:
    _themes = json.load(themes_file)

theme_color = _themes["theme"]
progressive = _themes["progressive"]
sb_mode = _themes.get("sb_mode", "off")
sb_categories = _themes.get("sb_categories", DEFAULT_CATEGORIES)
sb_enabled = _themes.get("sb_enabled", False)


class DownloaderThread(QThread):
    download_finished = pyqtSignal()
    download_error = pyqtSignal(str)
    progress_update = pyqtSignal(int)

    def __init__(self, link, quality, download_captions, copy_thumbnail_link, dwnld_list_widget, quality_menu,
                 loading_label, main_window, save_path, mp3_only, audio_format, filename, caption_list=None,
                 folder_path=None, sb_mode="off", sb_categories=None):
        super().__init__()
        self.link = link
        self.quality = quality
        self.download_captions = download_captions
        self.copy_thumbnail_link = copy_thumbnail_link
        self.caption_list = caption_list
        self.download_list_widget = dwnld_list_widget
        self.quality_menu = quality_menu
        self.loading_label = loading_label
        self.folder_path = folder_path
        self.save_path = save_path
        self.main_window = main_window
        self.mp3_only = mp3_only
        self.audio_format = audio_format
        self.file_size = 0
        self.filename = filename
        self.sb_mode = sb_mode
        self.sb_categories = DEFAULT_CATEGORIES if sb_categories is None else sb_categories

    def run(self):
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'noplaylist': True}) as ydl:
            info = ydl.extract_info(self.link, download=False)
        title = info.get('title', 'Untitled')
        self.list_item = QListWidgetItem("Downloading: " + title)
        self.download_list_widget.addItem(self.list_item)

        yt_opts = {
            'quiet': True,
            'no_warnings': True,
            'noplaylist': True,
            'progress_hooks': [self._progress_hook],
        }

        if not self.mp3_only:
            height = self.quality.rstrip('p') if self.quality else None
            if height and height.isdigit():
                yt_opts['format'] = f'bestvideo[height<={height}]+bestaudio/best[height<={height}]/best'
            else:
                yt_opts['format'] = 'best'
            yt_opts['outtmpl'] = (
                os.path.join(self.save_path, '%(title)s.%(ext)s')
                if os.path.isdir(self.save_path)
                else self.save_path
            )
        else:
            codec = self.audio_format.lower() if self.audio_format else 'mp3'
            yt_opts['format'] = 'bestaudio/best'
            yt_opts['outtmpl'] = os.path.join(self.save_path, self.filename + '.%(ext)s')
            yt_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': codec,
            }]

        sponsorblock_pps = sponsorblock_postprocessors(self.sb_mode, self.sb_categories)
        if sponsorblock_pps:
            yt_opts.setdefault('postprocessors', []).extend(sponsorblock_pps)

        if self.download_captions and hasattr(self, 'caption_list'):
            lang_get = self.caption_list.currentText()
            subtitles = info.get('subtitles') or info.get('automatic_captions') or {}
            lang = next(
                (code for code, entries in subtitles.items()
                 if entries and entries[0].get('name', code) == lang_get),
                lang_get,
            )
            yt_opts['writesubtitles'] = True
            yt_opts['writeautomaticsub'] = True
            yt_opts['subtitleslangs'] = [lang]

        try:
            with yt_dlp.YoutubeDL(yt_opts) as ydl:
                return_code = ydl.download([self.link])
                if return_code:
                    raise DownloadError(f"yt-dlp failed with exit code {return_code}")
            self.download_finished.emit()
            self.list_item.setText((title + " - Downloaded"))
        except Exception as e:
            self.list_item.setText((title + f" - Failed: {e}"))
            self.download_error.emit(str(e))

    def _progress_hook(self, d):
        if d.get('status') == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate')
            downloaded = d.get('downloaded_bytes', 0)
            if total:
                percent = int((downloaded / total) * 100)
                self.progress_update.emit(percent)


class QualityFetchThread(QThread):
    qualities_ready = pyqtSignal(list, str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'noplaylist': True}) as ydl:
                info = ydl.extract_info(self.url, download=False)
            title = info.get('title', 'Untitled')
            resolutions = sorted(
                {f"{f['height']}p" for f in info.get('formats', []) if f.get('height')},
                key=lambda r: int(r[:-1]),
            )
            self.qualities_ready.emit(resolutions, title)
        except Exception as e:
            print(f"Error fetching qualities: {e}")


class YoutubeVideo(QWidget):
    def __init__(self):
        super().__init__()

        spacer_item_small = QSpacerItem(0, 10)
        spacer_item_medium = QSpacerItem(0, 20)

        self.setObjectName("Video")
        self.audio_only_checkbox = ""

        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(24, 20, 24, 20)
        self.main_layout.setSpacing(10)
        self.main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # YouTube Link Entry
        self.link_layout = QHBoxLayout()
        self.main_layout.addLayout(self.link_layout)
        self.link_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.link_entry = LineEdit(self)
        self.link_entry.textChanged.connect(self.get_quality)
        self.link_entry.setPlaceholderText("Enter YouTube Video Link: ")
        self.link_layout.addWidget(self.link_entry)

        self.main_layout.addSpacerItem(spacer_item_small)

        # Option menu for Quality
        self.quality_layout = QHBoxLayout()
        self.options_layout = QHBoxLayout()
        self.main_layout.addLayout(self.quality_layout)
        self.main_layout.addLayout(self.options_layout)
        self.quality_menu = ComboBox()
        self.quality_menu.setPlaceholderText("Video Quality (Enter link to view)")
        # self.quality_menu.addItems(["2160p", "1440p", "1080p", "720p", "480p", "360p", "240p", "144p"])
        self.quality_layout.addWidget(self.quality_menu)

        self.options_layout.addSpacerItem(spacer_item_medium)
        self.thumbnail_url_checkbox = CheckBox('Copy Thumbnail Link', self)

        self.audio_only_checkbox = CheckBox('Download Audio Only', self)
        self.audio_only_checkbox.stateChanged.connect(self.update_audio_format)

        self.captions_checkbox = CheckBox('Download Captions', self)
        self.captions_checkbox.stateChanged.connect(self.trigger_captions_list)

        self.options_group = QGroupBox("Additional Options")
        self.options_group_layout = QVBoxLayout(self.options_group)
        self.options_group_layout.addWidget(self.captions_checkbox)
        self.options_group_layout.addWidget(self.audio_only_checkbox)
        self.options_group_layout.addWidget(self.thumbnail_url_checkbox)
        self.options_group_layout.addSpacerItem(spacer_item_medium)
        self.options_layout.addWidget(self.options_group)
        self.sponsorblock_options = SponsorBlockOptionsWidget(
            sb_mode, sb_categories, self, enabled=sb_enabled)
        self.options_layout.addWidget(self.sponsorblock_options, 0, Qt.AlignmentFlag.AlignTop)

        self.main_layout.addSpacerItem(spacer_item_small)

        self.captions_layout = QHBoxLayout()
        self.captions_layout.addSpacerItem(spacer_item_medium)
        self.main_layout.addLayout(self.captions_layout)

        # Download Button
        self.button_layout = QHBoxLayout()
        self.main_layout.addLayout(self.button_layout)
        self.button_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.download_button = PrimaryPushButton()
        self.download_button.setText("Download")
        self.download_button.clicked.connect(self.download)
        self.button_layout.addWidget(self.download_button)

        # GIF Loading Screen
        self.gif_layout = QHBoxLayout()
        self.main_layout.addLayout(self.gif_layout)
        self.loading_label = QLabel()
        self.main_layout.addWidget(self.loading_label)

        # Progress Bar
        self.progress_bar = ProgressBar(self)
        self.main_layout.addWidget(self.progress_bar)
        self.progress_bar.hide()  # Initially hide the progress bar

        # Progress Area
        self.count_layout = QHBoxLayout()
        # Create a QListWidget to display downloading status
        self.download_list_widget = ListWidget()
        self.count_layout.addWidget(self.download_list_widget)
        self.main_layout.addLayout(self.count_layout)

        self.setLayout(self.main_layout)
        self.caption_list = None  # Define the caption_list attribute

    def update_audio_format(self):
        audio_formats = ["MP3", "FLAC"]
        if self.audio_only_checkbox.isChecked():
            self.audio_format_select = ComboBox()
            self.audio_format_select.addItems(audio_formats)
            self.options_group_layout.addWidget(self.audio_format_select)
        else:
            self.audio_format_select.hide()

    def get_quality(self):
        url = self.link_entry.text().strip()
        if not url.startswith(('http://', 'https://')):
            return
        self._quality_thread = QualityFetchThread(url)
        self._quality_thread.qualities_ready.connect(self._on_qualities_ready)
        self._quality_thread.start()

    def _on_qualities_ready(self, resolutions, title):
        self._video_title = title
        self.quality_menu.clear()
        for res in resolutions:
            self.quality_menu.addItem(res)
        if "360p" in resolutions:
            self.quality_menu.setCurrentText("360p")

    def trigger_captions_list(self):
        def trigger_captions():
            if self.captions_checkbox.isChecked():
                link = self.link_entry.text()
                if link == "":
                    msg = random.choice(msgs)
                    w = MessageBox(
                        'No URL Found',
                        msg,
                        self
                    )
                    self.captions_checkbox.setChecked(False)
                    w.yesButton.setText('Alright Genius 🤓')
                    w.cancelButton.setText('Yeah let me try again 🤝')

                    if w.exec():
                        pass

                else:
                    try:
                        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
                            info = ydl.extract_info(link, download=False)
                        captions = info.get('subtitles') or info.get('automatic_captions') or {}
                        language_names = []
                        for code, entries in captions.items():
                            name = entries[0].get('name', code) if entries else code
                            if name not in language_names:
                                language_names.append(name)

                        self.caption_label = StrongBodyLabel('Caption Language', self)
                        self.captions_layout.addWidget(self.caption_label)
                        self.caption_list = ComboBox()
                        self.caption_list.addItems(language_names)
                        self.captions_layout.addWidget(self.caption_list)

                    except (DownloadError, Exception):
                        pass

            else:
                self.caption_list.hide()
                self.caption_label.hide()

        thread = threading.Thread(target=trigger_captions)
        thread.start()

    def download(self):
        link = self.link_entry.text()
        quality = self.quality_menu.currentText()
        download_captions = self.captions_checkbox.isChecked()
        copy_thumbnail_link = self.thumbnail_url_checkbox.isChecked()
        mp3_only = ""
        audio_format = "MP3"
        if self.audio_only_checkbox.isChecked():
            mp3_only = True
            audio_format = self.audio_format_select.currentText()
        else:
            mp3_only = False
        title = getattr(self, '_video_title', 'Untitled')

        # Open file dialog to get save path
        save_path, _ = QFileDialog.getSaveFileName(self, "Save file", title)
        if not save_path:
            return

        # Extract filename from save_path
        filename = os.path.basename(save_path)
        filename_without_extension, _ = os.path.splitext(filename)

        self.downloader_thread = DownloaderThread(
            link=link,
            quality=quality,
            download_captions=download_captions,
            copy_thumbnail_link=copy_thumbnail_link,
            save_path=os.path.dirname(save_path),  # Pass the directory path here
            filename=filename_without_extension,  # Pass the filename without extension
            loading_label=self.loading_label,
            dwnld_list_widget=self.download_list_widget,
            quality_menu=self.quality_menu,
            main_window=self,
            caption_list=self.caption_list,
            mp3_only=mp3_only,
            audio_format=audio_format,
            sb_mode=self.sponsorblock_options.download_mode(),
            sb_categories=self.sponsorblock_options.selected_categories()
        )
        self.downloader_thread.download_finished.connect(self.show_download_finished_message)
        self.downloader_thread.download_error.connect(self._on_download_error)
        self.downloader_thread.progress_update.connect(self.update_progress_bar)
        self.progress_bar.show()
        self.downloader_thread.start()

    def show_download_finished_message(self):
        self.loading_label.setText("Download Finished")
        #self.progress_bar.hide()

    def update_progress_bar(self, percent):
        self.progress_bar.setValue(percent)

    def _on_download_error(self, error_msg):
        import re
        clean_msg = re.sub(r'\x1b\[[0-9;]*m', '', error_msg)
        self.loading_label.setText("Download Failed")
        w = MessageBox('Download Error', clean_msg, self)
        w.yesButton.setText('OK')
        w.cancelButton.hide()
        w.exec()