from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from pymongo import MongoClient
import openai
import os
from datetime import datetime

# --- Configuration ---
openai.api_key = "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"

app = Flask(__name__)
app.secret_key = "af9e1319825c19b006868af98024be9eec73f9c5279b2d85c8a99a72ce745655"

MONGO_URI = "mongodb://localhost:27017/"
client = MongoClient(MONGO_URI)
db = client["MindMate"]
chat_collection = db["chat_sessions"]
users_collection = db["users"]
feedback_collection = db["feedback"]

WORD_LIMIT = 3000  # Limit for a single chat session

def count_words(messages):
    return sum(len(msg["message"].split()) for msg in messages)

@app.route('/')
def home():
    if "user" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get("username")
        password = request.form.get("password")
        user = users_collection.find_one({"username": username, "password": password})
        if user:
            session["user"] = username
            return redirect(url_for("dashboard"))
        return "Invalid username or password", 401
    return render_template("login.html")

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get("username")
        password = request.form.get("password")
        if users_collection.find_one({"username": username}):
            return "Username already exists", 400
        users_collection.insert_one({"username": username, "password": password})
        return redirect(url_for("login"))
    return render_template("signup.html")

@app.route('/dashboard')
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html", username=session["user"])

@app.route('/chat_page')
def chat_page():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template('index.html')

@app.route('/faq')
def faq():
    faqs = [
        {"question": "How does MindMate work?", "answer": "MindMate is an AI-driven chatbot designed to provide mental health support."},
        {"question": "Is my data secure?", "answer": "Yes, we use encryption and do not share your personal data."},
        {"question": "Can I use MindMate without logging in?", "answer": "No, you need to create an account to access the chatbot."},
        {"question": "How do I reset my password?", "answer": "Currently, password reset functionality is not available. Please contact support."},
        {"question": "Is MindMate a replacement for therapy?", "answer": "No, MindMate is an AI tool for support but does not replace professional therapy."}
    ]
    return jsonify(faqs)

@app.route('/feedback_page')
def feedback_page():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("feedback.html")

@app.route('/submit_feedback', methods=['POST'])
def submit_feedback():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    feedback_text = request.form.get("feedback")
    if not feedback_text:
        return jsonify({"error": "Feedback cannot be empty"}), 400

    feedback_entry = {
        "username": session["user"],
        "feedback": feedback_text,
        "timestamp": datetime.now()
    }
    feedback_collection.insert_one(feedback_entry)
    return redirect(url_for("dashboard"))

@app.route('/view_feedback', methods=['GET'])
def view_feedback():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    feedback_list = list(feedback_collection.find({}, {"_id": 0, "username": 1, "feedback": 1, "timestamp": 1}))
    return jsonify({"feedback": feedback_list})

@app.route('/chat', methods=['POST'])
def chat():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    user_message = data.get("message")
    session_id = data.get("session_id")

    if not session_id or not user_message:
        return jsonify({"error": "Session ID and message are required"}), 400

    chat_history = list(chat_collection.find({"session_id": session_id}))
    total_words = count_words(chat_history)

    if total_words + len(user_message.split()) > WORD_LIMIT:
        return jsonify({"new_chat": True, "message": "Word limit reached. Please start a new chat."})

    user_entry = {
        "session_id": session_id,
        "message": user_message,
        "role": "user",
        "timestamp": datetime.now(),
        "username": session["user"]
    }
    chat_collection.insert_one(user_entry)

    try:
        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": user_message}]
        )
        bot_message = response['choices'][0]['message']['content']
        bot_entry = {
            "session_id": session_id,
            "message": bot_message,
            "role": "bot",
            "timestamp": datetime.now(),
            "username": session["user"]
        }
        chat_collection.insert_one(bot_entry)
        return jsonify({"response": bot_message})

    except openai.error.OpenAIError as e:
        print("OpenAI API Error:", str(e))
        return jsonify({"error": f"OpenAI API Error: {str(e)}"}), 500
    except Exception as e:
        print("Unexpected Error:", str(e))
        return jsonify({"error": f"Unexpected Error: {str(e)}"}), 500

@app.route('/logout')
def logout():
    session.pop("user", None)
    return redirect(url_for("home"))

if __name__ == '__main__':
    app.run(debug=True)
