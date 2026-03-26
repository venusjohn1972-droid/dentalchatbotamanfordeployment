# Dental Chatbot Website

A simple dental clinic website with an integrated chatbot assistant.

## Features

- Information about dental services
- Interactive chatbot for common queries
- Responsive design

## Installation

1. Clone the repository
2. Create a virtual environment: `python -m venv .venv`
3. Activate the virtual environment: `.venv\Scripts\activate` (Windows)
4. Install dependencies: `pip install -e .`

## Running the Application

Create a `.env` file in the project root (same folder as `main.py`) and set:

```env
AI_SERVICE=claude
ANTHROPIC_API_KEY=your_claude_api_key_here
```

You can also use `CLAUDE_API_KEY` instead of `ANTHROPIC_API_KEY`.

Run the Flask app:

```bash
python main.py
```

Open your browser and go to `http://127.0.0.1:5000/`

## Chatbot

The chatbot responds to common dental-related queries. You can extend the responses in the `get_chatbot_response` function.