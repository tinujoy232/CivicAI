
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rag.engine import search_knowledge

router = APIRouter(prefix="/api/v1/rag", tags=["RAG"])


class RAGQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = text.replace("\ufffd", "")
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[\x0b\x0c]", "", text)
    text = re.sub(r"(?<=\w)-\n(?=\w)", "", text)
    text = re.sub(r"(?<![.!?:])\n(?!\n)", " ", text)
    text = re.sub(r" +", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def compose_answer(question, results):
    if not results:
        return (
            "I could not find relevant information in the CivicAI "
            "knowledge base. Please consult your local civic authority."
        ), []

    # Find the complete complaint checklist.
    for result in results:
        text = clean_text(result.get("text", ""))

        if (
            "clear description:" in text.lower()
            and "contact and reference:" in text.lower()
        ):
            lines = text.splitlines()
            answer_items = []

            for line in lines:
                line = line.strip()

                if re.match(
                    r"^[-*]\s*(Clear description|Location|When it was noticed|Impact|Evidence|Contact and reference):",
                    line,
                    re.IGNORECASE
                ):
                    answer_items.append(
                        re.sub(r"^[-*]\s*", "", line)
                    )

            if answer_items:
                answer = (
                    "According to the CivicAI knowledge base, "
                    "include the following information when reporting "
                    "a pothole or similar civic issue:\n\n"
                )

                answer += "\n".join(
                    f"{i}. {item}"
                    for i, item in enumerate(answer_items, start=1)
                )

                answer += (
                    "\n\nKeep your complaint reference number. "
                    "Use a verified complaint channel provided by "
                    "your local authority. Take photographs only "
                    "when it is safe."
                )

                return answer, [result]

    # Fallback: return the three best unique passages.
    passages = []
    used_results = []
    seen = set()

    for result in results:
        text = clean_text(result.get("text", ""))

        if not text or text.lower() in seen:
            continue

        seen.add(text.lower())
        passages.append(text)
        used_results.append(result)

        if len(passages) == 3:
            break

    answer = (
        "Based on the CivicAI knowledge base:\n\n"
        + "\n\n".join(passages)
    )

    return answer, used_results


@router.post("/ask")
def ask_civic_question(payload: RAGQuestion):
    try:
        # Retrieve all indexed passages.
        results = search_knowledge(
            payload.question,
            number_of_results=9
        )

        answer, used_results = compose_answer(
            payload.question,
            results
        )

        sources = list(dict.fromkeys(
            result.get("source", "Unknown source")
            for result in used_results
        ))

        return {
            "question": payload.question,
            "answer": answer,
            "sources": sources,
            "message": (
                "Answer prepared using retrieved knowledge-base information."
                if results
                else "No relevant civic information was found."
            ),
            "results": results
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"RAG answer preparation failed: {str(error)}"
        )
