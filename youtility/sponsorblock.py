from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget
from qfluentwidgets import CheckBox, ComboBox


UNREMOVABLE = {"poi_highlight", "chapter"}
DEFAULT_CATEGORIES = ["sponsor", "selfpromo", "interaction"]
SPONSORBLOCK_CATEGORIES = [
    ("sponsor", "Paid promotion"),
    ("selfpromo", "Self-promotion"),
    ("interaction", "Like/subscribe reminders"),
    ("intro", "Intro"),
    ("outro", "Endcards and credits"),
    ("preview", "Preview or recap"),
    ("filler", "Filler tangent"),
    ("hook", "Hook or greetings"),
    ("music_offtopic", "Non-music section"),
    ("poi_highlight", "Highlight point (mark only)"),
    ("chapter", "Community chapters (mark only)"),
]


class SponsorBlockOptionsWidget(QWidget):
    def __init__(self, mode="off", categories=None, parent=None, enabled=False):
        super().__init__(parent)
        selected_categories = set(DEFAULT_CATEGORIES if categories is None else categories)

        self.group_box = QGroupBox("SponsorBlock", self)
        self.group_box.setCheckable(True)
        self.group_box.setChecked(enabled)

        self.toggle_button = QToolButton(self)
        self.toggle_button.setText("Options")
        self.toggle_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_button.setCheckable(True)
        self.toggle_button.toggled.connect(self._set_expanded)

        self.details = QWidget(self)
        details_layout = QVBoxLayout(self.details)
        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("Mode:", self.details))
        self.mode_combo = ComboBox()
        self.mode_combo.addItems(["off", "mark", "remove"])
        self.mode_combo.setCurrentText(mode)
        mode_layout.addWidget(self.mode_combo)
        details_layout.addLayout(mode_layout)
        if enabled and self.mode_combo.currentText() == "off":
            self.mode_combo.setCurrentText("mark")

        categories_layout = QHBoxLayout()
        self.category_checkboxes = {}
        midpoint = (len(SPONSORBLOCK_CATEGORIES) + 1) // 2
        for column_categories in (
                SPONSORBLOCK_CATEGORIES[:midpoint], SPONSORBLOCK_CATEGORIES[midpoint:]):
            column_layout = QVBoxLayout()
            for category, label in column_categories:
                checkbox = CheckBox(label, self.details)
                checkbox.setChecked(category in selected_categories)
                column_layout.addWidget(checkbox)
                self.category_checkboxes[category] = checkbox
            categories_layout.addLayout(column_layout)
        details_layout.addLayout(categories_layout)

        group_layout = QVBoxLayout(self.group_box)
        group_layout.addWidget(self.toggle_button)
        group_layout.addWidget(self.details)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.group_box)
        self.group_box.toggled.connect(self._on_enabled_changed)
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        self._set_expanded(False)

    def _on_enabled_changed(self, enabled):
        if enabled and self.current_mode() == "off":
            self.mode_combo.setCurrentText("mark")
        elif not enabled:
            self.toggle_button.setChecked(False)

    def _on_mode_changed(self, mode):
        if mode == "off" and self.is_enabled():
            self.group_box.setChecked(False)
        elif mode != "off" and not self.is_enabled():
            self.group_box.setChecked(True)

    def _set_expanded(self, expanded):
        self.toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.details.setVisible(expanded)

    def current_mode(self):
        return self.mode_combo.currentText()

    def is_enabled(self):
        return self.group_box.isChecked()

    def download_mode(self):
        return self.current_mode() if self.is_enabled() else "off"

    def selected_categories(self):
        return [
            category
            for category, checkbox in self.category_checkboxes.items()
            if checkbox.isChecked()
        ]


def sponsorblock_postprocessors(mode, categories):
    """Build yt-dlp postprocessors for SponsorBlock."""
    categories = set(categories)
    if mode == "remove":
        categories -= UNREMOVABLE
    if mode == "off" or not categories:
        return []

    postprocessors = [
        {"key": "SponsorBlock", "categories": categories, "when": "after_filter"},
        {
            "key": "ModifyChapters",
            "remove_sponsor_segments": categories if mode == "remove" else set(),
        },
        {"key": "FFmpegMetadata", "add_chapters": True, "add_metadata": False},
    ]
    return postprocessors
