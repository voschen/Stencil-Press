from .core import *

class PageCapture:
    def __init__(self, fitz_page: fitz.Page, plumb_page: pdfplumber.page.Page):
        self.fitz_page = fitz_page
        self.plumb_page = plumb_page
        self.exclusion_bboxes: List[Tuple[float, float, float, float]] = []
        self.elements: List[PageArtifact] = []

    def add_exclusion(self, bbox: Tuple[float, float, float, float]):
        self.exclusion_bboxes.append(bbox)

    def is_excluded(self, bbox: Tuple[float, float, float, float], threshold: float = 0.1) -> bool:
        rect = fitz.Rect(bbox)
        for ex in self.exclusion_bboxes:
            if fitz.Rect(ex).intersects(rect):
                return True
        return False

class GridDetector:
    
                                                                 

    @staticmethod
    def _extract_text_from_bbox(fitz_page, bbox):
        bx0, by0, bx1, by1 = bbox
        text_dict = fitz_page.get_text("dict", clip=fitz.Rect(bx0, by0, bx1, by1))

        words_in_cell = []

        for block in text_dict.get("blocks", []):
            if block.get("type", 0) != 0: continue

            for line in block["lines"]:
                if line["bbox"][1] < by0 or line["bbox"][1] > by1:
                    continue

                for span in line["spans"]:
                    color = span.get("color", 0)
                    r = (color >> 16) & 0xFF
                    g = (color >> 8) & 0xFF
                    b = color & 0xFF
                    luminance = 0.299 * r + 0.587 * g + 0.114 * b
                    if luminance > 100:
                        continue                                    
                    sx0, sy0, sx1, sy1 = span["bbox"]
                    cx = (sx0 + sx1) / 2.0
                    if not (bx0 <= cx <= bx1):
                        continue
                    for word in span["text"].split():
                        if word.strip():
                            words_in_cell.append((span["bbox"][1], span["bbox"][0], word))
            
        if not words_in_cell: 
            return ""
            
        words_in_cell.sort(key=lambda item: (round(item[0] / 3) * 3, item[1]))
        return " ".join([item[2] for item in words_in_cell])

                                                                
                   
                                                   
                                   
                                                                                 

                            
                         
                                          

                                  
            
                                                       
                                                      
            
                                
                       
            
                                                                                
                                                              

    @staticmethod
    def _assign_text_via_fitz(fitz_page, col_xs, row_ys):
        words = fitz_page.get_text("words")
        n_cols = len(col_xs) - 1
        n_rows = len(row_ys) - 1
        
        grid = [["" for _ in range(n_cols)] for _ in range(n_rows)]
        cell_words = [[[] for _ in range(n_cols)] for _ in range(n_rows)]
        
        for w in words:
            x0, y0, x1, y1, text = w[:5]
            cx = (x0 + x1) / 2.0
            cy = (y0 + y1) / 2.0
            
            c_idx = -1
            for c in range(n_cols):
                if col_xs[c] <= cx <= col_xs[c+1]:
                    c_idx = c
                    break
                    
            r_idx = -1
            for r in range(n_rows):
                if row_ys[r] <= cy <= row_ys[r+1]:
                    r_idx = r
                    break
                    
            if c_idx != -1 and r_idx != -1:
                cell_words[r_idx][c_idx].append((y0, x0, text))
                
        for r in range(n_rows):
            for c in range(n_cols):
                words_in_cell = cell_words[r][c]
                if not words_in_cell:
                    grid[r][c] = ""
                else:
                                                                                   
                    words_in_cell.sort(key=lambda item: (round(item[0] / 3) * 3, item[1]))
                    grid[r][c] = " ".join([item[2] for item in words_in_cell])
                    
        return grid

    @staticmethod
    def extract(ctx: PageCapture):
        tables = ctx.plumb_page.find_tables(table_settings={
            "vertical_strategy": "lines",
            "horizontal_strategy": "lines",
            "snap_tolerance": 10,
            "join_tolerance": 6,
        })
        
        trace_table(Fore.RED + "tables/page: ", len(tables), Style.RESET_ALL)
        for t in tables:
                                                                      
            x_coords = set()
            for row_cells in t.rows:
                for cell in row_cells.cells:
                    if cell is None:
                        continue
                    x0, _, x1, _ = cell
                    x_coords.add(round(x0, 1))
                    x_coords.add(round(x1, 1))
            col_boundaries = sorted(x_coords)
            n_cols = len(col_boundaries) - 1
            
                                                      
            col_widths = {"pt": [round(col_boundaries[i+1] - col_boundaries[i], 1)
                                for i in range(n_cols)]}

                                                      
            y_coords = set()
            for row in t.rows:
                y_coords.add(round(row.bbox[1], 1))
                y_coords.add(round(row.bbox[3], 1))
            row_boundaries = sorted(y_coords)
            n_rows = len(row_boundaries) - 1
            
            row_heights = [round(row_boundaries[i+1] - row_boundaries[i], 1) for i in range(n_rows)]

            def find_col_idx(x):
                return min(range(len(col_boundaries)), key=lambda i: abs(col_boundaries[i] - x))

            def find_row_idx(y):
                return min(range(len(row_boundaries)), key=lambda i: abs(row_boundaries[i] - y))

            unique_cells = {}
            for row_cells in t.rows:
                for cell in row_cells.cells:
                    if cell is not None:
                        rounded_key = tuple(round(v, 1) for v in cell)
                        if rounded_key not in unique_cells:
                            unique_cells[rounded_key] = cell

            grid_cells = [[None for _ in range(n_cols)] for _ in range(n_rows)]


            for rounded_key, orig_cell in unique_cells.items():
                x0, y0, x1, y1 = rounded_key

                start_col = find_col_idx(x0)
                end_col = find_col_idx(x1)
                colspan = max(1, end_col - start_col)
                start_col = min(start_col, max(0, n_cols - 1))

                start_row = find_row_idx(y0)
                end_row = find_row_idx(y1)
                rowspan = max(1, end_row - start_row)
                start_row = min(start_row, max(0, n_rows - 1))

                _, size, is_bold = GridDetector._extract_cell_style(ctx, orig_cell)
                
                txt = GridDetector._extract_text_from_bbox(ctx.fitz_page, orig_cell).strip()

                existing = grid_cells[start_row][start_col]
                if existing is not None:
                    if (colspan * rowspan) <= (existing["colspan"] * existing["rowspan"]):
                        continue

                grid_cells[start_row][start_col] = {
                    "text": txt,
                    "size": size,
                    "is_bold": is_bold,
                    "colspan": colspan,
                    "rowspan": rowspan
                }
                
            covered = set()
            for r in range(n_rows):
                for c in range(n_cols):
                    if grid_cells[r][c] is not None:
                        rs = grid_cells[r][c]["rowspan"]
                        cs = grid_cells[r][c]["colspan"]
                        for dr in range(rs):
                            for dc in range(cs):
                                if dr == 0 and dc == 0:
                                    continue
                                covered.add((r + dr, c + dc))
            
            for r, c in covered:
                if r < n_rows and c < n_cols:
                    grid_cells[r][c] = None

            rows = []
            for r in range(n_rows):
                row_data = []
                for c in range(n_cols):
                    if grid_cells[r][c] is not None:
                        row_data.append(grid_cells[r][c])
                rows.append(row_data)

            table_bbox_h = t.bbox[3] - t.bbox[1]
            
            ctx.elements.append(PageArtifact(
                type="table",
                y_pos=t.bbox[1],
                y1_pos=t.bbox[3],
                x_pos=t.bbox[0],
                data={
                    "table_width_pt": round(t.bbox[2] - t.bbox[0], 1),
                    "rows": rows,
                    "col_widths": col_widths,
                    "row_heights": row_heights,
                    "n_cols": n_cols,
                    "n_rows": len(rows),
                }
            ))
            x0, y0, x1, y1 = t.bbox
            pad = 2
            ctx.add_exclusion((x0 - pad, y0 - pad, x1 + pad, y1 + pad))

    @staticmethod
    def _extract_cell_style(ctx: PageCapture, cell_bbox: Tuple[float, float, float, float]):
        clip = fitz.Rect(cell_bbox)
        cell_dict = ctx.fitz_page.get_text("dict", clip=clip)

        sizes = []
        is_bold = False
        for block in cell_dict.get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    sizes.append(span["size"])
                    if TypographyRules.is_bold_font(span["font"], span["flags"]):
                        is_bold = True

        avg_size = sum(sizes) / len(sizes) if sizes else DEFAULT_LIST_FONT_SIZE
        return "", TypographyRules.normalize_font_size(avg_size), is_bold

class ShapeDetector:
    @staticmethod
    def extract(ctx: PageCapture):
        drawings = ctx.fitz_page.get_drawings()
        trace_parser(f"Total drawings: {len(drawings)}")
        filtered_drawings = []
        for d in drawings:
            drawing_bbox = (d['rect'][0], d['rect'][1], d['rect'][2], d['rect'][3])
            if ctx.is_excluded(drawing_bbox):
                continue
            if not (abs(d['rect'][0] - d['rect'][2]) > 10 or abs(d['rect'][1] - d['rect'][3]) > 10):
                continue
            if d['fill'] is None:
                continue
            if not (d['fill'][0] < 0.2 and d['fill'][1] < 0.2 and d['fill'][2] < 0.2):
                continue
            filtered_drawings.append(d)
        trace_parser(f"Total remaining after filter: {len(filtered_drawings)}")
        filtered_drawings.sort(key=lambda d: d['rect'][1])

        groups = []
        for d in filtered_drawings:
            overlaps = False
            r = d['rect']
            if groups:
                for group in groups:
                    for rectangle in group:
                        a = rectangle['rect']
                        if (((max(a[1], a[3]) + 5 > r[1] > min(a[1], a[3]) - 5) or
                            (max(a[1], a[3]) + 5 > r[3] > min(a[1], a[3]) - 5)) and
                            ((max(a[0], a[2]) + 5 > r[0] > min(a[0], a[2]) - 5) or
                            (max(a[0], a[2]) + 5 > r[2] > min(a[0], a[2]) - 5))):

                            overlaps = True
                            break
                    if overlaps:
                        group.append(d)
                        break
                if not overlaps:
                    groups.append([d])
                    trace_parser(f"NEW GROUP started with: y0={r[1]:.1f} y1={r[3]:.1f} x0={r[0]:.1f} x1={r[2]:.1f}")
            else:
                groups.append([d])
                trace_parser(f"NEW GROUP started with: y0={r[1]:.1f} y1={r[3]:.1f} x0={r[0]:.1f} x1={r[2]:.1f}")

        trace_parser(f"Found {len(groups)} groups")

        for group in groups:
            minx = float('inf')
            maxx = float('-inf')
            miny = float('inf')
            maxy = float('-inf')
            for r in group:
                if r['rect'][0] < minx: minx = r['rect'][0]
                if r['rect'][3] < miny: miny = r['rect'][3]
                if r['rect'][1] > maxy: maxy = r['rect'][1]
                if r['rect'][2] > maxx: maxx = r['rect'][2]
            bbox = (minx, miny, maxx, maxy)

            page_w = ctx.fitz_page.rect.width
            page_h = ctx.fitz_page.rect.height

            if (maxx-minx)/page_w > 0.8 and  (maxy-miny)/page_h > 0.8:
                ctx.elements.append(PageArtifact(
                    type="page_border",
                    y_pos=miny,
                    y1_pos=maxy,
                    x_pos=minx,
                    data={
                        "border_pieces": [
                            (box['rect'][0], box['rect'][1], box['rect'][2], box['rect'][3])
                            for box in group
                        ]
                    }
                ))
                continue

            inner_lines = ShapeDetector._extract_inner_text(ctx, bbox)

            if not inner_lines: 
                continue

            ctx.elements.append(PageArtifact(
                type="bordered_box",
                y_pos=miny,
                y1_pos=maxy,
                x_pos=minx,
                data={
                    "lines": inner_lines,
                    "border_pieces": [
                        (box['rect'][0], box['rect'][1], box['rect'][2], box['rect'][3])
                        for box in group
                    ]
                }
            ))
            ctx.add_exclusion(bbox)

    @staticmethod
    def _extract_inner_text(ctx: PageCapture, bbox: Tuple[float, float, float, float]):
        clip = fitz.Rect(bbox)
        inner_dict = ctx.fitz_page.get_text("dict", clip=clip)

        lines = []
        for block in inner_dict.get("blocks", []):
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                segments = []
                for span in line["spans"]:
                    segments.append({
                        "text": span["text"],
                        "is_bold": TypographyRules.is_bold_font(span["font"], span["flags"]),
                        "size": TypographyRules.normalize_font_size(span["size"])
                    })
                if segments:
                    lines.append({
                        "segments": segments,
                        "y_pos": line["bbox"][1],
                        "y1_pos": line["bbox"][3],
                        "x_pos": line["bbox"][0],
                    })
        return lines

class ImageCollector:
    @staticmethod
    def extract(ctx: PageCapture, fitz_doc: fitz.Document):
        for img in ctx.fitz_page.get_images():
            xref = img[0]
            img_data = fitz_doc.extract_image(xref)["image"]
            img_b64 = base64.b64encode(img_data).decode()

            for bbox in ctx.fitz_page.get_image_rects(xref):
                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]
                ctx.elements.append(PageArtifact(
                    type="logo_placeholder",
                    y_pos=bbox[1],
                    y1_pos=bbox[3],
                    x_pos=bbox[0],
                    data={"b64": img_b64, "width": w, "height": h}
                ))

                      
                   
                                          
                                                    
                                                   
                                                                      
                          
                                         
                               
                                            
                                       
                                               
                                                                                            
                                                                                
                        
                                                                               
                                                      
                                      
                                                
                                                 
                                                
                                                     
                        


class TextFlowExtractor:
    @staticmethod
    def extract(ctx: PageCapture):
        text_dict = ctx.fitz_page.get_text("dict")
        for block in text_dict.get("blocks", []):
            if block["type"] != 0:
                continue
            if ctx.is_excluded(block["bbox"]):
                trace_parser("SKIPPING EXCLUDED BODY BLOCK: ", block["bbox"])
                continue
            
                                           
            raw_full_text = " ".join(
                span["text"]
                for line in block.get("lines", [])
                for span in line.get("spans", [])
            )
            first_span_text = " "
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if spans:
                    first_span_text = spans[0].get("text", " ")
                    break
            trace_intro_block = "Introduction" in raw_full_text or "Introduction" in first_span_text
            if trace_intro_block:
                trace_parser("intro block bbox: ", block["bbox"])
                trace_parser("intro line count: ", len(block.get("lines", [])))
                for line_idx, raw_line in enumerate(block.get("lines", [])):
                    raw_line_text = " ".join(span.get("text", " ") for span in raw_line.get("spans", []))
                    trace_parser(f"intro line {line_idx} bbox: ", raw_line.get("bbox"))
                    trace_parser(f"intro line {line_idx} text: ", raw_line_text)

                                           
            lines = []
            for line in block["lines"]:
                line_segments = []
                for span in line["spans"]:
                    segment = {
                        "text": span["text"],
                        "is_bold": TypographyRules.is_bold_font(span["font"], span["flags"]),
                        "size": TypographyRules.normalize_font_size(span["size"]),
                        "bbox": span["bbox"],                              
                    }
                    line_segments.append(segment)

                if line_segments:
                    lines.append({
                        "segments": line_segments,
                        "x_pos": line["bbox"][0],
                        "x1_pos": line["bbox"][2],                    
                        "y_pos": line["bbox"][1],
                        "y1_pos": line["bbox"][3],
                    })
            
            segments = [segment for line in lines for segment in line['segments']]
            
            if segments and " ".join(s["text"] for s in segments).strip():
                render_mode = TextFlowExtractor.classify_render_mode(block, lines, segments)
                final_text = " ".join(s["text"] for s in segments).strip()
                
                if trace_intro_block:
                    trace_parser("intro render mode: ", render_mode)
                    trace_parser("intro extracted text: ", final_text)
                
                for segment in segments:
                    segment.pop("bbox", None)
                
                                                                      
                                                                                          
                                                                                              
                min_x = min(line["x_pos"] for line in lines)
                
                                                                                                  
                max_x = max(line["x1_pos"] for line in lines)
                
                actual_width = max(0.0, max_x - min_x)
                y_pos = min(line["y_pos"] for line in lines)
                y1_pos = max(line["y1_pos"] for line in lines)

                ctx.elements.append(PageArtifact(
                    type="body",
                    y_pos=y_pos,
                    y1_pos=y1_pos,
                    x_pos=min_x,
                    data={
                        "width": actual_width,
                        "lines": lines,
                        "render_mode": render_mode,
                    }
                ))

    @staticmethod
    def classify_render_mode(block, lines, segments) -> str: 
        full_text = "".join(s["text"] for s in segments).strip()

        trace_log("\n=== CLASSIFYING BLOCK ===")
        trace_log(full_text[:300])                    
        trace_log("line count:", len(lines))

        line_texts = [
            "".join(s["text"] for s in line.get("segments", [])).strip()
            for line in lines
        ]

        non_empty_line_texts = [text for text in line_texts if text]

        if "....." in full_text:
            trace_log("-> fixed_lines because dotted leaders")
            return "fixed_lines"

        if "." * 3 in full_text and full_text.split() and full_text.split()[-1].isdigit():
            trace_log("-> fixed_lines because dotted-number pattern")
            return "fixed_lines"

        if len(lines) == 1 and len(lines[0].get("segments", [])) > 1:
            line_segments = lines[0]["segments"]
            gaps = []

            for prev, current in zip(line_segments, line_segments[1:]):
                prev_bbox = prev.get("bbox")
                current_bbox = current.get("bbox")

                if prev_bbox and current_bbox:
                    gaps.append(current_bbox[0] - prev_bbox[2])

            trace_log("gaps:", gaps)

            if any(gap > 20 for gap in gaps):
                trace_log("-> fixed_lines because large gaps")
                return "fixed_lines"

        if 0 < len(non_empty_line_texts) <= 3:
            avg_line_length = sum(len(text) for text in non_empty_line_texts) / len(non_empty_line_texts)

            trace_log("avg_line_length:", avg_line_length)

            if avg_line_length < 60:
                trace_log("-> fixed_lines because short lines")
                return "fixed_lines"

        trace_log("-> flow_paragraph")
        return "flow_paragraph"


                                            
             
                                            

class PdfBlueprintExtractor:
    def __init__(self, pdf_path: str, page_limit: int = 5):
        self.pdf_path = pdf_path
        self.page_limit = page_limit
        self.header_threshold = 75
        self.footer_threshold_offset = 50

    def run(self) -> List[Dict[str, Any]]:
        pages_data = []
        with fitz.open(self.pdf_path) as fitz_doc:
            with pdfplumber.open(self.pdf_path) as plumb_pdf:
                num_pages = min(len(plumb_pdf.pages), self.page_limit)
                for i in range(num_pages):
                    pages_data.append(self._process_page(i, fitz_doc, plumb_pdf))
        return pages_data

    def _process_page(self, page_num: int, fitz_doc, plumb_pdf) -> Dict[str, Any]:
        fitz_page = fitz_doc[page_num]
        plumb_page = plumb_pdf.pages[page_num]
        ctx = PageCapture(fitz_page, plumb_page)

        GridDetector.extract(ctx)
        
        ShapeDetector.extract(ctx)
        
        box_count = sum(1 for e in ctx.elements if e.type == "bordered_box")
        
        ImageCollector.extract(ctx, fitz_doc)
        TextFlowExtractor.extract(ctx)
        for elem in ctx.elements:
            if elem.type != "body":
                continue
            joined_text = "".join(segment.get("text", "") 
                                for line in elem.data.get("lines" , [])
                                for segment in line.get("segments", [])
                                )
            if "Introduction" not in joined_text:
                continue

        

        base_x = self._detect_baseline(ctx)

        ctx.elements.sort(key=lambda x: (round(x.y_pos), x.x_pos))
        footer_threshold = fitz_page.rect.height - self.footer_threshold_offset

        headers, body, footers = [], [], []
        for e in ctx.elements:
            if e.type == "logo_placeholder" or e.y_pos < self.header_threshold:
                headers.append(e.to_dict())
            elif e.y_pos > footer_threshold:
                footers.append(e.to_dict())
            else:
                body.append(e.to_dict())


        trace_log(f"--- Footers on page {page_num} ---")
        for f in footers:
            trace_log(f"  type={f['type']}, y_pos={f['y_pos']:.1f}, y1_pos={f['y1_pos']:.1f}, height={f['y1_pos']-f['y_pos']:.1f}")

        index = 0
        for item in headers:
            item['id'] = f"p{page_num}_b{index}"
            index += 1
        for item in body:
            item['id'] = f"p{page_num}_b{index}"
            index += 1
        for item in footers:
            item['id'] = f"p{page_num}_b{index}"
            index += 1

                            
        previous_bold = None
        previous_size = None
        previous_dict = None
        segment_list = []
        for item in body:
            if "lines" in item:
                for dict in item['lines']:
                    for mini_dict in dict['segments']:
                        
                        if mini_dict['is_bold'] == previous_bold and mini_dict['size'] == previous_size:
                            previous_dict['text'] = previous_dict['text'] + mini_dict['text']
                        else:
                            previous_dict = mini_dict
                            previous_bold = mini_dict['is_bold']
                            previous_size = mini_dict['size']
                            segment_list.append(mini_dict)
                    dict['segments'] = segment_list
                    segment_list = []
                    previous_dict = None
                    previous_bold = None
                    previous_size = None


        return {
            "headers": headers,
            "body": body,
            "footers": footers,
            "base_x": base_x,
            "page_height": fitz_page.rect.height,
            "page_width": fitz_page.rect.width,
        }

    def _detect_baseline(self, ctx: PageCapture) -> float:
        x_positions = []
        text_dict = ctx.fitz_page.get_text("dict")
        for b in text_dict.get("blocks", []):
            if b["type"] == 0 and not ctx.is_excluded(b["bbox"]):
                for l in b["lines"]:
                    x_positions.append(round(l["bbox"][0]))
        return Counter(x_positions).most_common(1)[0][0] if x_positions else 50.0

                                            
                  
                                            


class BlueprintPdfRenderer:
    def __init__(self, pages_data: List[Dict[str, Any]]):
        self.pages_data = pages_data


    def render(self, output_path: str):
        first = self.pages_data[0]
        default_pw = first.get("page_width", DEFAULT_PAGE_WIDTH)
        default_ph = first.get("page_height", 792.0)

        c = rl_canvas.Canvas(output_path, pagesize=(default_pw, default_ph))

        for page_idx, page in enumerate(self.pages_data):
            ph = page.get("page_height", default_ph)
            pw = page.get("page_width", default_pw)
            
                                    
            headers_count = len(page.get("headers", []))
            body_count = len(page.get("body", []))
            body_text_preview = ""
            if page.get("body") and len(page["body"]) > 0:
                first_body = page["body"][0]
                for line in first_body.get("lines", []):
                    for seg in line.get("segments", []):
                        body_text_preview += seg.get("text", "")
                body_text_preview = body_text_preview[:80].strip()
            trace_log(f"[BlueprintPdfRenderer.render] Page {page_idx}: {headers_count} headers, {body_count} body elements, first body text: '{body_text_preview}'")
            
            all_elements = page["headers"] + page["body"] + page["footers"]
            
                                                                         
            trace_log(f"\n[BlueprintPdfRenderer.render] PAGE {page_idx} ALL ELEMENTS:")
            for elem_idx, elem in enumerate(all_elements):
                y_pos = elem.get("y_pos", "N/A")
                y1_pos = elem.get("y1_pos", "N/A")
                if isinstance(y_pos, (int, float)):
                    y_pos = f"{y_pos:.1f}"
                if isinstance(y1_pos, (int, float)):
                    y1_pos = f"{y1_pos:.1f}"
                trace_log(f"  [elem {elem_idx}] type={elem.get('type')}, y_pos={y_pos}, y1_pos={y1_pos}")
            
                                      
            footers = page.get("footers", [])
            if footers:
                first_footer = footers[0]
                footer_text = ""
                try:
                    lines = first_footer.get("lines", [])
                    if lines:
                        first_line = lines[0]
                        segments = first_line.get("segments", [])
                        if segments:
                            footer_text = segments[0].get("text", "")
                except Exception:
                    footer_text = "[error extracting footer text]"
                trace_log(f"[BlueprintPdfRenderer.render] PAGE {page_idx} FIRST FOOTER TEXT: '{footer_text}'\n")
            else:
                trace_log(f"[BlueprintPdfRenderer.render] PAGE {page_idx} FIRST FOOTER TEXT: [no footers]\n")
            
            for elem_idx, elem in enumerate(all_elements):
                                                                                                     
                is_footer = elem in page.get("footers", [])
                if TRACE_LAYOUT_BOXES and is_footer:
                    c.setFillColorRGB(1, 0, 0)
                
                self._draw_element(c, elem, ph, pw)
                
                                             
                if TRACE_LAYOUT_BOXES and is_footer:
                    c.setFillColorRGB(0, 0, 0)
            
            c.showPage()

        c.save()

        for idx, page in enumerate(self.pages_data):
            body_count = len(page.get("body", []))
            trace_log(f"Rendering page {idx}, body elements: {body_count}")

    def _draw_element(self, c, elem: Dict[str, Any], ph: float, pw: float):
        t = elem["type"]
        if t in ("body", "paragraph"):
            self._draw_body(c, elem, ph)
        elif t == "table":
            self._draw_table(c, elem, ph, pw)
        elif t == "bordered_box":
            self._draw_bordered_box(c, elem, ph)
        elif t == "page_border":
            self._draw_bordered_box(c, elem, ph)
        elif t == "logo_placeholder":
            self._draw_image(c, elem, ph)
            
    def _draw_inline_segments(self, c, segments: List[Dict], x: float, rl_y: float):
            arabic_mode = any(contains_arabic(seg["text"]) for seg in segments)
            if arabic_mode:
                total_w = sum(
                    c.stringWidth(
                        shape_arabic_text(seg["text"]),
                        select_text_font(seg["is_bold"], seg["text"]),
                        seg["size"]
                    ) for seg in segments
                )
                cur_x = x + total_w
                for seg in segments:
                    text = shape_arabic_text(seg["text"])
                    font = select_text_font(seg["is_bold"], seg["text"])
                    sz = seg["size"]
                    w = c.stringWidth(text, font, sz)
                    cur_x -= w
                    c.setFont(font, sz)
                    
                                             
                    if sz > 14:
                        c.setFillColorRGB(0.11, 0.22, 0.33)                         
                    else:
                        c.setFillColorRGB(0.15, 0.15, 0.15)                          
                        
                    c.drawString(cur_x, rl_y, text)
            else:
                cur_x = x
                for seg in segments:
                    font = select_text_font(seg["is_bold"], seg["text"])
                    sz = seg["size"]
                    c.setFont(font, sz)
                    
                                             
                    if sz > 14:
                        c.setFillColorRGB(0.11, 0.22, 0.33)                         
                    else:
                        c.setFillColorRGB(0.15, 0.15, 0.15)                          
                        
                    c.drawString(cur_x, rl_y, seg["text"])
                    cur_x += c.stringWidth(seg["text"], font, sz)

    def _draw_body(self, c, elem: Dict[str, Any], ph: float):
                                                                        
        self._draw_fixed_lines(c, elem, ph)

                                                               
        if TRACE_LAYOUT_BOXES and elem.get("type") == "body":
            x = elem.get("x_pos", 0)
            y_top = elem.get("y_pos", 0)
            y_bottom = elem.get("y1_pos", 0)

                                                                         
                                                      
            lines = elem.get("lines", [])
            if lines:
                min_line_x = min(
                    line.get("x_pos", x)
                    for line in lines
                    if line.get("segments")
                )
                max_line_x = max(
                    line.get("x_pos", x) + sum(
                        c.stringWidth(seg["text"], select_text_font(seg["is_bold"], seg["text"]), seg["size"])
                        for seg in line["segments"]
                    )
                    for line in lines
                    if line.get("segments")
                )
                w = max(0.0, max_line_x - min_line_x)
            else:
                w = elem.get("width", 0)

            h = y_bottom - y_top
            if w > 0 and h > 0:
                rl_x = min_line_x if lines else x
                rl_y = ph - y_bottom
                c.saveState()
                c.setStrokeColorRGB(1, 0, 0)
                c.setLineWidth(0.5)
                c.rect(rl_x, rl_y, w, h, stroke=1, fill=0)
                c.restoreState()
    def _draw_fixed_lines(self, c, elem: Dict[str, Any], ph: float):
        block_width = elem.get("width")
        block_x = elem.get("x_pos")
        align = elem.get("alignment", "auto")

        for line in elem.get("lines", []):
            segments = line.get("segments", []) 
            if not segments:
                continue
            y1 = line.get("y1_pos") or line.get("y_pos") or line.get("y1", 0) 
            rl_y = ph - y1 + segments[0]["size"] * 0.2
            
                                                  
            draw_x = line.get("x_pos", block_x if block_x is not None else 0)
            
                                                                     
            if block_width and block_x is not None:
                arabic_mode = any(contains_arabic(seg["text"]) for seg in segments)
                
                                                          
                is_rtl = align == "right" or (align in ("auto", "justify") and arabic_mode)
                
                if is_rtl or align == "center":
                                                                              
                    total_w = sum(
                        c.stringWidth(
                            shape_arabic_text(seg["text"]) if arabic_mode else seg["text"],
                            select_text_font(seg["is_bold"], seg["text"]),
                            seg["size"]
                        ) for seg in segments
                    )
                    
                                                        
                    if is_rtl:
                        draw_x = block_x + block_width - total_w
                    elif align == "center":
                        draw_x = block_x + (block_width - total_w) / 2

            self._draw_inline_segments(c, segments, draw_x, rl_y)

    def _draw_bordered_box(self, c, elem: Dict[str, Any], ph: float):
                                                                                           
        c.setFillColorRGB(0, 0, 0)
        for x0, y0, x1, y1 in elem.get("border_pieces", []):
                                                                              
            c.rect(x0, ph - y1, x1 - x0, y1 - y0, fill=1, stroke=0)

        if 'replacement_body' in elem:
            pad = elem.get('box_padding', 6)
            trace_log(f"  [draw_box] y_pos={elem.get('y_pos')} y1_pos={elem.get('y1_pos')} ph={ph} pad={pad:.1f} x_pos={elem.get('x_pos')}")
            box_x = elem['x_pos'] + pad
            pieces = elem.get('border_pieces', [])
            box_width = (max(p[2] for p in pieces) if pieces else elem['x_pos'] + 200) - box_x - pad
            current_rl_y = ph - elem['y_pos'] - pad

            if elem.get('replacement_heading'):
                lines = elem.get('lines', [])
                size = lines[0]['segments'][0]['size'] if lines and lines[0].get('segments') else DEFAULT_BODY_FONT_SIZE
                heading_text = elem['replacement_heading']
                heading_font = ARABIC_FONT_BOLD if contains_arabic(heading_text) else "Helvetica-Bold"
                if contains_arabic(heading_text):
                    heading_text = shape_arabic_text(heading_text)
                c.setFont(heading_font, size)
                c.setFillColorRGB(0, 0, 0)
                current_rl_y -= size
                c.drawString(box_x, current_rl_y, heading_text)
                current_rl_y -= size * 0.8

            size = DEFAULT_BODY_FONT_SIZE
            body_text = elem['replacement_body']
            if contains_arabic(body_text):
                lines = body_text.split('\n') if '\n' in body_text else [body_text]
                processed = '<br/>'.join(escape(shape_arabic_text(line.strip())) for line in lines if line.strip())
                style = ParagraphStyle('box_ar', fontName=ARABIC_FONT, fontSize=size,
                                       leading=size * 1.3, textColor=rl_colors.black, alignment=2)
                para = Paragraph(processed, style)
            else:
                style = ParagraphStyle('box', fontName='Helvetica', fontSize=size,
                                       leading=size * 1.3, textColor=rl_colors.black)
                para = Paragraph(escape(body_text), style)
            _, h = para.wrapOn(c, box_width, 9999)
            para.drawOn(c, box_x, current_rl_y - h)
            return

        for line in elem.get("lines", []):
            segments = line.get("segments", [])
            if not segments:
                continue
            rl_y = ph - line["y1_pos"] + segments[0]["size"] * 0.2
            self._draw_inline_segments(c, segments, line["x_pos"], rl_y)

    def _draw_table(self, c, elem, ph, pw):
        grid, col_widths_pt, n_cols, n_rows = _build_table_grid(elem)
        if not grid or not grid[0]:
            return

        cell_styles = [
            ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ]

        t = Table(grid, colWidths=col_widths_pt, rowHeights=None)
        t.setStyle(TableStyle(cell_styles))

        available_w = elem.get("table_width_pt", pw)
        _, h = t.wrapOn(c, available_w, ph)
        t.drawOn(c, elem["x_pos"], ph - elem["y_pos"] - h)


    def _draw_image(self, c, elem: Dict[str, Any], ph: float):
        b64_data = elem.get("b64", "")
        if not b64_data:
            return
        w = elem.get("width", 100)
        h = elem.get("height", 100)
        if w <= 0 or h <= 0:
            trace_log(f"  [draw_image] SKIP — zero dimensions: w={w} h={h} id={elem.get('id')}")
            return
        trace_log(f"  [draw_image] id={elem.get('id')} x={elem.get('x_pos')} y1={elem.get('y1_pos')} w={w} h={h} ph={ph}")
        img_reader = ImageReader(io.BytesIO(base64.b64decode(b64_data)))
        c.drawImage(img_reader, elem["x_pos"], ph - elem["y1_pos"], width=w, height=h, mask="auto")


                                            
             
                                            

def extract_pdf_blueprint(pdf_path: str, page_limit: int = 60) -> str:
    processor = PdfBlueprintExtractor(pdf_path, page_limit)
    data = processor.run()
    return json.dumps(data, indent=2)   

def render_pdf_blueprint(raw_json: str, output_path: str):
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    data = json.loads(raw_json)
    renderer = BlueprintPdfRenderer(data   )
    renderer.render(output_path)

def inspect_arabic_text(pdf_path: str):
    """Quick test: extract first page and print all text found."""
    doc = fitz.open(pdf_path)
    page = doc[0]

    text_dict = page.get_text("dict")

    trace_log(f"\n{'='*60}")
    trace_log(f"Testing: {pdf_path}")
    trace_log(f"Page size: {page.rect.width:.0f} x {page.rect.height:.0f}")
    trace_log(f"{'='*60}")

    block_count = 0
    arabic_count = 0

    for block in text_dict.get("blocks", []):
        if block["type"] != 0:
            continue
        block_count += 1
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                arabic = contains_arabic(text)
                if arabic:
                    arabic_count += 1
                    reshaped = shape_arabic_text(text)
                    trace_log(f"  [ARABIC] raw='{text[:50]}' → reshaped='{reshaped[:50]}'")
                else:
                    trace_log(f"  [LATIN]  '{text[:60]}'")

    trace_log(f"\nSummary: {block_count} blocks, {arabic_count} Arabic spans found")
    doc.close()
