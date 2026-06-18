import json
import math
import os
import re
from collections import Counter
from typing import Optional

INDEX_FILE = os.path.join(os.path.dirname(__file__), "index.json")

#tuneable constants 
TOP_DOCS     = 3   # how many document trees to descend into
TOP_SECTIONS = 4   # how many sections per doc to descend into
TOP_PAGES    = 5   # final number of page nodes returned
BM25_K1      = 1.5  #frequency of the word
BM25_B       = 0.75 #length normalisation

#tokenisation + BM25
def _tok(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower()) #regex to extract only alphanumeric tokens


def _idf(corpus: list[list[str]]) -> dict[str, float]:
    N  = len(corpus) #total documents
    df: dict[str, int] = {} #how many total pages contains the word
    for doc in corpus:
        for t in set(doc):
            df[t] = df.get(t, 0) + 1
    return {t: math.log((N - f + 0.5) / (f + 0.5) + 1) for t, f in df.items()}#N = page count, f = frequency of word t in the collection of pages


def _bm25(q_tok: list[str], doc_tok: list[str],
          avg_dl: float, idf_map: dict[str, float]) -> float:
    tf  = Counter(doc_tok)#word counts in current page
    dl  = len(doc_tok)#length of current page
    s   = 0.0
    for t in set(q_tok): #loops through each word in user query 
        if t not in idf_map:
            continue
        f     = tf.get(t, 0) #count of the query word in the page
        num   = f * (BM25_K1 + 1)
        denom = f + BM25_K1 * (1 - BM25_B + BM25_B * dl / avg_dl) #document length normalization
        s    += idf_map[t] * (num / denom) #final score for the page
    return s


def _score_nodes(query_tokens: list[str],
                 nodes: list[dict],
                 text_field: str) -> list[tuple[dict, float]]:
    """Score a flat list of nodes by BM25 on text_field; return sorted list."""
    tokenised = [_tok(n.get(text_field, "") + " " + n.get("title", ""))
                 for n in nodes]
    avg_dl = max(sum(len(t) for t in tokenised) / max(len(tokenised), 1), 1)
    idf    = _idf(tokenised)
    scored = [
        (node, _bm25(query_tokens, tok, avg_dl, idf))
        for node, tok in zip(nodes, tokenised)
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored

#tree traversal 
def _traverse(forest: list[dict], query: str) -> list[dict]:
    """
    Walk the Document -> Section -> Page tree top-down using BM25 pruning.
    Returns a list of enriched page node dicts (with breadcrumb fields added).
    """
    q_tok = _tok(query)

    #1 rank documents 
    doc_scored = _score_nodes(q_tok, forest, "summary")
    top_docs   = [d for d, _ in doc_scored[:TOP_DOCS]]

    candidate_pages: list[dict] = []

    for doc in top_docs:
        sections = doc.get("children", [])
        if not sections:
            continue

        #2 rank sections within this document 
        sec_scored  = _score_nodes(q_tok, sections, "summary")
        top_sections = [s for s, _ in sec_scored[:TOP_SECTIONS]]

        for sec in top_sections:
            pages = sec.get("children", [])
            if not pages:
                continue

            #3 rank pages within this section 
            pg_scored = _score_nodes(q_tok, pages, "content")

            for page, score in pg_scored:
                if score <= 0:
                    continue
                # Attach breadcrumb so the LLM knows where the page comes from
                enriched = dict(page)
                enriched["_score"]        = round(score, 4)
                enriched["_doc_title"]    = doc["title"]
                enriched["_section_title"] = sec["title"]
                enriched["_page_range"]   = sec.get("page_range", [])
                candidate_pages.append(enriched)

    # Sort all candidate pages globally by score, deduplicate by id
    seen: set[str] = set()
    unique: list[dict] = []
    for pg in sorted(candidate_pages, key=lambda x: x["_score"], reverse=True):
        if pg["id"] not in seen:
            seen.add(pg["id"])
            unique.append(pg)

    return unique[:TOP_PAGES]

#public API 
def load_index() -> list[dict]:
    """Load the document forest from index.json."""
    if not os.path.exists(INDEX_FILE):
        raise FileNotFoundError(
            "index.json not found — run `python ingest.py` first."
        )
    with open(INDEX_FILE, encoding="utf-8") as fp:
        return json.load(fp)


def retrieve(query: str,
             forest: Optional[list[dict]] = None,
             top_k: int = TOP_PAGES) -> list[dict]:

    if forest is None:
        forest = load_index()

    results = _traverse(forest, query)
    return results[:top_k]

#CLI  
if __name__ == "__main__":
    q = input("Query: ").strip()
    hits = retrieve(q)
    print(f"\nTop {len(hits)} pages:\n" + "-" * 60)
    for i, pg in enumerate(hits, 1):
        print(f"\n[{i}] {pg['_doc_title']}  >  {pg['_section_title']}  >  Page {pg['page_number']}")
        print(f"     Title  : {pg['title']}")
        print(f"     Score  : {pg['_score']}")
        print(f"     Summary: {pg['summary'][:200]} ...")