from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget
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
    def __init__(self, mode="off", categories=None, parent=None):
        super().__init__(parent)
        selected_categories = set(DEFAULT_CATEGORIES if categories is None else categories)

        self.toggle_button = QToolButton(self)
        self.toggle_button.setText("SponsorBlock")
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.toggle_button)
        layout.addWidget(self.details)
        self._set_expanded(False)

    def _set_expanded(self, expanded):
        self.toggle_button.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.details.setVisible(expanded)

    def current_mode(self):
        return self.mode_combo.currentText()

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
