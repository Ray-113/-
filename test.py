# quick_test.py
import sys
sys.path.append(".")

from app.services.retrieval import retrieve_knowledge

contexts, sources = retrieve_knowledge("胸肌", k=3)
print(f"找到 {len(contexts)} 条")
for s in sources:
    print(f"- {s['title']}: {s['content'][:50]}...")