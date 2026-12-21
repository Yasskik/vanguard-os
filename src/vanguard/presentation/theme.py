"""Private Bank design tokens (Direction A) and light/dark stylesheets. Light is the default.

Direction A: ivory canvas, white surfaces, burgundy identity, sparing brass rules,
Libre Baskerville for the wordmark and headings, Inter for data, JetBrains Mono for ids.
No gradients, no shadows.
"""

from __future__ import annotations

from pathlib import Path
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
    # Private Bank additions
    brass: str
    brass_text: str
    brass_line: str
    rule: str
    rule_soft: str
    control_border: str
    planned_text: str
    planned_bg: str
    planned_border: str
    sample_bg: str
    sample_border: str
    ok_bg: str
    note_bg: str
    on_brand: str


LIGHT: Tokens = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#B7657D",
    "bg": "#FBF8F1",
    "surface": "#FFFFFF",
    "text": "#1C2330",
    "border": "#E3DACB",
    "positive": "#14663F",
    "adverse": "#A33A3F",
    "warning": "#8A6A22",
    "muted": "#4A5563",
    "selection": "#F1DDE3",
    "brass": "#C9A24D",
    "brass_text": "#6B4F14",
    "brass_line": "#8A6A22",
    "rule": "#D9CFBE",
    "rule_soft": "#EEE7DA",
    "control_border": "#B9B0A0",
    "planned_text": "#4F5965",
    "planned_bg": "#F7F3EA",
    "planned_border": "#C9C1B3",
    "sample_bg": "#FBF6E8",
    "sample_border": "#8A6A22",
    "ok_bg": "#F1F8F4",
    "note_bg": "#FBF8F1",
    "on_brand": "#FFFFFF",
}

DARK: Tokens = {
    "brand": "#781D35",
    "brand_deep": "#531426",
    "rose": "#D98AA0",
    "bg": "#171214",
    "surface": "#221A1D",
    "text": "#F2EAE3",
    "border": "#4A3B40",
    "positive": "#6FCB9F",
    "adverse": "#F08A8F",
    "warning": "#D9B36A",
    "muted": "#C9BDB6",
    "selection": "#4A2230",
    "brass": "#C9A24D",
    "brass_text": "#E2C684",
    "brass_line": "#C9A24D",
    "rule": "#4A3B40",
    "rule_soft": "#352A2E",
    "control_border": "#7A666C",
    "planned_text": "#CFC3BC",
    "planned_bg": "#2C2226",
    "planned_border": "#6A565C",
    "sample_bg": "#2E2419",
    "sample_border": "#C9A24D",
    "ok_bg": "#172A21",
    "note_bg": "#1C1618",
    "on_brand": "#FFFFFF",
}

SERIF = '"Libre Baskerville", "Noto Serif", serif'
SANS = '"Inter", "IBM Plex Sans Arabic", sans-serif'
MONO = '"JetBrains Mono", monospace'


def tokens_for(theme: str) -> Tokens:
    return DARK if theme == "dark" else LIGHT


def accent_for(theme: str) -> str:
    """Burgundy reads well on ivory; on dark surfaces use the light rose instead."""
    return DARK["rose"] if theme == "dark" else LIGHT["brand"]


def _arrow_icons(theme: str, colour: str) -> tuple[str, str, str]:
    """Small chevron PNGs for the tab scroll buttons, cached in the temp folder."""
    import tempfile

    from PySide6 import QtCore, QtGui

    out: list[str] = []
    for direction in ("left", "right", "down"):
        path = Path(tempfile.gettempdir()) / f"vanguard-tab-{direction}-{theme}.png"
        if not path.exists():
            pm = QtGui.QPixmap(24, 24)
            pm.fill(QtCore.Qt.GlobalColor.transparent)
            painter = QtGui.QPainter(pm)
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
            pen = QtGui.QPen(QtGui.QColor(colour), 2.4)
            pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            if direction == "right":
                pts = [(9, 5), (16, 12), (9, 19)]
            elif direction == "down":
                pts = [(5, 9), (12, 16), (19, 9)]
            else:
                pts = [(15, 5), (8, 12), (15, 19)]
            painter.drawPolyline([QtCore.QPointF(x, y) for x, y in pts])
            painter.end()
            pm.save(str(path))
        out.append(path.as_posix())
    return out[0], out[1], out[2]


def stylesheet(theme: str) -> str:
    t = tokens_for(theme)
    accent = accent_for(theme)
    arrow_left, arrow_right, arrow_down = _arrow_icons(theme, accent)
    top_bg = t["surface"]
    return f"""
    QMainWindow, QWidget {{ background: {t["bg"]}; color: {t["text"]}; font-family: {SANS}; }}
    QLabel {{ background: transparent; }}
    QWidget#navRow {{ background: {t["surface"]}; }}

    /* Top bar */
    QFrame#topBar {{ background: {top_bg}; border: none; }}
    QLabel#monogram {{
        color: {accent}; background: {top_bg};
        border: 1px solid {accent}; font-family: {SERIF}; font-weight: 700; font-size: 18px;
    }}
    QFrame#monogramOuter {{ background: {top_bg}; border: 1px solid {accent}; }}
    QLabel#wordmark {{
        color: {accent}; font-family: {SERIF}; font-weight: 700; font-size: 23px;
        letter-spacing: 3px;
    }}
    QFrame#brandDivider {{ background: {t["brass"]}; border: none; }}
    QLabel#descriptor {{ color: {t["muted"]}; font-size: 14px; }}
    QLabel#sampleBadge {{
        background: {t["sample_bg"]}; color: {t["brass_text"]};
        border: 1px solid {t["sample_border"]};
        padding: 4px 12px; font-size: 12px; font-weight: 600; letter-spacing: 2px;
    }}
    QLabel#wsLabel {{ color: {t["muted"]}; font-size: 14px; }}
    QFrame#ruleBurgundy {{ background: {t["brand"]}; border: none; }}
    QFrame#ruleBrass {{ background: {t["brass"]}; border: none; }}

    /* Context row */
    QFrame#contextBar {{ background: {t["bg"]}; border: none; border-bottom: 1px solid {t["border"]}; }}
    QLabel#ctxKey {{
        color: {t["muted"]}; font-size: 12px; font-weight: 600; letter-spacing: 1px;
    }}
    QLabel#ctxValue {{ color: {t["text"]}; font-size: 14px; font-weight: 600; }}
    QLabel#ctxValueNone {{ color: {t["muted"]}; font-size: 14px; font-weight: 500; }}
    QFrame#ctxDivider {{ background: {t["rule"]}; border: none; }}

    /* Panels */
    QFrame#leftPanel, QFrame#inspector {{ background: {t["surface"]}; border: none; }}
    QFrame#leftPanel {{ border-right: 1px solid {t["border"]}; }}
    QFrame#inspector {{ border-left: 1px solid {t["border"]}; }}
    QLabel#panelTitle {{
        color: {accent}; font-family: {SERIF}; font-weight: 700; font-size: 16px;
        padding-bottom: 6px; border-bottom: 1px solid {t["brass"]};
    }}
    QLabel#plannedNote {{ color: {t["muted"]}; font-size: 13px; }}
    QListWidget#navList {{
        background: {t["surface"]}; color: {t["text"]}; border: none; outline: none;
        font-size: 15px;
    }}
    QListWidget#navList::item {{
        padding: 9px 2px; border-bottom: 1px solid {t["rule_soft"]}; color: {t["text"]};
    }}
    QListWidget#navList::item:selected, QListWidget#navList::item:hover {{
        background: {t["surface"]}; color: {t["text"]};
    }}
    QLabel#plannedTag {{
        color: {t["planned_text"]}; background: {t["planned_bg"]};
        border: 1px solid {t["planned_border"]};
        font-size: 11px; font-weight: 600; letter-spacing: 1px; padding: 1px 6px;
    }}

    /* Tabs */
    QTabWidget#mainTabs {{ background: {t["bg"]}; }}
    QTabWidget#mainTabs::pane {{ border: none; background: {t["bg"]}; }}
    QTabWidget#mainTabs > QTabBar {{ background: {t["surface"]}; }}
    QTabBar::scroller {{ width: 64px; }}
    QTabBar QToolButton {{
        background: {t["surface"]}; border: 1px solid {t["control_border"]}; color: {accent};
        margin: 9px 2px;
    }}
    QTabBar QToolButton::left-arrow {{
        image: url("{arrow_left}"); width: 12px; height: 12px;
    }}
    QTabBar QToolButton::right-arrow {{
        image: url("{arrow_right}"); width: 12px; height: 12px;
    }}

    /* Overview */
    QWidget#overviewPage, QWidget#plannedPage, QScrollArea#overviewScroll,
    QScrollArea#overviewScroll > QWidget > QWidget {{ background: {t["bg"]}; }}
    QLabel#sectionTitle {{
        font-family: {SERIF}; font-size: 30px; font-weight: 700; color: {t["text"]};
    }}
    QLabel#plannedTitle {{
        font-family: {SERIF}; font-size: 26px; font-weight: 700; color: {t["text"]};
    }}
    QFrame#headRule {{ background: {t["brass"]}; border: none; }}
    QLabel#healthPill {{
        color: {t["positive"]}; background: {t["ok_bg"]}; border: 1px solid {t["positive"]};
        font-weight: 700; font-size: 15px; padding: 4px 12px;
    }}
    QLabel#healthPillBad {{
        color: {t["adverse"]}; background: {t["surface"]}; border: 1px solid {t["adverse"]};
        font-weight: 700; font-size: 15px; padding: 4px 12px;
    }}
    QLabel#healthSub {{ color: {t["muted"]}; font-size: 12px; }}
    QFrame#sampleNote {{
        background: {t["sample_bg"]}; border: none; border-left: 3px solid {t["brass_line"]};
    }}
    QFrame#realNote {{
        background: {t["surface"]}; border: 1px solid {t["border"]};
        border-left: 3px solid {t["brass"]};
    }}
    QLabel#sampleNoteLabel {{
        color: {t["brass_text"]}; font-weight: 700; font-size: 12px; letter-spacing: 1px;
    }}
    QLabel#sampleNoteText {{ color: {t["text"]}; font-size: 14px; }}
    QFrame#kpiTile {{
        background: {t["surface"]}; border: 1px solid {t["border"]};
        border-top: 3px solid {t["brand"]};
    }}
    QLabel#kpiLabel {{
        color: {t["muted"]}; font-size: 12px; font-weight: 600; letter-spacing: 1px;
    }}
    QLabel#kpiValue {{
        color: {t["text"]}; font-family: {SERIF}; font-weight: 700; font-size: 38px;
    }}
    QFrame#card {{ background: {t["surface"]}; border: 1px solid {t["border"]}; }}
    QLabel#cardTitle {{
        color: {accent}; font-family: {SERIF}; font-weight: 700; font-size: 17px;
        padding-bottom: 7px; border-bottom: 1px solid {t["border"]};
    }}
    QLabel#kvKey {{ color: {t["muted"]}; font-size: 15px; }}
    QLabel#kvValue {{ color: {t["text"]}; font-size: 15px; font-weight: 600; }}
    QLabel#kvMono {{ color: {t["text"]}; font-family: {MONO}; font-size: 14px; font-weight: 500; }}
    QLabel#okValue {{ color: {t["positive"]}; font-size: 15px; font-weight: 700; }}
    QLabel#badValue {{ color: {t["adverse"]}; font-size: 15px; font-weight: 700; }}
    QFrame#rowRule {{ background: {t["rule_soft"]}; border: none; }}
    QFrame#noteBox {{
        background: {t["note_bg"]}; border: none; border-left: 3px solid {t["brass"]};
    }}
    QLabel#noteText {{ color: {t["text"]}; font-size: 13px; }}
    QLabel#healthOk {{ color: {t["positive"]}; font-weight: 600; }}
    QLabel#healthBad {{ color: {t["adverse"]}; font-weight: 600; }}
    QLabel#muted {{ color: {t["muted"]}; }}

    /* Controls */
    QPushButton {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["control_border"]};
        padding: 6px 12px; font-size: 14px;
    }}
    QPushButton:hover {{ border-color: {accent}; }}
    QPushButton:focus {{ border: 2px solid {accent}; }}
    QLineEdit {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["control_border"]};
        padding: 6px 8px; font-size: 14px; selection-background-color: {t["selection"]};
    }}
    QLineEdit:focus {{ border: 2px solid {accent}; padding: 5px 7px; }}
    QComboBox {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["control_border"]};
        padding: 5px 10px; font-size: 14px; font-weight: 600; min-width: 130px;
    }}
    QComboBox:focus {{ border: 2px solid {accent}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox::down-arrow {{ image: url("{arrow_down}"); width: 12px; height: 12px; }}
    QComboBox QAbstractItemView {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["control_border"]};
        selection-background-color: {t["selection"]}; selection-color: {t["text"]};
    }}
    QSplitter::handle {{ background: {t["border"]}; width: 1px; height: 1px; }}
    QScrollBar:vertical {{ background: {t["bg"]}; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t["control_border"]}; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QToolTip {{
        background: {t["surface"]}; color: {t["text"]}; border: 1px solid {t["control_border"]};
    }}

    /* Status bar */
    QFrame#statusBarFrame {{ background: {t["surface"]}; border-top: 1px solid {t["rule"]}; }}
    QLabel#statusText {{ color: {t["muted"]}; font-size: 13px; }}
    QLabel#statusStrong {{ color: {t["text"]}; font-size: 13px; font-weight: 600; }}
    QLabel#statusOk {{ color: {t["positive"]}; font-size: 13px; font-weight: 700; }}
    QLabel#statusBad {{ color: {t["adverse"]}; font-size: 13px; font-weight: 700; }}
    QFrame#statusDivider {{ background: {t["rule"]}; border: none; }}
    
    /* Level 02: Tables, badges, buttons, universe list */
    QListWidget#universeList {{
        background: {t["surface"]}; color: {t["text"]}; border: none; outline: none;
        font-size: 13px;
    }}
    QListWidget#universeList::item {{
        padding: 8px 6px; border-bottom: 1px solid {t["rule_soft"]}; color: {t["text"]};
    }}
    QListWidget#universeList::item:selected {{
        background: {t["selection"]}; color: {t["text"]}; font-weight: 600;
    }}
    QListWidget#universeList::item:hover {{
        background: {t["note_bg"]};
    }}

    QTableWidget {{
        background: {t["surface"]}; color: {t["text"]};
        border: 1px solid {t["border"]};
        gridline-color: {t["rule_soft"]};
        selection-background-color: {t["selection"]};
        selection-color: {t["text"]};
        font-size: 13px;
    }}
    QHeaderView::section {{
        background: {t["note_bg"]}; color: {t["muted"]};
        border: none; border-bottom: 1px solid {t["rule"]}; border-right: 1px solid {t["rule_soft"]};
        padding: 6px 8px; font-size: 11px; font-weight: 600; letter-spacing: 0.6px;
    }}

    QPushButton#primaryBtn {{
        background: {t["brand"]}; color: {t["on_brand"]};
        border: 1px solid {t["brand_deep"]};
        padding: 6px 14px; font-weight: 600; font-size: 13px;
    }}
    QPushButton#primaryBtn:hover {{ background: {t["brand_deep"]}; }}
    QPushButton#subtleBtn {{
        background: {t["surface"]}; color: {t["text"]};
        border: 1px solid {t["control_border"]};
        padding: 5px 11px; font-size: 13px;
    }}
    QPushButton#subtleBtn:hover {{ background: {t["note_bg"]}; }}
    QPushButton#pillActive {{
        background: {t["selection"]}; color: {accent};
        border: 1px solid {accent};
        padding: 4px 10px; font-size: 12px; font-weight: 600;
    }}
    QPushButton#pillIdle {{
        background: {t["surface"]}; color: {t["muted"]};
        border: 1px solid {t["border"]};
        padding: 4px 10px; font-size: 12px;
    }}

    QLabel#badgeReady {{
        background: {t["ok_bg"]}; color: {t["positive"]};
        border: 1px solid {t["positive"]};
        padding: 2px 8px; font-size: 11px; font-weight: 700; letter-spacing: 1px;
    }}
    QLabel#badgeBlocked {{
        background: {t["note_bg"]}; color: {t["adverse"]};
        border: 1px solid {t["adverse"]};
        padding: 2px 8px; font-size: 11px; font-weight: 700; letter-spacing: 1px;
    }}
    QLabel#badgeDraft {{
        background: {t["sample_bg"]}; color: {t["warning"]};
        border: 1px solid {t["sample_border"]};
        padding: 2px 8px; font-size: 11px; font-weight: 700; letter-spacing: 1px;
    }}
    QLabel#badgeSuperseded {{
        background: {t["planned_bg"]}; color: {t["planned_text"]};
        border: 1px solid {t["planned_border"]};
        padding: 2px 8px; font-size: 11px; font-weight: 600; letter-spacing: 1px;
    }}
    QLabel#sectionSubhead {{
        color: {accent}; font-family: {SERIF}; font-weight: 700; font-size: 14px;
        padding-bottom: 4px; border-bottom: 1px solid {t["brass"]};
    }}
    QFrame#cardFrame {{
        background: {t["surface"]}; border: 1px solid {t["border"]};
    }}
    QCheckBox {{ color: {t["text"]}; font-size: 13px; spacing: 6px; }}
    """
