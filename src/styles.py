"""
Foglio di stile centralizzato (QSS) per PyExplorer Pro.
Design system basato su griglia 4px/8px, palette Slate ad alto contrasto (WCAG AA).
"""

STYLE_SHEET = """
QMainWindow, QDialog {
    background-color: #f1f5f9;
    color: #0f172a;
    font-family: "Segoe UI", "Inter", "Ubuntu", sans-serif;
    font-size: 13px;
}

/* Menu Bar & Menu */
QMenuBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
    padding: 4px 8px;
    color: #0f172a;
}
QMenuBar::item {
    padding: 6px 12px;
    border-radius: 6px;
    background: transparent;
}
QMenuBar::item:selected {
    background-color: #f1f5f9;
}
QMenu {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
    color: #0f172a;
}
QMenu::item {
    padding: 7px 20px 7px 12px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #eff6ff;
    color: #1d4ed8;
}
QMenu::separator {
    height: 1px;
    background: #e2e8f0;
    margin: 4px 8px;
}

/* Sidebar */
QFrame#Sidebar {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
}
QLabel#BrandTitle {
    color: #f8fafc;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.3px;
}
QLabel#BrandVersion {
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
}
QLabel#Title {
    color: #94a3b8;
    font-weight: 700;
    padding: 12px 16px 4px 16px;
    font-size: 11px;
    letter-spacing: 1px;
}
QFrame#SidebarDivider {
    background-color: #1e293b;
    max-height: 1px;
    margin: 4px 12px;
}
QListWidget#ProfileList {
    background: transparent;
    border: none;
    color: #e2e8f0;
    font-size: 13px;
    outline: none;
    padding: 4px 0;
}
QListWidget#ProfileList::item {
    padding: 10px 14px;
    border-radius: 8px;
    margin: 2px 10px;
}
QListWidget#ProfileList::item:hover {
    background-color: #1e293b;
    color: #ffffff;
}
QListWidget#ProfileList::item:selected {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#SidebarBtn {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
}
QPushButton#SidebarBtn:hover {
    background-color: #334155;
    border-color: #475569;
}
QPushButton#SidebarDangerBtn {
    background-color: transparent;
    color: #fca5a5;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 10px;
}
QPushButton#SidebarDangerBtn:hover {
    background-color: #7f1d1d;
    border-color: #991b1b;
    color: #ffffff;
}
QPushButton#SidebarDangerBtn:disabled {
    color: #475569;
    border-color: #1e293b;
    background-color: transparent;
}
QLabel#ConnBadge {
    color: #94a3b8;
    background-color: #1e293b;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
    font-weight: 500;
}
QLabel#ConnBadge[connected="true"] {
    color: #bbf7d0;
    background-color: #14532d;
}

/* Card & Panels */
QFrame#ConnPanel, QFrame#NavBar {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QLabel#FieldLabel {
    color: #475569;
    font-size: 11px;
    font-weight: 600;
    padding-left: 2px;
}

/* Inputs */
QLineEdit {
    padding: 7px 10px;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background-color: #ffffff;
    color: #0f172a;
    min-height: 20px;
    selection-background-color: #bfdbfe;
    selection-color: #0f172a;
}
QLineEdit:hover {
    border-color: #94a3b8;
}
QLineEdit:focus {
    border: 1.5px solid #2563eb;
    background-color: #ffffff;
}
QLineEdit#SearchInput {
    background-color: #f8fafc;
    border: 1px solid #e2e8f0;
}
QLineEdit#SearchInput:focus {
    background-color: #ffffff;
    border: 1.5px solid #2563eb;
}

/* Buttons */
QPushButton {
    padding: 8px 14px;
    border-radius: 8px;
    border: 1px solid #cbd5e1;
    background-color: #ffffff;
    color: #1e293b;
    font-weight: 600;
    min-height: 20px;
}
QPushButton:hover {
    background-color: #f8fafc;
    border-color: #94a3b8;
}
QPushButton:pressed {
    background-color: #e2e8f0;
}
QPushButton:disabled {
    background-color: #f1f5f9;
    border-color: #e2e8f0;
    color: #94a3b8;
}
QPushButton#Primary {
    background-color: #16a34a;
    border-color: #16a34a;
    color: #ffffff;
}
QPushButton#Primary:hover {
    background-color: #15803d;
    border-color: #15803d;
}
QPushButton#Warning {
    background-color: #ea580c;
    border-color: #ea580c;
    color: #ffffff;
}
QPushButton#Warning:hover {
    background-color: #c2410c;
    border-color: #c2410c;
}
QPushButton#Secondary {
    background-color: #2563eb;
    border-color: #2563eb;
    color: #ffffff;
}
QPushButton#Secondary:hover {
    background-color: #1d4ed8;
    border-color: #1d4ed8;
}
QPushButton#Danger {
    background-color: #ffffff;
    border: 1px solid #fecaca;
    color: #dc2626;
}
QPushButton#Danger:hover {
    background-color: #dc2626;
    border-color: #dc2626;
    color: #ffffff;
}
QPushButton#Primary:disabled, QPushButton#Secondary:disabled, QPushButton#Warning:disabled, QPushButton#Danger:disabled {
    background-color: #f1f5f9;
    border-color: #e2e8f0;
    color: #94a3b8;
}

/* ToolButtons & Breadcrumb */
QToolButton {
    border: 1px solid transparent;
    padding: 6px;
    border-radius: 6px;
    background: transparent;
    color: #334155;
}
QToolButton:hover {
    background-color: #f1f5f9;
    border-color: #e2e8f0;
}
QToolButton:disabled {
    color: #cbd5e1;
}
QScrollArea#BreadcrumbArea {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background-color: #f8fafc;
}
QWidget#BreadcrumbBar {
    background: transparent;
}
QToolButton#CrumbBtn {
    border: none;
    padding: 4px 8px;
    border-radius: 6px;
    background-color: transparent;
    color: #475569;
    font-weight: 500;
}
QToolButton#CrumbBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}
QToolButton#CrumbBtn[active="true"] {
    color: #0f172a;
    font-weight: 700;
    background-color: #e2e8f0;
}
QLabel#CrumbSep {
    color: #94a3b8;
    font-weight: 600;
    padding: 0 2px;
}

/* File Explorer Tree */
QTreeWidget#FileTree {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 4px;
    outline: none;
    color: #0f172a;
}
QTreeWidget#FileTree::item {
    padding: 6px 8px;
    border-radius: 6px;
    min-height: 28px;
}
QTreeWidget#FileTree::item:hover {
    background-color: #f1f5f9;
}
QTreeWidget#FileTree::item:selected {
    background-color: #dbeafe;
    color: #1e3a8a;
}
QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    font-weight: 700;
    font-size: 12px;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
}
QHeaderView::section:first {
    border-top-left-radius: 6px;
}
QHeaderView::section:last {
    border-top-right-radius: 6px;
}

/* Text Editor & Status Bar */
QPlainTextEdit {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px;
    color: #0f172a;
    selection-background-color: #bfdbfe;
}
QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #475569;
    font-size: 12px;
    padding: 4px 16px;
}
QStatusBar::item {
    border: none;
}

/* Modern Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 4px 2px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px 4px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e1;
    border-radius: 3px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover {
    background: #94a3b8;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    width: 0px;
}

/* Tooltips & Progress Dialog */
QToolTip {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}
QProgressBar {
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    background-color: #f1f5f9;
    text-align: center;
    height: 18px;
    color: #0f172a;
    font-weight: 600;
}
QProgressBar::chunk {
    background-color: #2563eb;
    border-radius: 5px;
}
"""
