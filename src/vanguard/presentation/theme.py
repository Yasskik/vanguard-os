"""Wine-red design tokens and light/dark stylesheets. Light is the default."""

from __future__ import annotations

from typing import TypedDict


class Tokens(TypedDict):
    brand: str
    brand_deep: str
    rose: str
    bg: str
    surface: str
    text: str
    border: str
    positive: str
    adverse: str
    warning: str
    muted: str
    selection: str


LIGHT: Tokens = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#B7657D",
    "bg": "#F7F7FA",
    "surface": "#FFFFFF",
    "text": "#15202B",
    "border": "#C8CED7",
    "positive": "#177653",
    "adverse": "#B94B50",
    "warning": "#B77A1B",
    "muted": "#64748B",
    "selection": "#F1DDE3",
}

DARK: Tokens = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#B7657D",
    "bg": "#10141C",
    "surface": "#1B2330",
    "text": "#E9EDF5",
    "border": "#526075",
    "positive": "#3FA37C",
    "adverse": "#E07A7F",
    "warning": "#D9A24A",
    "muted": "#94A3B8",
    "selection": "#3A2230",
}


def tokens_for(theme: str) -> Tokens:
    return DARK if theme == "dark" else LIGHT


def stylesheet(theme: str) -> str:
    t = tokens_for(theme)
    return f"""
    QMainWindow, QWidget {{ background: {t["bg"]}; color: {t["text"]}; }}
    QLabel#wordmark {{ color: {t["brand"]}; font-weight: 700; font-size: 16px; letter-spacing: 1px; }}
    QLabel#descriptor {{ color: {t["muted"]}; }}
    QLabel#sampleBadge {{
        background: {t["warning"]}; color: #FFFFFF; padding: 2px 10px;
        border-radius: 3px; font-weight: 700;
    }}
    QFrame#contextBar {{
        background: {t["surface"]}; border: 1px solid {t["border"]}; padding: 4px 8px;
    }}
    QFrame#statusBarFrame {{
        background: {t["surface"]}; border-top: 1px solid {t["border"]};
    }}
    QTabWidget::pane {{
        border: 1px solid {t["border"]}; background: {t["surface"]};
    }}
    QTabBar::tab {{
        background: {t["bg"]}; color: {t["text"]}; padding: 6px 10px;
        border: 1px solid {t["border"]}; border-bottom: none; margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background: {t["surface"]}; color: {t["brand"]}; font-weight: 600;
        border-bottom: 2px solid {t["brand"]};
    }}
    QPushButton {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["border"]};
        padding: 4px 10px; border-radius: 3px;
    }}
    QPushButton:hover {{ border-color: {t["brand"]}; }}
    QPushButton:focus, QLineEdit:focus, QListWidget:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 2px solid {t["brand"]};
    }}
    QLineEdit {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["border"]};
        padding: 4px 6px;
    }}
    QListWidget, QTextEdit, QPlainTextEdit {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["border"]};
    }}
    QSplitter::handle {{ background: {t["border"]}; width: 2px; height: 2px; }}
    QLabel#healthOk {{ color: {t["positive"]}; font-weight: 600; }}
    QLabel#healthBad {{ color: {t["adverse"]}; font-weight: 600; }}
    QLabel#muted {{ color: {t["muted"]}; }}
    QLabel#sectionTitle {{ font-size: 14px; font-weight: 700; color: {t["brand_deep"]}; }}
    """
