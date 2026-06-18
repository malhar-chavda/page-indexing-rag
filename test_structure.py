"""
Prints the structure of the index.json file.
Usage: python test_structure.py
"""
import json
with open('index.json') as f:
    forest = json.load(f)
for doc in forest:
    print(f'DOCUMENT: {doc["title"]}  |  {doc["total_pages"]} pages  |  {len(doc["children"])} sections')
    for sec in doc['children']:
        pages = sec['children']
        print(f'  SECTION [{sec["id"]}]: "{sec["title"]}"  pages {sec["page_range"]}  ({len(pages)} page nodes)')
        if pages:
            p = pages[0]
            print(f'    first page node: id={p["id"]}  title="{p["title"]}"  summary={p["summary"][:80]}...')
