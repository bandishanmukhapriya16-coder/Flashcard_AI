
from flask import Flask, request, jsonify
import ollama

app = Flask(__name__)

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "success",
        "message": "FlashcardGeniusAI API is running"
    }), 200


@app.route("/api/generate-flashcards", methods=["POST"])
def generate_flashcards():
    data = request.get_json(silent=True) or {}
    study_text = data.get("text", "").strip()

    if not study_text:
        return jsonify({
            "status": "error",
            "message": "Study text is required"
        }), 400

    try:
        result = ollama.generate(
            model="qwen2.5:3b",
            prompt=f"Create 3 question-and-answer flashcards about:\n{study_text}"
        )

        return jsonify({
            "status": "success",
            "flashcards": result["response"]
        }), 200

    except Exception:
        return jsonify({
            "status": "error",
            "message": "AI model request failed. Check Ollama."
        }), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
