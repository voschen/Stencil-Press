from .core import *
from .pdf_blueprint_io import extract_pdf_blueprint, render_pdf_blueprint
from .blueprint_model import *

MODEL_NAME = os.getenv("STENCIL_PRESS_MODEL", "deepseek/deepseek-v4-flash")
openai_client = None

total_tokens = {
    "prompt": 0, 
    "completion": 0
}

_token_lock = threading.Lock()


def get_openai_client():
    global openai_client
    if openai_client is not None:
        return openai_client

    api_key = os.getenv("STENCIL_PRESS_OPENROUTER_KEY") or os.getenv("OPEN_ROUTER_API_KEY")
    if not api_key:
        raise ValueError("Set STENCIL_PRESS_OPENROUTER_KEY before running agentic PDF workflows")

    openai_client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key
    )
    return openai_client


                                                             
           
                                                             

def parse_json_slice(raw, start_char="{", end_char="}"):

    start = raw.find(start_char)
    end = raw.rfind(end_char) + 1

    if start == -1 or end == 0:
        raise ValueError("Could not locate JSON object in LLM response")

    text = raw[start:end]

    text = re.sub(r'[\x00-\x1f\x7f]', ' ', text)

    return json.loads(text)


def call_text_model(label="llm", response_format=None, **kwargs):

    for attempt in range(3):

        try:
            t0 = time.time()

            if response_format:
                kwargs["response_format"] = response_format

            resp = get_openai_client().chat.completions.create(
                model=MODEL_NAME,
                **kwargs
            )

            usage = resp.usage

            if usage:

                with _token_lock:
                    total_tokens["prompt"] += usage.prompt_tokens
                    total_tokens["completion"] += usage.completion_tokens

                trace_log(
                    f"[{label}] "
                    f"{usage.prompt_tokens}p + "
                    f"{usage.completion_tokens}c | "
                    f"{time.time() - t0:.1f}s"
                )

            return resp.choices[0].message.content

        except Exception as e:

            trace_log(f"[{label}] attempt {attempt+1} failed: {e}")

            time.sleep(5 * (attempt + 1))

    raise RuntimeError(f"call_text_model [{label}] failed after retries")

def write_document_debug_snapshot(doc: DocumentBlueprint, output_path: str) -> None:
    """Write a JSON file showing every block on every page, including headers and footers."""
    pages_out = []
    for page_idx, page in enumerate(doc.pages):
        page_info = {
            "page_index": page_idx,
            "headers": [],
            "body": [],
            "footers": []
        }
                 
        for h in page.headers_raw:
            text = " ".join(
                seg.get("text", "")
                for line in h.get("lines", [])
                for seg in line.get("segments", [])
            )
            page_info["headers"].append({
                "type": h.get("type", "unknown"),
                "preview": text[:120]
            })
                      
        for item in page.items:
            if isinstance(item, ReflowBlock):
                text = "\n".join(item.pre_wrapped_lines) if item.pre_wrapped_lines else " ".join(span.text for span in item.spans)
                page_info["body"].append({
                    "type": "flow",
                    "preview": text[:120]
                })
            elif isinstance(item, PositionedBlock):
                subtype = item.subtype or "fixed"
                preview = ""
                if item.raw.get("lines"):
                    preview = " ".join(seg.get("text","") for line in item.raw["lines"] for seg in line.get("segments",[]))[:120]
                page_info["body"].append({
                    "type": f"fixed/{subtype}",
                    "preview": preview
                })
            else:
                page_info["body"].append({
                    "type": "unknown",
                    "preview": ""
                })
                 
        for f in page.footers_raw:
            text = " ".join(
                seg.get("text", "")
                for line in f.get("lines", [])
                for seg in line.get("segments", [])
            )
            page_info["footers"].append({
                "type": f.get("type", "unknown"),
                "preview": text[:120]
            })
        pages_out.append(page_info)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(pages_out, f, ensure_ascii=False, indent=2)
    logging.info(f"Final document state written to {output_path}")


SECTION_SPLITTER_INSTRUCTIONS = """
Split the requested document into contiguous drafting sections.

Return JSON with a "sections" list. Each item includes:
- "section_id": an integer starting at 1
- "title": a short working label
- "content": the exact text assigned to that section

Rules:
- Assign every sentence once.
- Keep the original wording.
- Preserve the order of the source text.
- Return only JSON.
"""

EDIT_PLANNER_INSTRUCTIONS = """
Plan how one content section should occupy the available document blocks.

Input includes the exact section text and a block inventory. Return a JSON object with a "commands" list. Commands:

- {"cmd": "delete", "page": <page>, "block_index": <index>}
- {"cmd": "keep", "page": <page>, "block_index": <index>}
- {"cmd": "replace", "page": <page>, "block_index": <index>, "instruction": "<what should be drafted>"}
- {"cmd": "insert_after", "page": <page>, "after_block_index": <index>, "instruction": "<what should be drafted>", "block_type": "paragraph|heading|list"}

Rules:
- Give each listed block one of delete, keep, or replace.
- Keep insert_after as an added block rather than a replacement.
- Instructions must refer only to the section text.
- after_block_index = -1 means insert at page start.
- Return only JSON.
"""

TEXT_DRAFTER_INSTRUCTIONS = """
Draft the final block text from the supplied section content.

Rules:
1. Use only the supplied section content.
2. For replace, return the complete new block text.
3. Use \n for line breaks and **text** for bold text.
4. For inserted headings, wrap the heading in **.
5. For inserted lists, separate items with newlines.

Return JSON with a "commands" list. Supported commands:
- {"cmd": "replace_text", "page": <page>, "block_index": <index>, "new_text": "<rich text>"}
- {"cmd": "insert_after", "page": <page>, "after_block_index": <index>, "text": "<rich text>", "bold": <bool>, "size": <float>, "alignment": "<justify|right|center>"}

Return only JSON.
"""

PAGE_CLEANUP_INSTRUCTIONS = """
Review one rendered page against the full brief and remove body blocks that do not belong.

Return JSON with a "commands" list containing only:
- {"cmd": "delete", "page": <page>, "block_index": <index>}
- {"cmd": "clear_page", "page": <page>}

Rules:
- Keep structural elements such as logos, borders, and page numbers.
- Return only JSON.
"""

def compose_section_split_prompt(user_brief: str) -> str:
    return f"""
Source content:
{user_brief[:12000]}

Create the section list.
"""

def compose_edit_plan_prompt(section_content: str, blocks_summary: str) -> str:
    return f"""
Section content:
{section_content}

Current block inventory:
{blocks_summary}

Plan the block edits.
"""

def compose_text_fill_prompt(section_content: str, instructions: List[Dict]) -> str:
    return f"""
Section source:
{section_content}

Drafting tasks:
{json.dumps(instructions, ensure_ascii=False, indent=2)}

Write the final block text.
"""

def summarize_document_blocks(doc: DocumentBlueprint, page_indices: Optional[List[int]] = None) -> str:
    """Create a compact summary of all blocks (or only selected pages)."""
    if page_indices is None:
        page_indices = list(range(len(doc.pages)))
    lines = []
    for p in page_indices:
        if p >= len(doc.pages):
            continue
        page = doc.pages[p]
        for bi, item in enumerate(page.items):
            if isinstance(item, ReflowBlock):
                text = (
                    "\n".join(item.pre_wrapped_lines)
                    if item.pre_wrapped_lines
                    else " ".join(span.text for span in item.spans)
                )[:100]
                lines.append(f"Page {p}, Block {bi} (text): {text}")
            elif isinstance(item, PositionedBlock):
                subtype = item.subtype or "fixed"
                preview = ""
                if item.raw.get("lines"):
                    preview = " ".join(
                        seg.get("text", "")
                        for line in item.raw["lines"]
                        for seg in line.get("segments", [])
                    )[:80]
                lines.append(f"Page {p}, Block {bi} ({subtype}): {preview}")
    return "\n".join(lines)


def parse_edit_commands(raw_json: str) -> List[Dict]:
    """Robust JSON parsing with markdown fence fallback."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError:
        match = re.search(r'```(?:json)?\s*(\{.*\})\s*```', raw_json, re.DOTALL)
        if match:
            data = json.loads(match.group(1))
        else:
            raise ValueError(f"Could not parse JSON: {raw_json[:200]}")
    return data.get("commands", [])


def split_brief_into_sections(user_brief: str) -> List[Dict]:
    prompt = compose_section_split_prompt(user_brief)
    raw = call_text_model(
        label="sectioner",
        temperature=0,
        messages=[
            {"role": "system", "content": SECTION_SPLITTER_INSTRUCTIONS},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    data = json.loads(raw)
    return data.get("sections", [])


def plan_section_edits(
    section: Dict,
    doc: DocumentBlueprint,
    page_indices: Optional[List[int]] = None,
) -> List[Dict]:
    blocks_summary = summarize_document_blocks(doc, page_indices)
    prompt = compose_edit_plan_prompt(section["content"], blocks_summary)
    raw = call_text_model(
        label=f"reason_s{section['section_id']}",
        temperature=0,
        messages=[
            {"role": "system", "content": EDIT_PLANNER_INSTRUCTIONS},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return parse_edit_commands(raw)


def write_section_edits(
    section_content: str,
    reasoning_commands: List[Dict],
) -> List[Dict]:
                                          
    write_instructions = [
        {
            "cmd": c["cmd"],
            "page": c.get("page"),
            "block_index": c.get("block_index") if c["cmd"] == "replace" else c.get("after_block_index"),
            "after_block_index": c.get("after_block_index") if c["cmd"] == "insert_after" else None,
            "instruction": c["instruction"],
            "block_type": c.get("block_type", "paragraph"),
        }
        for c in reasoning_commands
        if c["cmd"] in ("replace", "insert_after")
    ]
    if not write_instructions:
        return []

    prompt = compose_text_fill_prompt(section_content, write_instructions)
    raw = call_text_model(
        label=f"write_s{reasoning_commands[0].get('section_id', 0)}",
        temperature=0,
        messages=[
            {"role": "system", "content": TEXT_DRAFTER_INSTRUCTIONS},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return parse_edit_commands(raw)


def find_page_cleanup_edits(page_idx: int, sem_doc: DocumentBlueprint, user_brief: str) -> List[Dict]:
    if page_idx >= len(sem_doc.pages):
        return []
    page = sem_doc.pages[page_idx]
    blocks_text = []
    for bi, item in enumerate(page.items):
        if isinstance(item, ReflowBlock):
            text = (
                "\n".join(item.pre_wrapped_lines)
                if item.pre_wrapped_lines
                else " ".join(span.text for span in item.spans)
            )[:200]
            blocks_text.append(f"[BLOCK {page_idx}:{bi}] {text}")
        elif isinstance(item, PositionedBlock):
            subtype = item.subtype or "fixed"
            preview = ""
            if item.raw.get("lines"):
                preview = " ".join(
                    seg.get("text", "")
                    for line in item.raw["lines"]
                    for seg in line.get("segments", [])
                )[:200]
            blocks_text.append(f"[BLOCK {page_idx}:{bi}] ({subtype}) {preview}")
        else:
            blocks_text.append(f"[BLOCK {page_idx}:{bi}] (unknown)")

    prompt = f"""Full user brief:
{user_brief[:8000]}

Current page {page_idx} blocks:
{chr(10).join(blocks_text) if blocks_text else '(empty page)'}

Which blocks should be deleted?"""

    raw = call_text_model(
        label=f"validator_p{page_idx}",
        temperature=0,
        messages=[
            {"role": "system", "content": PAGE_CLEANUP_INSTRUCTIONS},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return parse_edit_commands(raw)


                                                            
                                                     
                                                            

def revise_pdf_from_brief(
    pdf_b64: str,
    user_request: str,
    output_pdf: str,
    page_limit: int = 10,
    trace_report_path: str = "revision_trace.json",
):
    import tempfile

                                                                                          
    def summarize_document_blocks(doc: DocumentBlueprint, page_indices=None) -> str:
        if page_indices is None:
            page_indices = list(range(len(doc.pages)))
        lines = []
        for p in page_indices:
            if p >= len(doc.pages):
                continue
            page = doc.pages[p]
            for bi, item in enumerate(page.items):
                if isinstance(item, ReflowBlock):
                    text = (
                        "\n".join(item.pre_wrapped_lines)
                        if item.pre_wrapped_lines
                        else " ".join(span.text for span in item.spans)
                    )[:100]
                    lines.append(f"Page {p}, Block {bi} (text): {text}")
                elif isinstance(item, PositionedBlock):
                    subtype = item.subtype or "fixed"
                    preview = ""
                    if item.raw.get("lines"):
                        preview = " ".join(
                            seg.get("text", "")
                            for line in item.raw["lines"]
                            for seg in line.get("segments", [])
                        )[:80]
                    lines.append(f"Page {p}, Block {bi} ({subtype}): {preview}")
        return "\n".join(lines)

    pdf_bytes = base64.b64decode(pdf_b64)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name

    try:
        trace_log(f"reading uploaded PDF via temporary file {tmp_path}")
        raw_json = extract_pdf_blueprint(tmp_path, page_limit)
        raw_pages = json.loads(raw_json)
        sem_doc = build_document_blueprint(raw_pages)

                                                      
        trace_log("Sectioning user brief...")
        sections = split_brief_into_sections(user_request)
        trace_log(f"  → {len(sections)} sections created.")

                                                        
        all_edit_commands = []
        reasoning_log = []                                    

        for sec in sections:
            if not sec["content"].strip():
                continue
            trace_log(f"Processing section {sec['section_id']}: {sec['title'][:50]}...")

                                                            
            reasoning_cmds = plan_section_edits(sec, sem_doc)
            trace_log(f"  Reasoning: {len(reasoning_cmds)} commands")

                                                           
            reasoning_log.append({
                "section_id": sec["section_id"],
                "title": sec["title"],
                "section_content_snippet": sec["content"][:500],                                   
                "blocks_summary": summarize_document_blocks(sem_doc),
                "commands": reasoning_cmds,
            })

                                                                            
            immediate_cmds = [c for c in reasoning_cmds if c["cmd"] in ("delete", "keep")]
            text_cmds = [c for c in reasoning_cmds if c["cmd"] in ("replace", "insert_after")]

                                                                                
            apply_edit_commands(sem_doc, immediate_cmds)

                                                                    
            if text_cmds:
                writing_cmds = write_section_edits(sec["content"], text_cmds)
                trace_log(f"  Writing: {len(writing_cmds)} full-text commands")
                all_edit_commands.extend(writing_cmds)

                                                                      
        reasoning_log_path = trace_report_path.replace(".json", "_planning.json")
        with open(reasoning_log_path, "w", encoding="utf-8") as f:
            json.dump(reasoning_log, f, ensure_ascii=False, indent=2)
        logging.info(f"Reasoning log written to {reasoning_log_path}")

                                                                     
        trace_log(f"Executing {len(all_edit_commands)} writing commands...")
        apply_edit_commands(sem_doc, all_edit_commands)

                                    
        trace_log("Running validator on all pages...")
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {
                executor.submit(find_page_cleanup_edits, p, sem_doc, user_request): p
                for p in range(len(sem_doc.pages))
            }
            for future in as_completed(futures):
                page = futures[future]
                try:
                    cmds = future.result()
                    if cmds:
                        apply_edit_commands(sem_doc, cmds)
                        trace_log(f"  Validator page {page}: {len(cmds)} cleanups")
                except Exception as e:
                    trace_log(f"Validator error page {page}: {e}")

                                          
        if trace_report_path:
            final_state_path = trace_report_path.replace(".json", "_final_state.json")
            write_document_debug_snapshot(sem_doc, final_state_path)

                           
        trace_log("Laying out and rendering...")
        final_raw_pages = export_render_pages(sem_doc)
        render_pdf_blueprint(json.dumps(final_raw_pages), output_pdf)
        trace_log(f"revised PDF written to {output_pdf}")

    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
