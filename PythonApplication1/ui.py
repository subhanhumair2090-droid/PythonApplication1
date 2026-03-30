"""UI: colours, box-drawing, banners and related helpers."""
from typing import Dict

class C:
    A1   = '\033[93m'       # bright amber   — titles, highlights
    A2   = '\033[33m'       # mid amber      — borders, body
    A3   = '\033[2;33m'     # dim amber      — metadata, hints
    GRN  = '\033[92m'       # phosphor green — OK / Technology
    RED  = '\033[91m'       # red            — errors, warnings
    WHT  = '\033[97m'       # white          — article body text
    BOLD = '\033[1m'
    DIM  = '\033[2m'
    END  = '\033[0m'

CAT_COL: Dict[str, str] = {
    "Technology":  C.GRN,
    "Science":     C.A1,
    "Philosophy":  C.WHT,
    "History":     C.A2,
    "Mathematics": C.GRN,
    "Geography":   C.A2,
    "Art":         C.WHT,
    "General":     C.A3,
}

def cat_tag(cat: str) -> str:
    col = CAT_COL.get(cat, C.A2)
    return f"{col}{C.BOLD}[{cat.upper()}]{C.END}"

# Box drawing and decorative lines
def box_top(W: int, title: str = "") -> str:
    if title:
        body = f" {title} "
        fill = max(0, W - len(body) - 8)
        return (
            C.A2 + "╔══╡" + C.END
            + C.A1 + C.BOLD + body + C.END
            + C.A2 + "╞" + "═" * fill + "╗" + C.END
        )
    return C.A2 + "╔" + "═" * (W - 2) + "╗" + C.END


def box_bot(W: int) -> str:
    return C.A2 + "╚" + "═" * (W - 2) + "╝" + C.END


def box_div(W: int) -> str:
    return C.A2 + "╠" + "═" * (W - 2) + "╣" + C.END


def box_thin(W: int) -> str:
    return C.A2 + "╟" + "─" * (W - 2) + "╢" + C.END


def box_row(W: int, content: str = "", pad: int = 2) -> str:
    inner = W - 2 - pad * 2
    space = max(0, inner - len(strip_ansi(content)))
    return (
        C.A2 + "║" + C.END
        + " " * pad
        + content
        + " " * space
        + " " * pad
        + C.A2 + "║" + C.END
    )


def box_row2(W: int, left: str, right: str, pad: int = 2) -> str:
    inner = W - 2 - pad * 2
    gap   = max(1, inner - len(strip_ansi(left)) - len(strip_ansi(right)))
    return (
        C.A2 + "║" + C.END
        + " " * pad
        + left
        + " " * gap
        + right
        + " " * pad
        + C.A2 + "║" + C.END
    )


def box_empty(W: int) -> str:
    return box_row(W, "")


def scan_line(W: int) -> str:
    return C.A3 + ("▓░" * (W // 2 + 1))[:W] + C.END


def heavy_line(W: int) -> str:
    return C.A2 + "═" * W + C.END


# Utilities for this module
import re
_ANSI = re.compile(r'\033\[[0-9;]*m')

def strip_ansi(s: str) -> str:
    return _ANSI.sub('', s)

# Banner and messages
_BANNER = [
    r"██╗    ██╗██╗██╗  ██╗██╗",
    r"██║    ██║██║██║ ██╔╝██║",
    r"██║ █╗ ██║██║█████╔╝ ██║",
    r"██║███╗██║██║██╔═██╗ ██║",
    r"╚███╔███╔╝██║██║  ██╗██║",
    r" ╚══╝╚══╝ ╚═╝╚═╝  ╚═╝╚═╝",
]
_VERSION  = "v3.2  ·  Phosphor Edition  ·  Launch Release"
_TAGLINE  = "OFFLINE  KNOWLEDGE  ENGINE   ·   v3.2   ·   PHOSPHOR  EDITION"
_SUBTITLE = "The open-source terminal encyclopaedia"
