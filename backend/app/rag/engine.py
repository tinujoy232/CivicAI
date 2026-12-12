
from pathlib import Path
import re

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = BASE_DIR / "knowledge_base"
DATABASE_DIR = BASE_DIR / "rag_data" / "chroma"

MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_SIZE = 900

STOP_WORDS = {
    "the", "and", "for", "are", "was", "were", "with",
    "that", "this", "from", "have", "has", "had", "what",
    "when", "where", "which", "who", "how", "should",
    "would", "could", "can", "may", "might", "will",
    "into", "about", "your", "their", "them", "then",
    "than", "also", "include", "citizen", "citizens",
    "reporting", "report", "information", "issue"
}

TOPIC_WORDS = {
    "pothole", "road", "footpath", "drainage",
    "waterlogging", "waste", "garbage", "streetlight",
    "lighting", "water", "sanitation", "park",
    "electricity", "sewage", "flooding"
}


def normalize_word(word):
    """Normalize common English plural forms."""

    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"

    if word.endswith(("ches", "shes", "xes", "zes")):
        return word[:-2]

    if len(word) > 3 and word.endswith("s"):
        return word[:-1]

    return word


def extract_keywords(text):
    """Extract meaningful normalized keywords."""

    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())

    return {
        normalize_word(word)
        for word in words
        if word not in STOP_WORDS
    }


def clean_document_text(text):
    """Clean common PDF extraction problems."""

    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\ufeff", "")

    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = re.sub(r"[▪◦●■]", "\n- ", text)
    text = re.sub(r"(?<=\w)-\n(?=\w)", "", text)

    lines = text.split("\n")
    cleaned_lines = []

    for line in lines:
        line = line.strip()

        if not line:
            if cleaned_lines and cleaned_lines[-1] != "":
                cleaned_lines.append("")
            continue

        if re.match(r"^(\d+[\.)]\s+|[-*]\s+)", line):
            cleaned_lines.append(line)

        elif not cleaned_lines or cleaned_lines[-1] == "":
            cleaned_lines.append(line)

        elif cleaned_lines[-1].endswith((".", "!", "?", ":")):
            cleaned_lines.append(line)

        else:
            cleaned_lines[-1] += " " + line

    text = "\n".join(cleaned_lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def load_documents():
    """Load PDF, TXT and Markdown files."""

    documents = []

    for path in KNOWLEDGE_DIR.rglob("*"):
        if not path.is_file():
            continue

        suffix = path.suffix.lower()

        try:
            if suffix == ".pdf":
                reader = PdfReader(str(path))
                pages = [
                    page.extract_text() or ""
                    for page in reader.pages
                ]
                content = "\n\n".join(pages)

            elif suffix in (".txt", ".md"):
                content = path.read_text(encoding="utf-8-sig")

            else:
                continue

            content = clean_document_text(content)

            if content:
                source = str(path.relative_to(KNOWLEDGE_DIR))
                documents.append((source, content))

        except Exception as error:
            print(f"Could not read {path.name}: {error}")

    return documents


def split_text(text):
    """Split text while keeping related paragraphs together."""

    paragraphs = [
        paragraph.strip()
        for paragraph in text.split("\n\n")
        if paragraph.strip()
    ]

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:

        if len(paragraph) <= CHUNK_SIZE:
            candidate = (
                current_chunk + "\n\n" + paragraph
                if current_chunk else paragraph
            )

            if len(candidate) <= CHUNK_SIZE:
                current_chunk = candidate
            else:
                if current_chunk:
                    chunks.append(current_chunk)

                current_chunk = paragraph

        else:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""

            sentences = re.split(r"(?<=[.!?])\s+", paragraph)
            sentence_chunk = ""

            for sentence in sentences:
                candidate = (
                    sentence_chunk + " " + sentence
                    if sentence_chunk else sentence
                )

                if len(candidate) <= CHUNK_SIZE:
                    sentence_chunk = candidate
                else:
                    if sentence_chunk:
                        chunks.append(sentence_chunk)

                    sentence_chunk = sentence

            if sentence_chunk:
                current_chunk = sentence_chunk

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def get_collection():
    """Connect to persistent ChromaDB."""

    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    embedding_function = SentenceTransformerEmbeddingFunction(
        model_name=MODEL_NAME
    )

    client = chromadb.PersistentClient(path=str(DATABASE_DIR))

    return client.get_or_create_collection(
        name="civicai_knowledge",
        embedding_function=embedding_function,
        metadata={"hnsw:space": "cosine"}
    )


def build_index():
    """Index documents and remove outdated passages."""

    documents = load_documents()
    collection = get_collection()

    current_sources = {
        source for source, content in documents
    }

    existing = collection.get()

    stale_ids = [
        doc_id
        for doc_id, metadata in zip(
            existing.get("ids", []),
            existing.get("metadatas", [])
        )
        if metadata.get("source") not in current_sources
    ]

    if stale_ids:
        collection.delete(ids=stale_ids)
        print(f"Removed {len(stale_ids)} outdated passages.")

    if not documents:
        print("No supported documents found in knowledge_base.")
        return

    total_chunks = 0

    for source, content in documents:
        chunks = split_text(content)

        existing = collection.get(
            where={"source": source}
        )

        if existing["ids"]:
            collection.delete(ids=existing["ids"])

        ids = [
            f"{source}_{i}"
            for i in range(len(chunks))
        ]

        metadatas = [
            {"source": source, "chunk": i}
            for i in range(len(chunks))
        ]

        if chunks:
            collection.upsert(
                ids=ids,
                documents=chunks,
                metadatas=metadatas
            )

        total_chunks += len(chunks)

        print(f"Indexed: {source} ({len(chunks)} passages)")

    print(f"\nIndexing complete. Total passages: {total_chunks}")


def keyword_score(question, document):
    """Calculate normalized keyword relevance."""

    question_words = extract_keywords(question)
    document_words = extract_keywords(document)

    if not question_words:
        return 0.0

    matches = question_words & document_words

    return len(matches) / len(question_words)


def topic_score(question, document):
    """Give extra weight to matching civic issue topics."""

    question_topics = (
        extract_keywords(question) & TOPIC_WORDS
    )

    if not question_topics:
        return 0.0

    document_topics = (
        extract_keywords(document) & TOPIC_WORDS
    )

    matches = question_topics & document_topics

    return len(matches) / len(question_topics)


def search_knowledge(question, number_of_results=5):
    """Combine semantic, keyword and civic-topic relevance."""

    collection = get_collection()
    count = collection.count()

    if count == 0:
        return []

    results = collection.query(
        query_texts=[question],
        n_results=count
    )

    candidates = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for document, metadata, distance in zip(
        documents, metadatas, distances
    ):
        score = keyword_score(question, document)
        semantic_score = max(0.0, 1 - distance)
        issue_score = topic_score(question, document)

        combined_score = (
            0.50 * semantic_score
            + 0.25 * score
            + 0.25 * issue_score
        )

        candidates.append({
            "text": document,
            "source": metadata["source"],
            "distance": distance,
            "keyword_score": score,
            "topic_score": issue_score,
            "relevance_score": combined_score
        })

    candidates.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    return candidates[:min(number_of_results, len(candidates))]


if __name__ == "__main__":
    print("Loading CivicAI knowledge-base documents...")

    build_index()

    print("\nTesting civic knowledge retrieval...")

    question = (
        "What information should a citizen include "
        "when reporting a pothole?"
    )

    results = search_knowledge(question, number_of_results=5)

    for i, result in enumerate(results, start=1):
        print(
            f"\nResult {i} | Source: {result['source']} "
            f"| Score: {result['relevance_score']:.3f} "
            f"| Topic: {result['topic_score']:.3f}"
        )
        print(result["text"])
