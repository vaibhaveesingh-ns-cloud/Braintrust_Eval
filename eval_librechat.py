import logging
import os
from dotenv import load_dotenv
from pymongo import MongoClient
from braintrust import Eval
from braintrust.score import Score
from autoevals import Levenshtein

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

load_dotenv()
mongo_uri = os.getenv("LIBRECHAT_MONGODB_URI")
client = MongoClient(mongo_uri)
db = client["LibreChat"]

def fetch_examples(limit=50):
    """Pull the most recent LibreChat conversations and their first exchange."""

    conversations = db.conversations.find({}, sort=[("updatedAt", -1)], limit=limit)
    examples = []

    for convo in conversations:
        convo_id = convo.get("conversationId")
        if not convo_id:
            continue

        messages_cursor = db.messages.find({"conversationId": convo_id}).sort("createdAt", 1)
        user_msg = None
        assistant_msg = None

        for message in messages_cursor:
            if message.get("isCreatedByUser") and not user_msg:
                user_msg = message.get("text") or ""
                if not user_msg:
                    # Some providers store content array even for user messages
                    content_blocks = message.get("content", [])
                    if content_blocks:
                        user_msg = "\n\n".join(block.get("text", "") for block in content_blocks if block.get("text"))

            elif not message.get("isCreatedByUser") and not assistant_msg:
                assistant_msg = message.get("text") or ""
                if not assistant_msg:
                    content_blocks = message.get("content", [])
                    if content_blocks:
                        assistant_msg = "\n\n".join(block.get("text", "") for block in content_blocks if block.get("text"))

            if user_msg and assistant_msg:
                break

        if not (user_msg and assistant_msg):
            continue

        reference = convo.get("reference_answer", "")
        examples.append(
            {
                "input": {
                    "prompt": user_msg,
                    "metadata": {
                        "conversation_id": convo_id,
                        "title": convo.get("title"),
                        "endpoint": convo.get("endpoint"),
                    },
                },
                "expected": reference,
                "assistant_response": assistant_msg,
            }
        )

    return examples

def task_fn(example):
    # Re-use stored assistant response (no LibreChat code touched)
    output = example.get("assistant_response", "")
    prompt = example.get("input", {}).get("prompt", "")
    logging.info(
        "Eval sample | prompt: %s | output: %s",
        prompt[:80] + ("…" if len(prompt) > 80 else ""),
        output[:120] + ("…" if len(output) > 120 else ""),
    )
    return output

def keyword_coverage_scorer(example, output, expected):
    """Reward answers that cover key LibreChat concepts."""

    keywords = {"librechat", "mongodb", "evaluation"}
    output_text = (output or "").lower()
    hits = sum(1 for kw in keywords if kw in output_text)
    score_value = hits / len(keywords)

    return Score(
        name="keyword_coverage",
        score=score_value,
        metadata={"explanation": f"Matched {hits} of {len(keywords)} keywords"},
    )

def completeness_scorer(example, output, expected):
    """Simple heuristic measuring response length and structure."""

    text = (output or "").strip()
    if not text:
        return Score(
            name="completeness",
            score=0.0,
            metadata={"explanation": "Empty response"},
        )

    min_chars = 80
    has_bullets = "-" in text or "\n" in text
    score_value = 0.5 if len(text) >= min_chars else 0.2
    if has_bullets and len(text) >= min_chars:
        score_value = 1.0

    return Score(
        name="completeness",
        score=score_value,
        metadata={
            "explanation": (
                f"Length={len(text)} chars; {'includes' if has_bullets else 'no'} bullets"
            )
        },
    )

def main():
    data = fetch_examples()
    result = Eval(
        "LibreChat Python Eval",
        data=lambda: data,
        task=task_fn,
        scores=[Levenshtein, keyword_coverage_scorer, completeness_scorer],
        project_id="a80396c7-7010-4de1-b5dc-dd742c5f6fd0",
    )
    print("Experiment URL:", result.summary.experiment_url)

if __name__ == "__main__":
    main()
