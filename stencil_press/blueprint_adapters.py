from .core import *
from .pdf_blueprint_io import render_pdf_blueprint
from .blueprint_model import *

class DoclingTableGridParser:
    """Converts structured table data into renderer-ready grid rows."""
                                                                    
                                                                           
                                                                
    @staticmethod
    def parse(table_data: Dict[str, Any]) -> List[List[Dict]]:
        """
        Convert table data to a grid of cells.
        Expected input: a dict from a structured "tables" list.
        Returns: list of rows, each row is list of cell dicts with keys:
            text, colspan, rowspan, is_bold, size.
        """
                                                                      
                                                   
        rows = table_data.get("rows", [])
        if not rows:
            return []
        grid = []
        for r in rows:
            row_cells = []
            for cell in r:
                row_cells.append({
                    "text": cell.get("text", ""),
                    "colspan": cell.get("colspan", 1),
                    "rowspan": cell.get("rowspan", 1),
                    "is_bold": cell.get("is_bold", False),
                    "size": cell.get("size", DEFAULT_BODY_FONT_SIZE)
                })
            grid.append(row_cells)
        return grid


class DoclingBlueprintAdapter:
    def __init__(self, docling_json_data: Dict[str, Any]):
        self.docling_data = docling_json_data

    @staticmethod
    def _get_page_elements(page_num: int, docling_data: Dict) -> List[Dict]:
        """Collect all texts, groups (list items), and tables belonging to a page."""
        texts = docling_data.get("texts", [])
        groups = docling_data.get("groups", [])
        tables = docling_data.get("tables", [])
        
        elements = []
        
                   
        for text in texts:
            prov = text.get("prov", [])
            if prov and prov[0].get("page_no") == page_num:
                elements.append({
                    "type": "text",
                    "data": text,
                    "bbox": prov[0]["bbox"]
                })
        
                                                                      
        for grp in groups:
            if grp.get("label") != "list":
                continue
            prov = grp.get("prov", [])
            if prov and prov[0].get("page_no") == page_num:
                                                
                for child_ref in grp.get("children", []):
                    if "$ref" in child_ref:
                        ref = child_ref["$ref"]
                        if "/texts/" in ref:
                            idx = int(ref.split("/")[-1])
                            if idx < len(texts):
                                elements.append({
                                    "type": "list_item",
                                    "data": texts[idx],
                                    "bbox": prov[0]["bbox"]                    
                                })
        
                    
        for tbl in tables:
            prov = tbl.get("prov", [])
            if prov and prov[0].get("page_no") == page_num:
                elements.append({
                    "type": "table",
                    "data": tbl,
                    "bbox": prov[0]["bbox"]
                })
        
                                                                                      
                                                                       
        elements.sort(key=lambda e: e["bbox"]["t"], reverse=True)
        return elements

    def run(self) -> DocumentBlueprint:
        doc = DocumentBlueprint()
        pages_dict = self.docling_data.get("pages", {})
        
                                                                            
        if not pages_dict:
                                                                  
            page_nums = set()
            for text in self.docling_data.get("texts", []):
                prov = text.get("prov", [])
                if prov:
                    page_nums.add(prov[0].get("page_no"))
                                                    
            default_pw, default_ph = DEFAULT_PAGE_WIDTH, DEFAULT_PAGE_HEIGHT
            for pn in sorted(page_nums):
                pages_dict[str(pn)] = {"size": {"width": default_pw, "height": default_ph}}
        
        for page_num_str, page_info in pages_dict.items():
            page_num = int(page_num_str)
            pw = page_info["size"]["width"]
            ph = page_info["size"]["height"]
            
                                                                                    
            margin_left = DEFAULT_PAGE_MARGIN
            margin_right = DEFAULT_PAGE_MARGIN
            margin_top = DEFAULT_PAGE_MARGIN
            margin_bottom = 50.0
            
            sem_page = DocumentPage(
                width=pw,
                height=ph,
                margin_top=margin_top,
                margin_bottom=margin_bottom,
                margin_left=margin_left,
                margin_right=margin_right,
                main_column_width=pw - margin_left - margin_right,
                base_x=margin_left
            )
            
            elements = self._get_page_elements(page_num, self.docling_data)
            prev_y1 = None
            
            for elem in elements:
                bbox = elem["bbox"]
                                                                                    
                                                               
                x0 = bbox["l"]
                y0 = bbox["b"]           
                y1 = bbox["t"]        
                
                                                                                                  
                gap = max(0.0, y0 - prev_y1) if prev_y1 is not None else (y0 - margin_top)
                gap = min(gap, 60.0)                    
                
                if elem["type"] == "table":
                                        
                    table_grid = DoclingTableGridParser.parse(elem["data"])
                    if table_grid:
                                                                         
                        raw_table = {
                            "type": "table",
                            "rows": table_grid,
                            "x_pos": x0,
                            "y_pos": y0,
                            "y1_pos": y1,
                            "table_width_pt": pw - x0 - margin_right,
                            "n_cols": len(table_grid[0]) if table_grid else 0,
                            "n_rows": len(table_grid),
                            "col_widths": {"pt": None},
                            "row_heights": None
                        }
                        fixed_block = PositionedBlock(
                            subtype="table",
                            raw=raw_table,
                            original_x=x0,
                            original_gap_before=gap,
                            original_height=y1 - y0
                        )
                        sem_page.items.append(fixed_block)
                        prev_y1 = y1
                    continue
                
                                        
                text_data = elem["data"]
                text_content = text_data.get("text", "").strip()
                if not text_content:
                    continue
                
                label = text_data.get("label", "text")
                                                     
                is_bold = (label == "section_header") or (label == "list_item") or (label == "title")
                font_size = DEFAULT_HEADING_FONT_SIZE if label == "section_header" else (DEFAULT_LIST_FONT_SIZE if label == "list_item" else DEFAULT_BODY_FONT_SIZE)
                
                                                                                      
                if label == "section_header":
                    gap = max(gap, 20.0)                               
                
                alignment = "right" if contains_arabic(text_content) else "auto"
                
                                                                   
                flow = ReflowBlock(
                    spans=[TextRun(text=text_content, bold=is_bold, size=font_size)],
                    original_x=x0,
                    original_gap_before=gap,
                    width=pw - x0 - margin_right,
                    alignment=alignment,
                    line_spacing=DEFAULT_LINE_SPACING
                )
                sem_page.items.append(flow)
                prev_y1 = y1
            
            doc.pages.append(sem_page)
        
        return doc


def normalize_arabic_text(text: str) -> str:
    """Convert Arabic presentation forms to canonical (standard) forms."""
    return unicodedata.normalize('NFKC', text)

def normalize_arabic_text_tree(data):
    """Recursively traverse dict/list and normalize string values."""
    if isinstance(data, dict):
        return {k: normalize_arabic_text_tree(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [normalize_arabic_text_tree(item) for item in data]
    elif isinstance(data, str):
        return normalize_arabic_text(data)
    else:
        return data

def render_docling_json_pdf(
    docling_input: Union[str, Dict[str, Any]],
    output_pdf: str = "docling_output.pdf"
) -> str:
    """
    docling_input can be:
      - a file path (string) to a JSON file, or
      - a dictionary (the parsed JSON)
    """
                    
    if isinstance(docling_input, str):
        with open(docling_input, "r", encoding="utf-8") as f:
            docling_data = json.load(f)
    else:
        docling_data = docling_input

                                                       
    docling_data = normalize_arabic_text_tree(docling_data)

                                         
    adapter = DoclingBlueprintAdapter(docling_data)
    sem_doc = adapter.run()
    final_raw_pages = export_render_pages(sem_doc)
    render_pdf_blueprint(json.dumps(final_raw_pages), output_pdf)
    trace_log(f"Structured render written to {output_pdf}")
    return output_pdf

                                                                                                                                                                         
                                                                                                                                                                         
                                                                                                                                                              
                                                                                                                                                                         
                                                                                                                                                                         


class SimpleHtmlTableParser(HTMLParser):
    """Converts simple HTML tables into renderer-ready grid rows."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.current_row = []
        self.current_cell = None
        self.in_cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.current_row = []
        elif tag in ("td", "th"):
            self.in_cell = True
                                
            self.current_cell = {
                "text": "",
                "colspan": 1,
                "rowspan": 1,
                "is_bold": (tag == "th"),
                "size": DEFAULT_BODY_FONT_SIZE
            }
            for attr, val in attrs:
                if attr == "colspan" and val.isdigit():
                    self.current_cell["colspan"] = int(val)
                elif attr == "rowspan" and val.isdigit():
                    self.current_cell["rowspan"] = int(val)
        elif tag == "br":
            if self.in_cell:
                self.current_cell["text"] += " "

    def handle_endtag(self, tag):
        if tag == "tr":
            self.rows.append(self.current_row)
        elif tag in ("td", "th"):
            self.in_cell = False
            self.current_cell["text"] = self.current_cell["text"].strip()
            self.current_row.append(self.current_cell)

    def handle_data(self, data):
        if self.in_cell and self.current_cell:
            self.current_cell["text"] += data


class BlockTreeBlueprintAdapter:
    def __init__(self, document_json_data: Dict[str, Any]):
        self.block_tree = document_json_data

    @staticmethod
    def _strip_html(html_str: str) -> str:
        """Strips tags but replaces <br> with newlines."""
        html_str = re.sub(r'<br\s*/?>', '\n', html_str, flags=re.IGNORECASE)
        return re.sub(r'<[^>]+>', '', html_str).strip()

    @staticmethod
    def _is_bold(html_str: str) -> bool:
        return "<b>" in html_str or "<strong>" in html_str

    def run(self) -> DocumentBlueprint:
        doc = DocumentBlueprint()

        for page_data in self.block_tree.get("children", []):
            if page_data.get("block_type") != "Page":
                continue

            page_bbox = page_data.get("bbox", [0, 0, DEFAULT_PAGE_WIDTH, DEFAULT_PAGE_HEIGHT])
            pw, ph = page_bbox[2], page_bbox[3]
            
                                          
            sem_page = DocumentPage(
                width=pw,
                height=ph,
                margin_top=DEFAULT_PAGE_MARGIN,
                margin_bottom=50.0,
                margin_left=DEFAULT_PAGE_MARGIN,
                margin_right=DEFAULT_PAGE_MARGIN,
                main_column_width=pw - 144.0,
                base_x=DEFAULT_PAGE_MARGIN
            )

            prev_y1 = None

            for block in page_data.get("children", []):
                block_type = block.get("block_type")
                bbox = block.get("bbox", [DEFAULT_PAGE_MARGIN, 0, pw - DEFAULT_PAGE_MARGIN, 10.0])
                html_content = block.get("html", "")
                
                x_pos = bbox[0]
                y_pos = bbox[1]
                y1_pos = bbox[3]
                
                                        
                gap = max(0.0, y_pos - prev_y1) if prev_y1 is not None else (y_pos - sem_page.margin_top)
                                                                   
                gap = min(gap, 60.0) 

                if block_type in ("Text", "Title", "SectionHeader"):
                    text = self._strip_html(html_content)
                    if not text:
                        continue
                        
                    is_bold = self._is_bold(html_content)
                    
                                                                                  
                    bbox_height = y1_pos - y_pos
                    font_size = DEFAULT_BODY_FONT_SIZE
                    if block_type == "Title" or "<b>المادة</b>" in html_content:
                        font_size = DEFAULT_HEADING_FONT_SIZE
                        is_bold = True
                    elif bbox_height > 20: 
                        font_size = 12.0

                                          
                    flow = ReflowBlock(
                        spans=[TextRun(text=text, bold=is_bold, size=font_size)],
                        original_x=x_pos,
                        original_gap_before=gap,
                        width=max(100.0, pw - x_pos - DEFAULT_PAGE_MARGIN),                      
                        alignment="right" if self._contains_arabic(text) else "left"
                    )
                    sem_page.items.append(flow)

                elif block_type in ("Table", "Form"):
                                                                            
                    parser = SimpleHtmlTableParser()
                    parser.feed(html_content)
                    
                    raw_table_elem = {
                        "type": "table",
                        "x_pos": x_pos,
                        "y_pos": y_pos,
                        "y1_pos": y1_pos,
                        "rows": parser.rows,
                        "table_width_pt": pw - x_pos - DEFAULT_PAGE_MARGIN,
                    }
                    
                    fixed = PositionedBlock(
                        subtype="table",
                        raw=raw_table_elem,
                        original_x=x_pos,
                        original_gap_before=gap,
                        original_height=y1_pos - y_pos
                    )
                    sem_page.items.append(fixed)
                
                prev_y1 = y1_pos

            doc.pages.append(sem_page)

        return doc

    @staticmethod
    def _contains_arabic(text: str) -> bool:
        return any('؀' <= c <= 'ۿ' for c in text)


def render_block_tree_json_pdf(document_json: Dict[str, Any], output_pdf: str = "test_results/block_json_render.pdf"):
    """
    Render a block-oriented document JSON payload without model calls.
    """
    trace_log("Parsing block JSON...")
    adapter = BlockTreeBlueprintAdapter(document_json)
    
    try:
        doc = adapter.run()
        trace_log(f"Parsed {len(doc.pages)} pages.")
    except Exception as e:
        trace_log(f"Block JSON parsing error: {e}")
        raise e

    trace_log("Preparing page layout...")
    final_raw_pages = export_render_pages(doc)

    trace_log("Rendering PDF...")
    os.makedirs(os.path.dirname(output_pdf), exist_ok=True)
    
    try:
        render_pdf_blueprint(json.dumps(final_raw_pages), output_pdf)
        trace_log(f"Block JSON render written to {output_pdf}")
    except Exception as e:
        trace_log(f"Error during PDF generation: {e}")
        raise e

    return output_pdf
