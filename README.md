# Page-Index RAG (Vectorless Hierarchical Retrieval)

A high-performance, vectorless Retrieval-Augmented Generation (RAG) pipeline that utilizes a hierarchical document-to-page tree index structure. 

## Overview
This system is designed to index PDF documents by page, section, and document without relying on traditional embedding models or vector databases. Instead, it utilizes a top-down, multi-stage BM25 traversal to retrieve the most relevant information. It includes a pipeline for document ingestion, indexing, and retrieval, wrapped in an interface capable of answering queries while accurately citing specific document sources and page numbers.

## Features
- **Vectorless Retrieval:** Bypasses embedding models and dense vector databases (like FAISS or Azure AI Search) to save on computational costs and memory.
- **Hierarchical Tree Index:** Indexes documents recursively (Document -> Section -> Page) to preserve structural context.
- **BM25 Traversal:** Uses advanced BM25-based keyword and frequency scoring for fast and accurate textual retrieval.
- **Accurate Citations:** Traceable references linking generated answers back to the exact source document and page number.

## Getting Started

### Prerequisites
Make sure you have Python installed and the necessary dependencies:
```bash
pip install -r requirements.txt
```

### Setup
1. Place your PDF files in the `docs/` directory.
2. Ensure your API keys are securely placed in your `.env` file (never commit your `.env` to version control).

### Usage
- **Ingestion:** Run `ingest.py` to parse the PDFs in the `docs/` folder and generate the `index.json` tree structure.
- **Retrieval & Chat:** Run `rag.py` or `retrieve.py` to test the pipeline or start interacting with the bot.

## File Structure
- `ingest.py` - Handles reading PDFs, chunking, and saving the hierarchical tree index.
- `retrieve.py` - Contains the BM25 search logic and tree traversal functions.
- `rag.py` - Connects the retrieval pipeline with the LLM generation step.
- `config.py` - Configuration settings and environment variables.
- `index.json` - The generated tree-index structure (Local Database).
- `docs/` - Directory for storing PDF documents.
- `static/` - Static assets for the web UI.

## Note on Privacy
The `.gitignore` has been pre-configured to ensure that the `.env` (containing API keys) and the large `index.json` files are not uploaded to version control.
