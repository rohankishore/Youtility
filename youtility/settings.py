import json
import os

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QPushButton, QComboBox, QSpacerItem
from qfluentwidgets import (LineEdit, StrongBodyLabel, MessageBox, CheckBox, ComboBox)
from sponsorblock import DEFAULT_CATEGORIES

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources", "misc", "config.json")

with open(CONFIG_PATH, "r") as themes_file:
    _themes = json.load(themes_file)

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


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("Settings")
        self.initUI()

    def initUI(self):

        spacer_item_small = QSpacerItem(0, 10)
        spacer_item_medium = QSpacerItem(0, 20)

        layout = QVBoxLayout()
        layout.addStretch()

        theming_group = QGroupBox("Theming")
        theming_layout = QVBoxLayout(theming_group)
        layout.addWidget(theming_group)

        pref_group = QGroupBox("Preferences")
        pref_layout = QVBoxLayout(pref_group)
        layout.addWidget(pref_group)

        # Theme Color Label
        theme_color_label = StrongBodyLabel("Theme Color: ", self)
        theming_layout.addWidget(theme_color_label)

        # Theme Color Line Edit
        self.theme_color_line_edit = LineEdit()
        self.theme_color_line_edit.setText(_themes["theme"])
        theming_layout.addWidget(self.theme_color_line_edit)

        def_sub_format_label = StrongBodyLabel("Default Subtitle Format: ", self)
        pref_layout.addWidget(def_sub_format_label)
        self.def_sub_format = ComboBox()
        self.def_sub_format.addItems(["SRT", "XML"])
        self.def_sub_format.setCurrentText(_themes["def_sub_format"])
        pref_layout.addWidget(self.def_sub_format)

        pref_layout.addSpacerItem(spacer_item_medium)

        self.set_progressive = CheckBox()
        self.set_progressive.setText("Allow higher res downloads (audio may be missing): ")
        if _themes["progressive"] == "False":
            self.set_progressive.setChecked(True)
        else:
            pass
        pref_layout.addWidget(self.set_progressive)

        sponsorblock_group = QGroupBox("SponsorBlock", self)
        sponsorblock_layout = QVBoxLayout(sponsorblock_group)
        sponsorblock_layout.addWidget(StrongBodyLabel("Mode:", self))
        self.sb_mode = ComboBox()
        self.sb_mode.addItems(["off", "mark", "remove"])
        self.sb_mode.setCurrentText(_themes.get("sb_mode", "off"))
        sponsorblock_layout.addWidget(self.sb_mode)

        categories_layout = QHBoxLayout()
        self.sb_category_checkboxes = {}
        selected_categories = set(_themes.get("sb_categories", DEFAULT_CATEGORIES))
        midpoint = (len(SPONSORBLOCK_CATEGORIES) + 1) // 2
        for column_categories in (
                SPONSORBLOCK_CATEGORIES[:midpoint], SPONSORBLOCK_CATEGORIES[midpoint:]):
            column_layout = QVBoxLayout()
            for category, label in column_categories:
                checkbox = CheckBox(label, self)
                checkbox.setChecked(category in selected_categories)
                column_layout.addWidget(checkbox)
                self.sb_category_checkboxes[category] = checkbox
            categories_layout.addLayout(column_layout)
        sponsorblock_layout.addLayout(categories_layout)
        pref_layout.addWidget(sponsorblock_group)

        # Apply Button
        self.apply_button = QPushButton("Apply")
        self.apply_button.clicked.connect(self.save_json)
        layout.addWidget(self.apply_button)

        self.setLayout(layout)

    def save_json(self):
        progressive_state = "True"
        if self.set_progressive.isChecked():
            progressive_state = "False"
        else:
            progressive_state = "True"

        _themes["theme"] = self.theme_color_line_edit.text()
        _themes["def_sub_format"] = self.def_sub_format.currentText()
        _themes["progressive"] = progressive_state
        _themes["sb_mode"] = self.sb_mode.currentText()
        _themes["sb_categories"] = [
            category
            for category, checkbox in self.sb_category_checkboxes.items()
            if checkbox.isChecked()
        ]

        with open(CONFIG_PATH, "w") as json_file:
            json.dump(_themes, json_file)

        w = MessageBox(
            'Settings Applied!',
            "Restart Youtility to view the changes",
            self
        )
        w.yesButton.setText('Cool 🤝')
        w.cancelButton.setText('Extra Cool 😘')

        if w.exec():
            pass
