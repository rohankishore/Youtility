import json
import os
import random
import re
import subprocess

import yt_dlp
from yt_dlp.utils import DownloadError
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QMovie
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGroupBox, QComboBox, QFileDialog, QHBoxLayout, \
    QSpacerItem, QLabel, QListWidgetItem, QMessageBox
from qfluentwidgets import (LineEdit,
                            CheckBox, ListWidget, TextEdit, PushButton, PrimaryPushButton, ComboBox)
from sponsorblock import DEFAULT_CATEGORIES, SponsorBlockOptionsWidget, sponsorblock_postprocessors

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(BASE_DIR, "resources", "misc", "config.json"), "r") as themes_file:
    _themes = json.load(themes_file)

progressive = _themes["progressive"]
sb_mode = _themes.get("sb_mode", "off")
sb_categories = _themes.get("sb_categories", DEFAULT_CATEGORIES)
sb_enabled = _themes.get("sb_enabled", False)


class DownloaderThread(QThread):
    download_finished = pyqtSignal()
    download_error = pyqtSignal(str)

    def __init__(self, link, quality, dwnld_list_widget, quality_menu,
                 loading_label, main_window, save_path, progress_text, mp3_only, filename, audio_format, folder_path=None,
                 copy_thumbnail_link=None, selected_indices=None, sb_mode="off", sb_categories=None):
        super().__init__()
        self.link = link
        self.quality = quality
        self.copy_thumbnail_link = copy_thumbnail_link
        self.download_list_widget = dwnld_list_widget
        self.quality_menu = quality_menu
        self.loading_label = loading_label
        self.folder_path = folder_path
        self.save_path = save_path
        self.progress_textbox = progress_text
        self.main_window = main_window
        self.mp3_only = mp3_only
        self.audio_format = audio_format
        self.filename = filename
        self.selected_indices = selected_indices
        self.sb_mode = sb_mode
        self.sb_categories = DEFAULT_CATEGORIES if sb_categories is None else sb_categories

    def run(self):
        def get_gif():
            gifs = ["loading.gif", "loading_2.gif"]
            gif = random.choice(gifs)
            gif_path = "resources/misc/" + gif
            return gif_path

        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_movie = QMovie(get_gif())
        self.loading_label.setMovie(self.loading_movie)

        try:
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'extract_flat': True}) as ydl:
                info = ydl.extract_info(self.link, download=False)
        except Exception as e:
            self.download_error.emit(str(e))
            return
        title = info.get('title', 'Untitled')
        self.list_item = QListWidgetItem("Downloading: " + title)
        self.download_list_widget.addItem(self.list_item)

        entries = info.get('entries') or []
        for index, entry in enumerate(entries):
            if not entry or (self.selected_indices is not None and index not in self.selected_indices):
                continue
            video_url = entry.get('url') or entry.get('webpage_url')
            video_title = entry.get('title', 'Untitled')
            if not video_url:
                continue

            yt_opts = {
                'quiet': True,
                'no_warnings': True,
                'outtmpl': os.path.join(self.save_path, '%(title)s.%(ext)s'),
            }

            if not self.mp3_only:
                self.progress_textbox.append(f'Downloading: {video_title} with URL: {video_url}')
                self.progress_textbox.append("\n")
                height = self.quality.rstrip('p') if self.quality else None
                if height and height.isdigit():
                    yt_opts['format'] = f'bestvideo[height<={height}]+bestaudio/best[height<={height}]/best'
                else:
                    yt_opts['format'] = 'best'
            else:
                self.progress_textbox.append(f'Downloading: {video_title} -audio with URL: {video_url}')
                self.progress_textbox.append("\n")
                codec = self.audio_format.lower() if self.audio_format else 'mp3'
                yt_opts['format'] = 'bestaudio/best'
                yt_opts['postprocessors'] = [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': codec,
                }]

            sponsorblock_pps = sponsorblock_postprocessors(self.sb_mode, self.sb_categories)
            if sponsorblock_pps:
                yt_opts.setdefault('postprocessors', []).extend(sponsorblock_pps)

            try:
                with yt_dlp.YoutubeDL(yt_opts) as ydl:
                    return_code = ydl.download([video_url])
                    if return_code:
                        raise DownloadError(f"yt-dlp failed with exit code {return_code}")
            except Exception as e:
                self.list_item.setText(title + f" - Failed: {e}")
                self.download_error.emit(str(e))
                return

            self.progress_textbox.append(f'Downloaded: {video_title}')

        self.download_finished.emit()
        self.list_item.setText((title + " - Downloaded"))


class QualityFetchThread(QThread):
    qualities_ready = pyqtSignal(list, str, str)
    playlist_ready = pyqtSignal(list, str)
    fetch_error = pyqtSignal(str, str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            with yt_dlp.YoutubeDL({
                    'quiet': True, 'no_warnings': True, 'extract_flat': 'in_playlist'}) as ydl:
                info = ydl.extract_info(self.url, download=False)
            title = info.get('title', 'Untitled')
            resolutions = sorted(
                {f"{f['height']}p" for f in info.get('formats', []) if f.get('height')},
                key=lambda r: int(r[:-1]),
            )
            self.qualities_ready.emit(resolutions, title, self.url)
            videos = [
                (index, entry.get('title', 'Untitled'))
                for index, entry in enumerate(info.get('entries') or [])
                if entry
            ]
            self.playlist_ready.emit(videos, self.url)
        except Exception as e:
            self.fetch_error.emit(str(e), self.url)


class YoutubePlaylist(QWidget):
    def __init__(self):
        super().__init__()

        spacer_item_small = QSpacerItem(0, 10)
        spacer_item_medium = QSpacerItem(0, 20)

        self.setObjectName("Playlist")
        self.audio_format_choice = ComboBox()

        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(24, 20, 24, 20)
        self.main_layout.setSpacing(10)
        self.main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # YouTube Link Entry
        self.link_layout = QHBoxLayout()
        self.main_layout.addLayout(self.link_layout)
        self.link_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.link_entry = LineEdit(self)
        self._quality_threads = []
        self._quality_timer = QTimer(self)
        self._quality_timer.setSingleShot(True)
        self._quality_timer.timeout.connect(self._fetch_quality)
        self.link_entry.textChanged.connect(self.get_quality)
        self.link_entry.setPlaceholderText("Enter YouTube Playlist Link: ")
        self.link_layout.addWidget(self.link_entry)

        self.video_selection_group = QGroupBox("Select videos to download")
        self.video_selection_list = ListWidget()
        self.video_selection_list.setMinimumHeight(220)
        self.video_selection_list.setMaximumHeight(260)
        self.video_selection_list.hide()
        self.video_selection_status = QLabel("Loading playlist videos...", self.video_selection_group)
        self.video_selection_status.setWordWrap(True)
        video_selection_layout = QVBoxLayout(self.video_selection_group)
        video_selection_layout.addWidget(self.video_selection_status)
        video_selection_layout.addWidget(self.video_selection_list)
        self.video_selection_group.hide()
        self.main_layout.addWidget(self.video_selection_group)

        self.main_layout.addSpacerItem(spacer_item_small)

        # Option menu for Quality
        self.quality_layout = QHBoxLayout()
        self.options_layout = QHBoxLayout()
        self.main_layout.addLayout(self.quality_layout)
        self.main_layout.addLayout(self.options_layout)
        self.quality_menu = ComboBox()
        self.quality_menu.setPlaceholderText("Video Quality (Applies to all videos)")
        if progressive == "True":
            self.quality_menu.addItems(["720p", "480p", "360p", "240p", "144p"])
        else:
            self.quality_menu.addItems(["2160p", "1440p", "1080p", "720p", "480p", "360p", "240p", "144p"])
        self.quality_layout.addWidget(self.quality_menu)
        self.options_layout.addSpacerItem(spacer_item_medium)
        self.thumbnail_url_checkbox = CheckBox('Copy Thumbnail URL', self)
        self.audio_only_checkbox = CheckBox('Download Audio Only', self)
        self.audio_only_checkbox.stateChanged.connect(self.audio_format_init)

        self.options_group = QGroupBox("Additional Options")
        self.options_group_layout = QVBoxLayout(self.options_group)
        self.options_group_layout.addWidget(self.thumbnail_url_checkbox)
        self.options_group_layout.addWidget(self.audio_only_checkbox)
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

        self.loading_label = QLabel()
        self.main_layout.addWidget(self.loading_label)

        self.count_layout = QHBoxLayout()
        self.download_list_widget = ListWidget()
        self.download_list_text = TextEdit()
        self.download_list_text.setReadOnly(True)
        self.count_layout.addWidget(self.download_list_widget)
        self.count_layout.addWidget(self.download_list_text)
        self.main_layout.addLayout(self.count_layout)

        self.setLayout(self.main_layout)
        self.caption_list = None

    def audio_format_init(self):
        if self.audio_only_checkbox.isChecked():
            audio_formats = ["MP3", "FLAC"]
            self.audio_format_choice = ComboBox()
            self.audio_format_choice.setCurrentText(_themes["def-audio-format"])
            self.audio_format_choice.addItems(audio_formats)
            self.options_group_layout.addWidget(self.audio_format_choice)
        else:
            self.audio_format_choice.hide()

    def get_quality(self):
        url = self.link_entry.text().strip()
        if not url.startswith(('http://', 'https://')):
            self._quality_timer.stop()
            self.video_selection_list.clear()
            self.video_selection_group.hide()
            return
        self.video_selection_list.clear()
        self.video_selection_list.hide()
        self.video_selection_status.setText("Loading playlist videos...")
        self.video_selection_status.show()
        self.video_selection_group.setTitle("Playlist Videos")
        self.video_selection_group.show()
        self._quality_timer.start(500)

    def _fetch_quality(self):
        url = self.link_entry.text().strip()
        if not url.startswith(('http://', 'https://')):
            return
        thread = QualityFetchThread(url)
        self._quality_threads.append(thread)
        thread.qualities_ready.connect(self._on_qualities_ready)
        thread.playlist_ready.connect(self._on_playlist_ready)
        thread.fetch_error.connect(self._on_playlist_fetch_error)
        thread.finished.connect(self._forget_quality_thread)
        thread.start()

    def _forget_quality_thread(self):
        thread = self.sender()
        if thread in self._quality_threads:
            self._quality_threads.remove(thread)

    def _on_qualities_ready(self, resolutions, title, url):
        if url != self.link_entry.text().strip():
            return
        self._playlist_title = title
        self.quality_menu.clear()
        for res in resolutions:
            self.quality_menu.addItem(res)
        if "360p" in resolutions:
            self.quality_menu.setCurrentText("360p")

    def _on_playlist_ready(self, videos, url):
        if url != self.link_entry.text().strip():
            return

        self.video_selection_list.clear()
        for index, title in videos:
            item = QListWidgetItem(title)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.video_selection_list.addItem(item)

        if videos:
            self.video_selection_group.setTitle(f"Select videos to download ({len(videos)})")
            self.video_selection_status.hide()
            self.video_selection_list.show()
        else:
            self.video_selection_group.setTitle("Playlist Videos")
            self.video_selection_status.setText(
                "No playlist videos found. Check that the link is a playlist."
            )
            self.video_selection_status.show()
            self.video_selection_list.hide()

    def _on_playlist_fetch_error(self, error, url):
        if url != self.link_entry.text().strip():
            return
        self.video_selection_list.clear()
        self.video_selection_list.hide()
        self.video_selection_status.setText(f"Could not load playlist videos: {error}")
        self.video_selection_status.show()
        self.video_selection_group.show()

    def download(self):
        link = self.link_entry.text()
        selected_indices = None
        if not self.video_selection_group.isHidden():
            selected_indices = {
                self.video_selection_list.item(row).data(Qt.ItemDataRole.UserRole)
                for row in range(self.video_selection_list.count())
                if self.video_selection_list.item(row).checkState() == Qt.CheckState.Checked
            }
            if not selected_indices:
                QMessageBox.warning(self, "No videos selected", "Select at least one video to download.")
                return

        quality = self.quality_menu.currentText()
        mp3_only = ""
        if self.audio_only_checkbox.isChecked():
            mp3_only = True
        else:
            mp3_only = False

        title = getattr(self, '_playlist_title', 'Untitled')

        audio_format = self.audio_format_choice.currentText()
        save_path, _ = QFileDialog.getSaveFileName(self, "Save file", title)
        filename = os.path.basename(save_path)
        filename_without_extension, _ = os.path.splitext(filename)

        self.downloader_thread = DownloaderThread(
            link=link,
            quality=quality,
            save_path=save_path,  # Pass the save path here
            loading_label=self.loading_label,
            dwnld_list_widget=self.download_list_widget,
            quality_menu=self.quality_menu,
            main_window=self,
            progress_text=self.download_list_text,
            mp3_only=mp3_only,
            audio_format=audio_format,
            filename=filename_without_extension,
            selected_indices=selected_indices,
            sb_mode=self.sponsorblock_options.download_mode(),
            sb_categories=self.sponsorblock_options.selected_categories()
        )
        self.downloader_thread.download_finished.connect(self.show_download_finished_message)
        self.downloader_thread.download_error.connect(self._on_download_error)
        self.downloader_thread.start()

    def show_download_finished_message(self):
        self.loading_label.hide()

    def _on_download_error(self, error_msg):
        self.loading_label.setText("Download Failed")
        QMessageBox.warning(self, "Download Error", error_msg)
