from .core import *
from .pdf_blueprint_io import extract_pdf_blueprint, render_pdf_blueprint

@dataclass
class TextRun:
    text: str
    bold: bool
    size: float


@dataclass
class ReflowBlock:
    type: str = "flow"
    spans: List[TextRun] = field(default_factory=list)
    pre_wrapped_lines: List[str] = field(default_factory=list)
    original_x: float = DEFAULT_PAGE_MARGIN
    original_gap_before: float = 0.0
    width: float = 0.0
    alignment: str = "auto"
    line_spacing: float = DEFAULT_LINE_SPACING
    visual_lines: List[Dict] = field(default_factory=list)


@dataclass
class PositionedBlock:
    type: str = "fixed"
    subtype: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)
    original_x: float = DEFAULT_PAGE_MARGIN
    original_gap_before: float = 0.0
    original_height: float = 0.0


@dataclass
class DocumentPage:
    width: float
    height: float
    margin_top: float
    margin_bottom: float
    margin_left: float
    margin_right: float
    main_column_width: float
    items: List[Union[ReflowBlock, PositionedBlock]] = field(default_factory=list)
    headers_raw: List[Dict[str, Any]] = field(default_factory=list)
    footers_raw: List[Dict[str, Any]] = field(default_factory=list)
    base_x: float = DEFAULT_PAGE_MARGIN


@dataclass
class DocumentBlueprint:
    pages: List[DocumentPage] = field(default_factory=list)


                                                             
                            
                                                             


def resolve_font_name(bold: bool, text: str) -> str:
    if contains_arabic(text):
        return ARABIC_FONT_BOLD if bold else ARABIC_FONT
    return "Helvetica-Bold" if bold else "Helvetica"


                                                             
                                  
                                                             

def _measure_visual_text(text: str, font_name: str, font_size: float, rtl: bool) -> float:
    visual = shape_arabic_text(text) if rtl else text
    return float(stringWidth(visual, font_name, font_size))


def _break_long_token(
    token: str,
    max_width: float,
    font_name: str,
    font_size: float,
    rtl: bool
) -> List[str]:
    if not token:
        return []

    pieces: List[str] = []
    current = ""

    for ch in token:
        tentative = current + ch
        if _measure_visual_text(tentative, font_name, font_size, rtl) <= max_width:
            current = tentative
        else:
            if current:
                pieces.append(current)
            current = ch

    if current:
        pieces.append(current)

    return pieces


def wrap_plain_text(
    text: str,
    width: float,
    font_name: str,
    font_size: float,
    rtl: bool = False,
    first_line_indent: float = 0.0
) -> List[str]:
    """
    Wrap text into visual lines before layout/pagination.
    This is deterministic and does not depend on ReportLab paragraph wrapping.
    """
    if not text or not text.strip():
        return []

    max_width = max(10.0, width - 4.0)
    paragraphs = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    all_lines: List[str] = []

    for p_i, paragraph in enumerate(paragraphs):
        if not paragraph.strip():
            all_lines.append("")
            continue

        words = paragraph.split()
        if not words:
            all_lines.append("")
            continue

        current = ""
        current_limit = max_width - (first_line_indent if p_i == 0 else 0.0)

        for word in words:
            tentative = word if not current else f"{current} {word}"

            if _measure_visual_text(tentative, font_name, font_size, rtl) <= current_limit:
                current = tentative
                continue

            if current:
                all_lines.append(current)
                current = ""

                                       
            if _measure_visual_text(word, font_name, font_size, rtl) <= max_width:
                current = word
            else:
                pieces = _break_long_token(word, max_width, font_name, font_size, rtl)
                if pieces:
                    all_lines.extend(pieces[:-1])
                    current = pieces[-1]
                else:
                    current = word

            current_limit = max_width

        if current:
            all_lines.append(current)

    return all_lines


def wrap_rich_text(
    text: str,
    width: float,
    font_name: str,
    font_size: float,
    rtl: bool = False,
    base_x: float = DEFAULT_PAGE_MARGIN,
    tab_stop: float = 20.0,
    line_spacing: float = 1.2,
) -> List[Dict[str, Any]]:
    """
    Convert rich text into visual lines with exact x_pos and segments.
    Returns a list of dicts: {'x_pos': float, 'y_pos': 0.0 (placeholder), 'segments': [...]}
    The caller will later assign actual y_pos and y1_pos.
    """
    if not text or not text.strip():
        return []

    max_width = max(10.0, width - 4.0)
    logical_lines = text.split("\n")
    visual_lines = []

    for log_line in logical_lines:
                                       
        indent = 0
        while log_line.startswith("\t"):
            indent += 1
            log_line = log_line[1:]
        x_offset = indent * tab_stop
        line_start_x = base_x + x_offset

                                                      
        parts = re.split(r"(\*\*.*?\*\*)", log_line)
        styled_parts = []
        for part in parts:
            if part.startswith("**") and part.endswith("**"):
                text_part = part[2:-2]
                bold = True
            else:
                text_part = part
                bold = False
            if text_part:
                styled_parts.append((text_part, bold))

                                                              
        current_segments = []                                  
        current_width = 0.0

        for chunk_text, chunk_bold in styled_parts:
            words = chunk_text.split(" ")
            for wi, word in enumerate(words):
                                                                            
                add_space = len(current_segments) > 0
                if add_space:
                    test_str = " " + word
                else:
                    test_str = word

                                                         
                if rtl:
                                                          
                    test_visual = shape_arabic_text(test_str)
                else:
                    test_visual = test_str
                test_w = _measure_visual_text(test_visual, font_name, font_size, rtl)

                if current_width + test_w <= max_width:
                                                 
                    if add_space:
                        current_segments.append({"text": " ", "is_bold": chunk_bold, "size": font_size})
                    current_segments.append({"text": word, "is_bold": chunk_bold, "size": font_size})
                    current_width += test_w
                else:
                                                      
                    if current_segments:
                        visual_lines.append({
                            "x_pos": line_start_x,
                            "segments": current_segments,
                        })
                                           
                    current_segments = []
                    current_width = 0.0
                                                        
                    word_visual = shape_arabic_text(word) if rtl else word
                    word_w = _measure_visual_text(word_visual, font_name, font_size, rtl)
                    if word_w > max_width:
                                                                        
                        sub = ""
                        for ch in word:
                            sub_visual = shape_arabic_text(sub + ch) if rtl else sub + ch
                            if _measure_visual_text(sub_visual, font_name, font_size, rtl) <= max_width:
                                sub += ch
                            else:
                                if sub:
                                    current_segments.append({"text": sub, "is_bold": chunk_bold, "size": font_size})
                                    visual_lines.append({
                                        "x_pos": line_start_x,
                                        "segments": current_segments,
                                    })
                                    current_segments = []
                                    sub = ch
                        if sub:
                            current_segments.append({"text": sub, "is_bold": chunk_bold, "size": font_size})
                            current_width = _measure_visual_text(shape_arabic_text(sub) if rtl else sub, font_name, font_size, rtl)
                    else:
                        current_segments.append({"text": word, "is_bold": chunk_bold, "size": font_size})
                        current_width = word_w

                                  
        if current_segments:
            visual_lines.append({
                "x_pos": line_start_x,
                "segments": current_segments,
            })

    return visual_lines


def split_numbered_items(text: str) -> List[str]:
    """
    Best-effort split for already-numbered content.
    Supports ASCII and Arabic-Indic numerals.
    """
    text = text.strip()
    if not text:
        return []

    pattern = r'(?=(?:^|\s)(?:\d+|[٠-٩]+)[\-\.\)]\s*)'
    chunks = re.split(pattern, text)

    cleaned = []
    for c in chunks:
        c = c.strip()
        if c:
            cleaned.append(c)

    return cleaned


                                                             
                              
                                                             

def _next_style_name(prefix: str) -> str:
                                         
    global _style_counter
    _style_counter += 1
    return f"{prefix}_{_style_counter}"


_style_counter = 0


def _block_text(block: ReflowBlock) -> str:
    if block.pre_wrapped_lines:
        return "\n".join(block.pre_wrapped_lines)
    return "".join(span.text for span in block.spans)


def _block_font_size(block: ReflowBlock) -> float:
    if block.spans:
        return max(span.size for span in block.spans)
    return DEFAULT_BODY_FONT_SIZE


def _block_is_bold(block: ReflowBlock) -> bool:
    if not block.spans:
        return False
    return any(span.bold for span in block.spans)


def _ensure_block_lines(block: ReflowBlock) -> List[str]:
    if block.pre_wrapped_lines:
        return block.pre_wrapped_lines

    text = _block_text(block)
    if not text.strip():
        block.pre_wrapped_lines = []
        return block.pre_wrapped_lines

    font_name = resolve_font_name(_block_is_bold(block), text)
    font_size = _block_font_size(block)
    rtl = contains_arabic(text)

    block.pre_wrapped_lines = wrap_plain_text(
        text=text,
        width=block.width,
        font_name=font_name,
        font_size=font_size,
        rtl=rtl,
        first_line_indent=0.0
    )

    return block.pre_wrapped_lines


def _flow_line_height(block: ReflowBlock) -> float:
    font_size = _block_font_size(block)
    spacing = float(block.line_spacing or DEFAULT_LINE_SPACING)
    return max(font_size * spacing, font_size * 1.15)


def _merge_span_style(spans: List[TextRun]) -> Dict[str, Any]:
    if not spans:
        return {"bold": False, "size": DEFAULT_BODY_FONT_SIZE}
    return {
        "bold": any(s.bold for s in spans),
        "size": max(s.size for s in spans),
    }


def _make_raw_line(line_text: str, spans: List[TextRun], x_pos: float, y_pos: float, y1_pos: float) -> Dict[str, Any]:
    merged = _merge_span_style(spans)
    return {
        "segments": [
            {
                "text": line_text,
                "is_bold": merged["bold"],
                "size": merged["size"],
            }
        ],
        "x_pos": x_pos,
        "y_pos": y_pos,
        "y1_pos": y1_pos,
    }


def _flow_block_to_raw_elem(item, chunk_indices, new_y_pos, page_id, page_seq, output_index):
                                                                             
    line_height = _flow_line_height(item)
    y_cursor = new_y_pos
    lines_out = []

    for vl in item.visual_lines[chunk_indices[0]: chunk_indices[1]]:
        line_y_pos = y_cursor
        line_y1_pos = line_y_pos + line_height
        lines_out.append({
            "segments": vl["segments"],
            "x_pos": vl["x_pos"],
            "y_pos": line_y_pos,
            "y1_pos": line_y1_pos,
        })
        y_cursor = line_y1_pos

    block_y1 = new_y_pos + (len(lines_out) * line_height)

    return {
        "type": "body",
        "render_mode": "fixed_lines",
        "y_pos": new_y_pos,
        "y1_pos": block_y1,
        "x_pos": item.original_x,                      
        "width": item.width,
        "alignment": item.alignment,
        "lines": lines_out,
        "id": f"p{page_id}_{page_seq}_r{output_index}",
    }


                                                             
                                    
                                                             

def _get_dominant_style(elem: Dict[str, Any]) -> Tuple[float, bool]:
    """
    Return (font_size, is_bold) from the first non‑empty segment.
    If no text found, return defaults (10.0, False).
    """
    for line in elem.get("data", {}).get("lines", []):
        for seg in line.get("segments", []):
            text = seg.get("text", "").strip()
            if text:
                return float(seg.get("size", 10.0)), bool(seg.get("is_bold", False))
    return 10.0, False


def _get_full_text(elem: Dict[str, Any]) -> str:
    """Concatenate all segment texts from the element (used for punctuation check)."""
    return "".join(
        seg.get("text", "")
        for line in elem.get("data", {}).get("lines", [])
        for seg in line.get("segments", [])
    )


def _should_merge(prev: Dict[str, Any], curr: Dict[str, Any]) -> bool:
    """
    Decide whether two consecutive raw body elements belong to the same cluster.
    """
                                 
    if prev.get("type") != "body" or curr.get("type") != "body":
        return False

                                                       
    prev_mode = prev.get("data", {}).get("render_mode", "")
    curr_mode = curr.get("data", {}).get("render_mode", "")
    if prev_mode != "flow_paragraph" or curr_mode != "flow_paragraph":
        return False

                                                     
    prev_size, prev_bold = _get_dominant_style(prev)
    curr_size, curr_bold = _get_dominant_style(curr)
    if prev_size != curr_size or prev_bold != curr_bold:
        return False

                                                             
    prev_x = float(prev.get("x_pos", 0))
    curr_x = float(curr.get("x_pos", 0))
    if abs(curr_x - prev_x) > 5:
        return False

                                                                     
    gap = float(curr.get("y_pos", 0)) - float(prev.get("y1_pos", 0))
    threshold = max(prev_size * 1.5, 6.0)
    if gap > threshold:
        return False

                                    
    prev_text = _get_full_text(prev).rstrip()
    if prev_text and prev_text[-1] in ".!?:":
        return False

    return True


def _merge_group(group: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Combine a list of raw element dicts into a single merged dict."""
    if len(group) == 1:
        return group[0]

                                          
    all_lines = []
    for elem in group:
        all_lines.extend(elem.get("data", {}).get("lines", []))

                                       
    y_pos = min(e["y_pos"] for e in group)
    y1_pos = max(e["y1_pos"] for e in group)
    x_pos = min(e["x_pos"] for e in group)
    widths = [e.get("data", {}).get("width", 0) for e in group]
    width = max(widths) if widths else 0

    return {
        "type": "body",
        "y_pos": y_pos,
        "y1_pos": y1_pos,
        "x_pos": x_pos,
        "data": {
            "render_mode": "flow_paragraph",
            "width": width,
            "lines": all_lines,
        }
    }


def merge_adjacent_body_lines(body_elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Merge consecutive raw body elements into paragraph‑size clusters.
    Preserves all original line data so the midlayer can still wrap text.
    """
    if not body_elements:
        return []

                                                       
    sorted_elems = sorted(
        body_elements,
        key=lambda e: (float(e.get("y_pos", 0)), float(e.get("x_pos", 0)))
    )

    clusters = [[sorted_elems[0]]]

    for curr in sorted_elems[1:]:
        if _should_merge(clusters[-1][-1], curr):
            clusters[-1].append(curr)
        else:
            clusters.append([curr])

    return [_merge_group(cluster) for cluster in clusters]


                                                             
                                    
                                                             


def _build_table_grid(table_elem: Dict[str, Any]) -> Tuple[List[List], List[float], int, int]:
    """
    Convert a raw table element into a ReportLab grid of Paragraphs.
    Returns (grid, col_widths_pt, n_cols, n_rows).
    """
    rows = table_elem.get("rows", [])
    if not rows:
        return [], [], 0, 0

    col_widths_pt = (table_elem.get("col_widths") or {}).get("pt")
    n_cols = table_elem.get("n_cols") or (
        len(col_widths_pt) if col_widths_pt else max((len(r) for r in rows), default=1)
    )
    n_rows = len(rows)

    grid = [["" for _ in range(n_cols)] for _ in range(n_rows)]

    for r_idx, row in enumerate(rows):
        col_cursor = 0
        for cell in row:
            while col_cursor < n_cols and grid[r_idx][col_cursor] != '':
                col_cursor += 1
            if col_cursor >= n_cols:
                break

            colspan = cell.get("colspan", 1)
            rowspan = cell.get("rowspan", 1)
            sz = cell.get("size", 9.5)
            text = cell.get("text", "").replace("\n", " ") or " "
            if contains_arabic(text):
                text = shape_arabic_text(text)
                font = ARABIC_FONT_BOLD if cell.get("is_bold") else ARABIC_FONT
            else:
                font = "Helvetica-Bold" if cell.get("is_bold") else "Helvetica"
            style = ParagraphStyle(
                name=f"TC_{r_idx}_{col_cursor}",
                fontName=font,
                fontSize=sz,
                leading=sz * 1.2,
                textColor=rl_colors.black,
                spaceBefore=0,
                spaceAfter=0,
            )
            para = Paragraph(text, style)
            grid[r_idx][col_cursor] = para

            if colspan > 1 or rowspan > 1:
                                                    
                for dr in range(rowspan):
                    for dc in range(colspan):
                        if dr == 0 and dc == 0:
                            continue
                        if r_idx + dr < n_rows and col_cursor + dc < n_cols:
                            grid[r_idx + dr][col_cursor + dc] = ' '
            col_cursor += colspan

    return grid, col_widths_pt, n_cols, n_rows


def _measure_table_height(table_elem: Dict[str, Any], available_width: float) -> float:
    """
    Build the ReportLab Table and return its required height.
    If measurement fails, return 0.0 so the caller uses the original extracted height.
    """
    grid, col_widths_pt, n_cols, n_rows = _build_table_grid(table_elem)
    if not grid or not grid[0]:
        return 0.0

    if col_widths_pt:
        sanitized = []
        for w in col_widths_pt:
            if w is None:
                continue
            try:
                w = float(w)
            except (TypeError, ValueError):
                continue
            sanitized.append(max(w, 20.0))
        col_widths_pt = sanitized if sanitized else None

    t = Table(grid, colWidths=col_widths_pt, rowHeights=None)
    cell_styles = [
        ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]
    t.setStyle(TableStyle(cell_styles))

                                             
    try:
                                                                
        tmp_canvas = rl_canvas.Canvas(io.BytesIO())
        _, h = t.wrapOn(tmp_canvas, available_width, 1e9)
        return h
    except Exception as e:
        trace_log(f"[_measure_table_height] wrapOn failed: {e}; using extracted height")
        return 0.0


                                                             
                                 
                                                             

def raw_segments_to_text_runs(raw_lines: List[Dict]) -> List[TextRun]:
    spans = []

    for line in raw_lines:
        for seg in line.get("segments", []):
            if "b64" in seg:
                continue
            text = seg.get("text", "")
            if text:
                spans.append(
                    TextRun(
                        text=text,
                        bold=bool(seg.get("is_bold", False)),
                        size=float(seg.get("size", DEFAULT_BODY_FONT_SIZE)),
                    )
                )

    return spans


def line_dicts_to_text(raw_lines: List[Dict]) -> List[str]:
    out = []
    for line in raw_lines:
        text = "".join(seg.get("text", "") for seg in line.get("segments", []))
        if text or line.get("segments"):
            out.append(text)
    return out


def find_primary_text_column(raw_body_elements, page_width, base_x) -> tuple:
    """
    Returns (main_left, main_right, main_width) by analyzing
    the most common (x_pos, width) of flow paragraphs.
    Falls back to symmetric margins around base_x if not enough data.
    """
    candidates = []

    for elem in raw_body_elements:
        if elem.get("type") != "body":
            continue
        if elem.get("render_mode") == "fixed_lines":
            continue

        x = float(elem.get("x_pos", base_x))
        w = float(elem.get("width", 0))
        if w <= 0:
            continue

        if w < page_width * 0.3 or w > page_width * 0.95:
            continue

        candidates.append((round(x, 1), round(w, 1)))

    if not candidates:
        main_left = DEFAULT_PAGE_MARGIN
        main_width = page_width - 2 * main_left
        main_right = page_width - (main_left + main_width)
        return main_left, main_right, main_width

    left_counts = Counter(x for x, w in candidates)
    main_left = left_counts.most_common(1)[0][0]

    widths_at_left = [w for x, w in candidates if abs(x - main_left) < 3]
    if widths_at_left:
        main_width = Counter(widths_at_left).most_common(1)[0][0]
    else:
        width_counts = Counter(w for _, w in candidates)
        main_width = width_counts.most_common(1)[0][0]

    main_right = page_width - (main_left + main_width)
    return main_left, main_right, main_width


def convert_raw_element(
    raw_elem: Dict[str, Any],
    prev_y1: Optional[float],
    page_width: float,
    base_x: float,
) -> Union[ReflowBlock, PositionedBlock]:
    y_pos = float(raw_elem.get("y_pos", 0))
    y1_pos = float(raw_elem.get("y1_pos", 0))
    x_pos = float(raw_elem.get("x_pos", base_x))
    original_height = max(0.0, y1_pos - y_pos)
    gap = max(0.0, y_pos - prev_y1) if prev_y1 is not None else 0.0


    elem_type = raw_elem.get("type", "body")
    render_mode = raw_elem.get("render_mode", "flow_paragraph")

    is_fixed = (
        elem_type in ("table", "bordered_box", "logo_placeholder", "page_border")
        or render_mode == "fixed_lines"
    )

    if is_fixed:
        subtype = elem_type if elem_type != "body" else "fixed_lines"
        original_height = max(0.0, y1_pos - y_pos)
        if elem_type == "table":
                                                      
            table_width = float(raw_elem.get("data", {}).get("table_width_pt", page_width - 2 * base_x))
            measured_height = _measure_table_height(raw_elem, table_width)
            if measured_height > 0:
                original_height = measured_height
        return PositionedBlock(
            subtype=subtype,
            raw=copy.deepcopy(raw_elem),
            original_x=x_pos,
            original_gap_before=gap,
            original_height=original_height,
        )
                                      
    spans = raw_segments_to_text_runs(raw_elem.get("lines", []))
    width = float(raw_elem.get("width", page_width - 2 * base_x))

                                                              
    line_texts = line_dicts_to_text(raw_elem.get("lines", []))
    joined_text = " ".join(line_texts).strip()

                                            
    if spans:
        font_size = max(span.size for span in spans)
    else:
        font_size = DEFAULT_BODY_FONT_SIZE

                                                                
    base_font = resolve_font_name(False, joined_text) if joined_text else "Helvetica"
    rtl = contains_arabic(joined_text) if joined_text else False

                                                                           
    if joined_text:
        visual_lines = wrap_rich_text(
            text=joined_text,
            width=width,
            font_name=base_font,
            font_size=font_size,
            rtl=rtl,
            base_x=x_pos,
        )
    else:
        visual_lines = []

                                                                        
    pre_wrapped_lines = [
        "".join(seg["text"] for seg in line["segments"])
        for line in visual_lines
    ]

                                                               
    if visual_lines and original_height > 0:
        inferred = original_height / (font_size * len(visual_lines))
        line_spacing = max(1.2, min(2.2, inferred))
    else:
        line_spacing = DEFAULT_LINE_SPACING

    return ReflowBlock(
        spans=spans if spans else [TextRun(text=joined_text, bold=False, size=font_size)],
        pre_wrapped_lines=pre_wrapped_lines,
        visual_lines=visual_lines,                       
        original_x=x_pos,
        original_gap_before=gap,
        width=width,
        alignment=raw_elem.get("alignment", "auto"),
        line_spacing=float(line_spacing),
    )


def convert_raw_page(raw_page: Dict[str, Any]) -> DocumentPage:
    pw = float(raw_page.get("page_width", 595.22))
    ph = float(raw_page.get("page_height", DEFAULT_PAGE_HEIGHT))
    base_x = float(raw_page.get("base_x", DEFAULT_PAGE_MARGIN))

    body_sorted = sorted(
        raw_page.get("body", []),
        key=lambda b: float(b.get("y_pos", 0))
    )

    body_sorted = merge_adjacent_body_lines(body_sorted)


    items = []
    prev_y1 = None

    for raw_elem in body_sorted:
        item = convert_raw_element(raw_elem, prev_y1, pw, base_x)
        items.append(item)
        prev_y1 = float(raw_elem.get("y1_pos", 0))

    main_left, main_right, main_width = find_primary_text_column(
        raw_page.get("body", []), pw, base_x
    )

    headers = raw_page.get("headers", [])
    footers = raw_page.get("footers", [])
                                                                  
    header_candidates = [
        h for h in headers
        if h.get("type") not in ("page_border", "bordered_box", "table")
        and (h.get("y1_pos", 0) - h.get("y_pos", 0)) < 200                                       
    ]
    if header_candidates:
        margin_top = max(float(h["y1_pos"]) for h in header_candidates) + 4
    else:
                                                                               
        body_elems = raw_page.get("body", [])
        if body_elems:
            margin_top = min(float(b["y_pos"]) for b in body_elems) - 4
        else:
            margin_top = DEFAULT_PAGE_MARGIN


                                                                     
    footer_candidates = [
        f for f in footers
        if f.get("type") not in ("page_border", "bordered_box", "table")
        and (f.get("y1_pos", 0) - f.get("y_pos", 0)) < 50                                                    
    ]
    if footer_candidates:
        margin_bottom = ph - min(float(f["y_pos"]) for f in footer_candidates) + 4
    else:
        margin_bottom = 50.0                 

    trace_log(f"page margins: top={margin_top:.1f}, bottom={margin_bottom:.1f}, height={ph:.1f}")


    return DocumentPage(
        width=pw,
        height=ph,
        margin_top=margin_top,
        margin_bottom=margin_bottom,
        margin_left=main_left,
        margin_right=main_right,
        main_column_width=main_width,
        items=items,
        headers_raw=copy.deepcopy(headers),
        footers_raw=copy.deepcopy(footers),
        base_x=base_x,
    )


def build_document_blueprint(raw_pages: List[Dict[str, Any]]) -> DocumentBlueprint:
    return DocumentBlueprint(pages=[convert_raw_page(p) for p in raw_pages])


                                                             
                           
                                                             

def shift_positioned_block_y(raw_elem: Dict[str, Any], delta_y: float) -> Dict[str, Any]:
    elem = copy.deepcopy(raw_elem)
    elem["y_pos"] = elem.get("y_pos", 0) + delta_y
    elem["y1_pos"] = elem.get("y1_pos", 0) + delta_y

    if elem.get("type") in ("bordered_box", "page_border"):
        if "border_pieces" in elem:
            shifted = []
            for piece in elem["border_pieces"]:
                x0, y0, x1, y1 = piece[0], piece[1], piece[2], piece[3]
                shifted.append([x0, y0 + delta_y, x1, y1 + delta_y])
            elem["border_pieces"] = shifted
        for line in elem.get("lines", []):
            if "y_pos" in line:
                line["y_pos"] += delta_y
            if "y1_pos" in line:
                line["y1_pos"] += delta_y

    elif elem.get("render_mode") == "fixed_lines" or elem.get("type") == "fixed_lines":
        for line in elem.get("lines", []):
            if "y_pos" in line:
                line["y_pos"] += delta_y
            if "y1_pos" in line:
                line["y1_pos"] += delta_y

    return elem


def paginate_document_page(
    sem_page: DocumentPage,
    page_id: int = 0,
) -> List[Dict[str, Any]]:
    
    page_limit = sem_page.height - sem_page.margin_bottom

    MIN_STRUCTURAL_GAP = 4.0                                             

    pages_out = []
    cursor = sem_page.margin_top
    body_out = []
    output_index = 0
    page_seq = 0

    def close_page() -> None:
        nonlocal body_out, cursor, output_index, page_seq
        if not body_out:
            return

                                                             
        combined_text = ""
        for elem in body_out:
            for line in elem.get("lines", []):
                for seg in line.get("segments", []):
                    combined_text += seg.get("text", "")
        combined_text_preview = combined_text[:100].strip()
        trace_log(f"[close_page] PAGE_SEQ={page_seq}, body_out length={len(body_out)}, text preview: '{combined_text_preview}'")

                                                         
        if page_seq > 0 and not combined_text.strip():
            trace_log(f"[close_page] Skipping empty page {page_seq} (no visible text)")
            body_out = []
            cursor = sem_page.margin_top
            output_index = 0
            page_seq += 1
            return

        pages_out.append({
            "headers": copy.deepcopy(sem_page.headers_raw),
            "body": body_out[:],
            "footers": copy.deepcopy(sem_page.footers_raw),
            "base_x": sem_page.base_x,
            "page_height": sem_page.height,
            "page_width": sem_page.width,
        })

        body_out = []
        cursor = sem_page.margin_top
        output_index = 0
        page_seq += 1

    for item_index, item in enumerate(sem_page.items):
        if isinstance(item, ReflowBlock):
            lines = _ensure_block_lines(item)
            if not lines:
                continue

            line_height = _flow_line_height(item)
            total_block_height = line_height * len(lines)                                   
            line_index = 0
            first_fragment = True

            while line_index < len(lines):
                                                                   
                desired_gap = item.original_gap_before if first_fragment else 0.0
                actual_gap = desired_gap

                                                                     
                if first_fragment and body_out:
                    if cursor + desired_gap + total_block_height > page_limit:
                        max_allowed_gap = page_limit - cursor - total_block_height
                        if max_allowed_gap >= MIN_STRUCTURAL_GAP:
                            actual_gap = max_allowed_gap
                        else:
                                                                                   
                            close_page()
                            first_fragment = True
                            continue

                                                
                new_y_pos = cursor + actual_gap

                                            
                if new_y_pos > page_limit and body_out:
                    close_page()
                    first_fragment = True
                    continue
                if new_y_pos > page_limit and not body_out:
                    new_y_pos = cursor

                                               
                available = page_limit - new_y_pos
                max_lines = int(available // line_height)
                if max_lines < 1:
                    if body_out:
                        close_page()
                        first_fragment = True
                        continue
                    max_lines = 1

                end_idx = min(line_index + max_lines, len(lines))
                chunk_indices = (line_index, end_idx)

                raw_elem = _flow_block_to_raw_elem(
                    item=item,
                    chunk_indices=chunk_indices,
                    new_y_pos=new_y_pos,
                    page_id=page_id,
                    page_seq=page_seq,
                    output_index=output_index,
                )

                body_out.append(raw_elem)
                cursor = raw_elem["y1_pos"]
                output_index += 1
                line_index = end_idx
                first_fragment = False

                                                             
                if line_index < len(lines):
                    remaining_lines = len(lines) - line_index
                    trace_log(f"[paginate_document_page] Forced page break: block continues with {remaining_lines} lines remaining")
                    close_page()
                    first_fragment = False
                    continue

        else:
            height = measure_positioned_block(item)
            desired_gap = item.original_gap_before
            actual_gap = desired_gap
                                                                              
            next_item = sem_page.items[item_index + 1] if item_index + 1 < len(sem_page.items) else None
            next_height = 0
            if isinstance(next_item, PositionedBlock):
                next_height = measure_positioned_block(next_item)
            elif isinstance(next_item, ReflowBlock):
                next_lines = _ensure_block_lines(next_item)
                if next_lines and len(next_lines) <= 2:                                      
                    next_height = _flow_line_height(next_item) * len(next_lines)

            if next_height and body_out:
                                                                         
                total_needed = height + MIN_STRUCTURAL_GAP + next_height
                if cursor + desired_gap + total_needed > page_limit:
                                                               
                    max_gap = page_limit - cursor - total_needed
                    if max_gap >= MIN_STRUCTURAL_GAP:
                        actual_gap = max_gap
                    else:
                                                                       
                        close_page()
                        actual_gap = desired_gap                                     
            else:
                                                                                      
                if body_out:
                    required_height = height
                    if cursor + desired_gap + required_height > page_limit:
                        max_allowed_gap = page_limit - cursor - required_height
                        if max_allowed_gap >= MIN_STRUCTURAL_GAP:
                            actual_gap = max_allowed_gap
                        else:
                            close_page()
                            actual_gap = desired_gap

            new_y_pos = cursor + actual_gap
            new_y1_pos = new_y_pos + height

            if new_y1_pos > page_limit and body_out:
                close_page()
                new_y_pos = cursor + item.original_gap_before
                new_y1_pos = new_y_pos + height

            delta_y = new_y_pos - float(item.raw.get("y_pos", new_y_pos))
            raw_elem = shift_positioned_block_y(item.raw, delta_y)
            raw_elem["id"] = f"p{page_id}_{page_seq}_r{output_index}"

            body_out.append(raw_elem)
            cursor = new_y1_pos
            output_index += 1
                                             
            trace_log(f"[paginate_document_page] page_id={page_id}, body_out length after fixed block={len(body_out)}")

    close_page()
    return pages_out


def export_render_pages(doc: DocumentBlueprint) -> List[Dict[str, Any]]:
    result = []
    for i, page in enumerate(doc.pages):
        result.extend(paginate_document_page(page, i))
    return result


                                                             
                         
                                                             

def measure_reflow_block(block: ReflowBlock) -> float:
    lines = _ensure_block_lines(block)
    if not lines or block.width <= 0:
        return 0.0

    line_height = _flow_line_height(block)
    return float(len(lines) * line_height)


def measure_positioned_block(block: PositionedBlock) -> float:
    return float(block.original_height)


def measure_item(item: Union[ReflowBlock, PositionedBlock]) -> float:
    if isinstance(item, ReflowBlock):
        return measure_reflow_block(item)
    return measure_positioned_block(item)


                                                             
                     
                                                             

def get_typical_gap(page: DocumentPage) -> float:
    gaps = [it.original_gap_before for it in page.items if it.original_gap_before > 1.0]
    if not gaps:
        return DEFAULT_HEADING_FONT_SIZE
    gaps.sort()
    return gaps[len(gaps) // 2]


def get_body_font_size(page: DocumentPage) -> float:
    sizes = [
        span.size
        for it in page.items
        if isinstance(it, ReflowBlock)
        for span in it.spans
    ]
    if not sizes:
        return DEFAULT_BODY_FONT_SIZE
    return Counter(sizes).most_common(1)[0][0]


def get_positioned_lines_text(block: PositionedBlock) -> List[str]:
    lines_data = block.raw.get("lines", [])
    return [
        "".join(seg.get("text", "") for seg in line.get("segments", []))
        for line in lines_data
    ]


def set_positioned_lines_text(block: PositionedBlock, new_texts: List[str]) -> None:
    lines = block.raw.get("lines", [])
    for i, line in enumerate(lines):
        if i < len(new_texts):
            for seg in line.get("segments", []):
                seg["text"] = new_texts[i]


def get_page_summary(page: DocumentPage) -> List[Dict[str, Any]]:
    summary = []
    for i, item in enumerate(page.items):
        if isinstance(item, ReflowBlock):
            preview = "\n".join(item.pre_wrapped_lines) if item.pre_wrapped_lines else _block_text(item)
            summary.append({
                "index": i,
                "type": "flow",
                "preview": preview[:80],
            })
        else:
            preview = ""
            if item.raw.get("lines"):
                preview = " ".join(seg.get("text","") for line in item.raw["lines"] for seg in line.get("segments",[]))[:80]
            elif item.raw.get("rows"):
                preview = "table: " + " ".join(cell.get("text","") for row in item.raw["rows"][:2] for cell in row)[:80]
            summary.append({
                "index": i,
                "type": "fixed",
                "subtype": item.subtype,
                "preview": preview
            })
    return summary


def delete_item(page: DocumentPage, index: int) -> None:
    del page.items[index]


                                                             
                      
                                                             

def _make_flow_block(
    page: DocumentPage,
    text: str,
    bold: bool = False,
    size: Optional[float] = None,
    gap_before: Optional[float] = None,
    alignment: str = "auto",
    indent_x: float = 0.0,
    line_spacing: float = DEFAULT_LINE_SPACING
) -> ReflowBlock:
    if size is None:
        size = get_body_font_size(page) or DEFAULT_BODY_FONT_SIZE

    if gap_before is None:
        gap_before = get_typical_gap(page)

    x_pos = page.margin_left + indent_x
    width = max(10.0, page.main_column_width - indent_x)

    font_name = resolve_font_name(bold, text)
    rtl = contains_arabic(text)

    wrapped = wrap_plain_text(
        text=text,
        width=width,
        font_name=font_name,
        font_size=size,
        rtl=rtl,
        first_line_indent=0.0
    )

    visual = wrap_rich_text(
        text=text,
        width=width,
        font_name=font_name,
        font_size=size,
        rtl=rtl,
        base_x=x_pos,
    )

    return ReflowBlock(
        spans=[TextRun(text=text, bold=bold, size=size)],
        pre_wrapped_lines=wrapped,
        original_x=x_pos,
        original_gap_before=gap_before,
        width=width,
        alignment=alignment,
        line_spacing=line_spacing,
        visual_lines=visual
    )


def append_reflow_block(
    page: DocumentPage,
    text: str,
    bold: bool = False,
    size: Optional[float] = None,
    gap_before: Optional[float] = None,
    alignment: str = "auto",
    indent_x: float = 0.0,
    line_spacing: float = DEFAULT_LINE_SPACING
) -> None:
    if text is None or not str(text).strip():
        return

    block = _make_flow_block(
        page=page,
        text=str(text),
        bold=bold,
        size=size,
        gap_before=gap_before,
        alignment=alignment,
        indent_x=indent_x,
        line_spacing=line_spacing
    )
    page.items.append(block)


def append_numbered_list(
    page: DocumentPage,
    items: Union[List[str], str],
    size: float = 11,
    gap_before: float = 14,
    item_gap: float = 10,
    line_spacing: float = 1.8
) -> None:
    if isinstance(items, str):
        items = split_numbered_items(items)

    for idx, item in enumerate(items, start=1):
        item = str(item).strip()
        if not item:
            continue

        item = re.sub(r"^\s*(?:\d+|[٠-٩]+)\s*[\-\.\)]\s*", "", item).strip()
        text = f"{idx}- {item}"

        append_reflow_block(
            page,
            text=text,
            bold=False,
            size=size,
            alignment="justify",
            gap_before=gap_before if idx == 1 else item_gap,
            line_spacing=line_spacing
        )


def append_highlight_box(
    page: DocumentPage,
    text: str,
    size: float = 12,
    gap_before: float = 20
) -> None:
    append_reflow_block(
        page,
        text=f"⚠ {text}",
        bold=True,
        size=size,
        alignment="center",
        gap_before=gap_before,
        line_spacing=DEFAULT_LINE_SPACING
    )


def replace_reflow_block_text(
    page: DocumentPage,
    index: int,
    new_text: str,
) -> None:
    item = page.items[index]
    if not isinstance(item, ReflowBlock):
        raise ValueError(f"Item at index {index} is not a ReflowBlock (got {type(item).__name__})")

    bold = item.spans[0].bold if item.spans else False
    size = item.spans[0].size if item.spans else DEFAULT_BODY_FONT_SIZE

    item.spans = [TextRun(text=new_text, bold=bold, size=size)]
    item.pre_wrapped_lines = wrap_plain_text(
        text=new_text,
        width=item.width,
        font_name=resolve_font_name(bold, new_text),
        font_size=size,
        rtl=contains_arabic(new_text),
        first_line_indent=0.0
    )

    item.visual_lines = wrap_rich_text(
        text=new_text,
        width=item.width,
        font_name=resolve_font_name(bold, new_text),
        font_size=size,
        rtl=contains_arabic(new_text),
        base_x=item.original_x,
    )


def replace_positioned_block_content(
    page: DocumentPage,
    index: int,
    replacement_heading: Optional[str],
    replacement_body: str,
) -> None:
    item = page.items[index]
    if not isinstance(item, PositionedBlock) or item.subtype != "bordered_box":
        raise ValueError(
            f"Item at index {index} is not a PositionedBlock with subtype 'bordered_box'"
        )
    item.raw["replacement_heading"] = replacement_heading
    item.raw["replacement_body"] = replacement_body


def insert_reflow_block_after(
    page: DocumentPage,
    after_index: int,
    text: str,
    bold: bool = False,
    size: Optional[float] = None,
    gap_before: Optional[float] = None,
    alignment: str = "auto",
    indent_x: float = 0.0,
    line_spacing: float = DEFAULT_LINE_SPACING
) -> None:
    if size is None:
        size = get_body_font_size(page) or DEFAULT_BODY_FONT_SIZE

    if gap_before is None:
        gap_before = get_typical_gap(page)

    block = _make_flow_block(
        page=page,
        text=text,
        bold=bold,
        size=size,
        gap_before=gap_before,
        alignment=alignment,
        indent_x=indent_x,
        line_spacing=line_spacing
    )
    page.items.insert(after_index + 1, block)


def append_blank_page(
    doc: DocumentBlueprint,
    template_page: Optional[DocumentPage] = None
) -> DocumentPage:
    """
    Creates an empty page.
    Inherits dimensions/margins from template if provided.
    """
    if template_page:
        new_page = copy.deepcopy(template_page)
        new_page.items = []
    else:
        new_page = DocumentPage(
            width=595.22,
            height=DEFAULT_PAGE_HEIGHT,
            margin_top=DEFAULT_PAGE_MARGIN,
            margin_bottom=50.0,
            margin_left=DEFAULT_PAGE_MARGIN,
            margin_right=DEFAULT_PAGE_MARGIN,
            main_column_width=451.22,
            items=[],
            headers_raw=[],
            footers_raw=[],
            base_x=DEFAULT_PAGE_MARGIN
        )

    doc.pages.append(new_page)
    return new_page


def clear_page_content(page: DocumentPage) -> None:
    """Strips all body elements, preserving headers/footers and page dimensions."""
    page.items.clear()

def apply_edit_commands(doc: DocumentBlueprint, commands: List[Dict[str, Any]]) -> DocumentBlueprint:
    """
    Apply a list of editing commands to a DocumentBlueprint.
    Mutates the document in place and returns it.

    Supported commands:
      - delete         → page, block_index
      - replace_text   → page, block_index, new_text
      - insert_after   → page, after_block_index, text, [bold, size, alignment]
                         after_block_index = -1 means "insert at the very top"
      - reorder        → page, new_order (list of ints)
      - clear_page     → page
    """
    for cmd in commands:
        print(f"  EXEC: {cmd}")
        cmd_type = cmd.get("cmd")
        page_idx = cmd.get("page", 0)
        if page_idx >= len(doc.pages):
            continue

        page = doc.pages[page_idx]

        if cmd_type == "delete":
            idx = cmd.get("block_index")
            if 0 <= idx < len(page.items):
                delete_item(page, idx)

        elif cmd_type == "replace_text":
            idx = cmd.get("block_index")
            new_text = cmd.get("new_text", "")
            if 0 <= idx < len(page.items) and isinstance(page.items[idx], ReflowBlock):
                replace_reflow_block_text(page, idx, new_text)

        elif cmd_type == "insert_after":
            after_idx = cmd.get("after_block_index", -1)
            text = cmd.get("text", "")
            if not text.strip():
                continue

            bold = cmd.get("bold", False)
            size = cmd.get("size")
            alignment = cmd.get("alignment", "justify")

                                                                                    
            if after_idx == -1:
                                                                                        
                pass                                              

            if after_idx < len(page.items):
                insert_reflow_block_after(
                    page,
                    after_idx,
                    text,
                    bold=bold,
                    size=size,
                    alignment=alignment
                )
            else:
                                                                      
                                                                     
                insert_reflow_block_after(
                    page,
                    len(page.items) - 1,
                    text,
                    bold=bold,
                    size=size,
                    alignment=alignment
                )

        elif cmd_type == "reorder":
            new_order = cmd.get("new_order", [])
            if len(new_order) == len(page.items):
                page.items = [page.items[i] for i in new_order]

        elif cmd_type == "clear_page":
            clear_page_content(page)

    return doc

                                                             
                      
                                                             


def rebuild_pdf_from_base64(
    b64_pdf: str,
    output_pdf: str,
    page_limit: int = 10,
) -> list[dict[str, Any]]:
    """
    Full round‑trip test from a base64 PDF:
    1. Decode base64 → temp file
    2. Extract raw JSON
    3. Convert to DocumentBlueprint (clustering + margin detection)
    4. Layout & paginate back to raw JSON
    5. Render to PDF
    """
    import tempfile

                            
    pdf_bytes = base64.b64decode(b64_pdf)

                                   
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name

    try:
                                 
        trace_log(f"reading uploaded PDF via temporary file {tmp_path}")
        raw_json = extract_pdf_blueprint(tmp_path, page_limit)
        raw_pages = json.loads(raw_json)

                                                           
        trace_log("Converting to semantic document (with clustering)...")
        sem_doc = build_document_blueprint(raw_pages)

                                                      
        trace_log("Laying out and paginating...")
        final_raw_pages = export_render_pages(sem_doc)

                         
        trace_log(f"Rendering to {output_pdf} ...")
        render_pdf_blueprint(json.dumps(final_raw_pages), output_pdf)
        trace_log(f"rebuilt PDF written to {output_pdf}")
        return final_raw_pages

    finally:
                            
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
