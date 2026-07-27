import json
import logging
import os
import base64
import io
import unicodedata
from typing import Any, Dict, List, Tuple, Optional, Union
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
import math
from xml.sax.saxutils import escape
from colorama import Fore, Style


import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

import fitz           
import pdfplumber
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors as rl_colors

from dotenv import load_dotenv
import time
import threading
from openai import OpenAI
import tempfile


import copy
import re

from reportlab.pdfbase.pdfmetrics import stringWidth
from concurrent.futures import ThreadPoolExecutor, as_completed

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

TRACE_EXTRACTION = (
    os.getenv("STENCIL_PRESS_TRACE_EXTRACTION")
    or ""
).lower() in {"1", "true", "yes", "on"}
TRACE_LAYOUT_BOXES = (
    os.getenv("STENCIL_PRESS_TRACE_LAYOUT")
    or "0"
) == "1"

DEFAULT_PAGE_WIDTH = 595.0
DEFAULT_PAGE_HEIGHT = 842.0
DEFAULT_PAGE_MARGIN = 72.0
DEFAULT_FOOTER_MARGIN = 50.0
DEFAULT_BODY_FONT_SIZE = 10.2
DEFAULT_LIST_FONT_SIZE = 11.0
DEFAULT_HEADING_FONT_SIZE = 14.0
DEFAULT_LINE_SPACING = 1.6
FONT_SIZE_SCALE = 0.85
HEADER_BAND_HEIGHT = 75.0
MAX_FOOTER_BLOCK_HEIGHT = 50.0
LETTERHEAD_CLUSTER_GAP = 25.0

try:
    pdfmetrics.registerFont(TTFont('Amiri', 'amiri_fonts/Amiri-Regular.ttf'))
    pdfmetrics.registerFont(TTFont('Amiri-Bold', 'amiri_fonts/Amiri-Bold.ttf'))
    ARABIC_FONT = 'Amiri'
    ARABIC_FONT_BOLD = 'Amiri-Bold'
except Exception:
    logging.warning("Arabic fonts not found – Arabic text will not render correctly")
    ARABIC_FONT = 'Helvetica'
    ARABIC_FONT_BOLD = 'Helvetica-Bold'

def contains_arabic(text: str) -> bool:
    return any('؀' <= c <= 'ۿ' for c in text)

def shape_arabic_text(text: str) -> str:
    return get_display(arabic_reshaper.reshape(text))

def select_text_font(is_bold: bool, text: str) -> str:
    if contains_arabic(text):
        return ARABIC_FONT_BOLD if is_bold else ARABIC_FONT
    return 'Helvetica-Bold' if is_bold else 'Helvetica'


def trace_parser(*args):
    pass

def trace_table(*args):
                 
    pass


def trace_log(*args):
                 
    pass

                                            
        
                                            

@dataclass
class PageArtifact:
    type: str
    y_pos: float
    y1_pos: float
    x_pos: float
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "y_pos": self.y_pos,
            "y1_pos": self.y1_pos,
            "x_pos": self.x_pos,
            **self.data 
        }

                                            
                 
                                            

class TypographyRules:
    @staticmethod
    def normalize_font_size(size: float) -> float:
        return round(size * FONT_SIZE_SCALE, 1)

    @staticmethod
    def is_bold_font(font_name: str, flags: int) -> bool:
        return "Bold" in font_name or flags & 2**4
