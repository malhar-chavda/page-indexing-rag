import sys
from config   import client, CHAT_DEPLOYMENT
from retrieve import load_index, retrieve

# prompt 
def _build_messages(pages: list[dict], question: str) -> list[dict]:
    """
    Construct the OpenAI messages list.
    Each retrieved page is shown with its full breadcrumb so the model
    understands where the content comes from.
    """
    if not pages:
        context = "(No relevant pages found in the documents.)"
    else:
        parts = []
        for i, pg in enumerate(pages, 1):
            breadcrumb = (
                f"[{i}] {pg['_doc_title']}  >>  "
                f"Section: \"{pg['_section_title']}\"  >>  "
                f"Page {pg['page_number']}"
            )
            parts.append(
                f"{breadcrumb}\n"
                f"Page Title: {pg['title']}\n"
                f"---\n"
                f"{pg['content']}"
            )
        context = "\n\n" + ("=" * 60 + "\n").join(parts)

    system = (
        "You are Primmie, a precise, helpful AI assistant.\n"
        "Answer the user's question using ONLY the document pages provided below.\n"
        "For every fact you state, cite the document name and page number.\n"
        "If the answer is not present in the provided pages, say so clearly.\n\n"
        "DOCUMENT PAGES:\n"
        f"{context}" 
    )
    return [
        {"role": "system", "content": system},
        {"role": "user",   "content": question},
    ]

#RAG call 
def ask(question: str, forest: list[dict] | None = None) -> str:
    """Full pipeline: tree-traverse -> prompt -> stream answer."""
    if forest is None:
        forest = load_index()

    print("\n[RAG] Traversing document tree ...")
    pages = retrieve(question, forest=forest) #type:ignore

    if pages:
        print(f"[RAG] Retrieved {len(pages)} page(s):")
        for pg in pages:
            print(f"       - {pg['_doc_title']} > {pg['_section_title']} > "
                  f"Page {pg['page_number']}  (score={pg['_score']})")
    else:
        print("[RAG] No relevant pages found.")

    messages = _build_messages(pages, question)

    print("\n" + "-" * 60)
    print("Answer:")
    print("-" * 60)

    stream = client.chat.completions.create(
        model=CHAT_DEPLOYMENT,
        messages=messages,
        stream=True,
        temperature=0.2,
        max_tokens=1024,
    )

    reply_parts: list[str] = []
    for event in stream:
        delta = event.choices[0].delta if event.choices else None
        if delta and delta.content:
            print(delta.content, end="", flush=True)
            reply_parts.append(delta.content)

    print()  # trailing newline
    return "".join(reply_parts)

#CLI 
def _print_tree_summary(forest: list[dict]) -> None:
    """Print a compact view of the loaded tree."""
    print("\nLoaded index:")
    for doc in forest:
        secs  = doc.get("children", [])
        pages = sum(len(s["children"]) for s in secs)
        print(f"  [{doc['title']}]  {pages} pages across {len(secs)} sections")
        for sec in secs:
            pg_range = sec.get("page_range", ["-", "-"])
            print(f"      Section: \"{sec['title']}\"  "
                  f"(pages {pg_range[0]}-{pg_range[1]}, "
                  f"{len(sec['children'])} page nodes)")


def main() -> None:
    print("-" * 60)
    print("  Tree-Indexed Vectorless RAG")
    print("  Documents: ML.pdf  |  car.pdf")
    print("  Type 'quit' to exit  |  'tree' to show index structure")
    print("-" * 60)

    try:
        forest = load_index()
    except FileNotFoundError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    _print_tree_summary(forest)
    print()

    while True:
        try:
            question = input("\nYou😶‍🌫️: ").strip() 
        except (EOFError, KeyboardInterrupt):
            print("\nGadbad ho gai!")
            break

        if not question:
            continue

        if question.lower() in ("quit", "exit", "q"):
            print("Aavjo! 🙏")
            break

        if question.lower() == "tree":
            _print_tree_summary(forest)
            continue

        ask(question, forest=forest)

if __name__ == "__main__":
    main()
