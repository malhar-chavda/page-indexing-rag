import os
import re
import json
import pypdf

# tuneable constants 
DOCS_DIR      = os.path.join(os.path.dirname(__file__), "docs")
INDEX_FILE    = os.path.join(os.path.dirname(__file__), "index.json")
SUMMARY_CHARS = 300          
MIN_PAGE_TEXT = 30           

#text helpers 
def _cleanup(text: str) -> str:
    """Remove lone surrogates and collapse whitespace."""
    text = text.encode("utf-16", "surrogatepass").decode("utf-16", "ignore")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    return text.strip()   #drops any character with errors

def _first_meaningful_line(text: str) -> str: #heading line finder
    """Return the first non-empty line of a page."""
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line 
    return ""

def _is_heading(line: str) -> bool:
    """
    Heuristic: a line is a section heading if it is:
      - non-empty and short (<=90 chars)
      - Title-Cased, ALL-CAPS, or starts with Chapter/Section/Part/Unit
      - does NOT look like a sentence (no period mid-line)
    """
    if not line or len(line) > 90:
        return False
    triggers = ("chapter", "section", "part", "unit", "module",
                "introduction", "conclusion", "appendix", "abstract",
                "overview", "background", "methodology", "results",
                "discussion", "references", "bibliography")
    lower = line.lower()
    if any(lower.startswith(t) for t in triggers):
        return True
    if re.match(r"^(chapter|section|part|unit)\s+\d", lower):
        return True
    words = line.split()
    if len(words) <= 8:  #lines with 8 words or less 
        # Title Case check
        alpha_words = [w for w in words if w[0].isalpha()] if words else []  #checks for capital alphabets 
        if alpha_words and all(w[0].isupper() for w in alpha_words):
            return True
        # ALL CAPS check
        if line == line.upper() and line.replace(" ", "").isalpha():
            return True
    return False
#NOTE: false positives and false negatives may occur!!!!!


def _make_summary(text: str) -> str:
    return text[:SUMMARY_CHARS].replace("\n", " ").strip() #returns summary of the page or doc

#PDF parser 
def _extract_pages(pdf_path: str) -> list[dict]:
    """Return a list of {page_number (1-indexed), text} dicts."""
    pages = []
    with open(pdf_path, "rb") as f:
        reader = pypdf.PdfReader(f)
        for i, page in enumerate(reader.pages, start=1): #index starts from 1  
            raw = page.extract_text() or "" #"" if no text extracted
            text = _cleanup(raw)  #cleanup removes unwanted characters
            if len(text) >= MIN_PAGE_TEXT: #only include pages with more than 30 characters 
                pages.append({"page_number": i, "text": text})
    return pages

#  tree builder - 2 steps
def _build_document_tree(filename: str, pages: list[dict]) -> dict:
    """
    Given a list of page dicts, group pages into sections by detected headings
    and return a fully nested document node.
    """
    doc_id = f"doc:{filename}"

    #1. Assign each page to a section 
    # A new section starts whenever the first meaningful line looks like a heading.
    raw_sections: list[dict] = []   # {title, pages:[...]}
    current_section_title = "Preamble"
    current_pages: list[dict] = []

    for page in pages:
        first_line = _first_meaningful_line(page["text"])
        if _is_heading(first_line) and current_pages:
            # flush current section
            raw_sections.append({
                "title": current_section_title,
                "pages": current_pages,
            })
            current_section_title = first_line
            current_pages = []
        current_pages.append(page)

    if current_pages:
        raw_sections.append({"title": current_section_title, "pages": current_pages})

    #2. Build node dicts 
    section_nodes: list[dict] = []

    for sec_idx, sec in enumerate(raw_sections):
        sec_id      = f"sec:{filename}:{sec_idx}"
        sec_pages   = sec["pages"]
        page_range  = [sec_pages[0]["page_number"], sec_pages[-1]["page_number"]]
        sec_content = "\n\n".join(p["text"] for p in sec_pages)

        page_nodes: list[dict] = []
        for pg in sec_pages:
            page_id    = f"page:{filename}:{pg['page_number']}"
            first_line = _first_meaningful_line(pg["text"])
            page_nodes.append({
                "id":          page_id,
                "type":        "page",
                "title":       first_line or f"Page {pg['page_number']}",
                "source":      filename,
                "page_number": pg["page_number"],
                "parent_id":   sec_id,
                "summary":     _make_summary(pg["text"]),
                "content":     pg["text"],
                "children":    [],
            })

        section_nodes.append({
            "id":         sec_id,
            "type":       "section",
            "title":      sec["title"],
            "source":     filename,
            "page_range": page_range,
            "parent_id":  doc_id,
            "summary":    _make_summary(sec_content),
            "children":   page_nodes,
        })

    all_pages = pages
    all_text  = "\n\n".join(p["text"] for p in all_pages)
    doc_range = [all_pages[0]["page_number"], all_pages[-1]["page_number"]] if all_pages else [0, 0]

    return {
        "id":          doc_id,
        "type":        "document",
        "title":       filename,
        "source":      filename,
        "total_pages": len(all_pages),
        "page_range":  doc_range,
        "parent_id":   None,
        "summary":     _make_summary(all_text),
        "children":    section_nodes,
    }
#  public API 
def ingest(docs_dir: str = DOCS_DIR) -> list[dict]:
    """
    Parse every PDF in docs_dir, build a tree per document,
    save the forest (list of document trees) to index.json, and return it.
    """
    pdf_files = sorted(f for f in os.listdir(docs_dir) if f.lower().endswith(".pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {docs_dir!r}")

    forest: list[dict] = [] #list of all doc trees: forest bcs groupd of trees are ofc forest 0_0

    for filename in pdf_files:
        path = os.path.join(docs_dir, filename) #gets path of the pdf file
        print(f"[ingest] Parsing {filename} ...")
        pages = _extract_pages(path) #extracts pages from the pdf
        print(f"         {len(pages)} pages extracted")
        doc_tree = _build_document_tree(filename, pages) #builds a tree for the document
        n_sections = len(doc_tree["children"]) #number of sections
        n_pages    = sum(len(s["children"]) for s in doc_tree["children"]) #number of pages
        print(f"         {n_sections} sections  |  {n_pages} page nodes")
        forest.append(doc_tree)
    
    #saving json tree localy
    with open(INDEX_FILE, "w", encoding="utf-8", errors="replace") as fp: #utf-8 = ? prevents crashes from uneven characters
        json.dump(forest, fp, ensure_ascii=True, indent=2)#translates the forest to json

    total_pages = sum(d["total_pages"] for d in forest)
    print(f"\n[ingest] Done. {len(forest)} document(s), {total_pages} pages -> index.json")
    return forest

if __name__ == "__main__":
    ingest()