import json

import httpx

BASE_URL = "http://127.0.0.1:8000"
FILE_PATH = "data/documents.json"

# 1. get all existing documents
old_docs = httpx.get(f"{BASE_URL}/documents").json()



# 2. delete each one
for doc in old_docs:
    response = httpx.delete(f"{BASE_URL}/documents/{doc['id']}")
    print("Deleted:", doc["id"], response.status_code)       # expect 204

print(f"Deleted {len(old_docs)} old documents")



# 3. read the exam documents
with open(FILE_PATH, encoding="utf-8") as file:
    documents = json.load(file)                              # list of dicts



# 4. upload each one through the API (chunking + embeddings happen there)
for document in documents:
    response = httpx.post(f"{BASE_URL}/documents", json=document, timeout=60)
    print(f"Uploaded: {document['title']} ({response.status_code})")   # expect 201




# 5. check the final state
final = httpx.get(f"{BASE_URL}/documents").json()
print(f"Done: {len(final)} documents")                       # expect 8