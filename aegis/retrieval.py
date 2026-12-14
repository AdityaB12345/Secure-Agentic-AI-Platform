"""Index the small, curated set of shareable HR documents."""

from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer


class PolicyIndex:
    def __init__(self, directory: Path):
        self.files = sorted(directory.glob("*.txt"))
        self.passages = [path.read_text(encoding="utf-8").strip() for path in self.files]
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.matrix = self.vectorizer.fit_transform(self.passages)

    def search(self, query: str) -> str:
        # TF-IDF vectors have unit length, so their dot product is cosine similarity.
        scores = (self.matrix @ self.vectorizer.transform([query]).T).toarray().ravel()
        best = int(scores.argmax())
        if scores[best] == 0:
            return "No matching HR policy found."
        # The gateway inspects the entire retrieved document before releasing an excerpt.
        return f"{self.files[best].name} | {self.passages[best]}"
