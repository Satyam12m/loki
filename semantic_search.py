"""Exact cosine retrieval over the same source chunks used by BM25."""
import numpy as np
from model2vec import StaticModel


class SemanticIndex:
    def __init__(self, db, model_path):
        self.model = StaticModel.from_pretrained(model_path, normalize=True)
        rows = db.execute("SELECT path, start, snippet, words FROM chunks ORDER BY path, start")
        self.chunks = []
        texts = []
        for path, start, snippet, words in rows:
            self.chunks.append((path, start, snippet))
            texts.append(words)
        self.vectors = self.model.encode(texts, max_length=None) if texts else None

    def search(self, question, top_k=3):
        if self.vectors is None:
            return []
        query = self.model.encode([question])[0]
        if not query.any():
            return []
        scores = self.vectors @ query
        order = np.argsort(-scores, kind="stable")[:top_k]
        return [(*self.chunks[i], float(scores[i])) for i in order]
