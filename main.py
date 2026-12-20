Python Voice Assistant (Alexa-style)
A Python assistant that listens through the microphone or reads typed text, answers in speech and in written form, and can look up general information from public APIs (Wikipedia, Reddit, Hacker News, weather, news headlines).
Features
• Voice input from the microphone, with typed input as a fallback
• Spoken replies (offline text to speech) and printed replies
• Hindi and English support
• Wake word “jarvis” in voice mode
• Built-in skills: time and date, jokes, timer, notes
• Public API lookups: Wikipedia, Reddit (public JSON), Hacker News, Open-Meteo weather, and a public news RSS feed

Project structure
voice-assistant/
├── main.py
├── requirements.txt
├── assistant/
│   ├── __init__.py
│   ├── speech.py
│   ├── skills.py
│   ├── apis.py
│   └── brain.py
└── README.md
  Setup
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
On Windows, PyAudio may need pip install pipwin and then pipwin install pyaudio. On Linux, install portaudio19-dev and espeak first.
requirements.txt
SpeechRecognition>=3.10
pyttsx3>=2.90
PyAudio>=0.2.14
requests>=2.31
feedparser>=6.0
Run
python main.py            # voice mode, falls back to typing if no microphone
python main.py --text     # typing only, replies are still spoken
python main.py --mute     # no spoken replies
python main.py --lang hi  # Hindi recognition
assistant/speech.py
This file handles speaking and listening. Replies are spoken offline with pyttsx3, and the microphone is read with SpeechRecognition.
"""Speech input and output."""

from __future__ import annotations

import pyttsx3
import speech_recognition as sr


class Speaker:
    def __init__(self, muted: bool = False, rate: int = 175):
        self.muted = muted
        self.engine = None
        if not muted:
            try:
                self.engine = pyttsx3.init()
                self.engine.setProperty("rate", rate)
            except Exception as exc:  # no audio device or driver
                print(f"[speech disabled: {exc}]")
                self.muted = True

    def say(self, text: str) -> None:
        print(f"Assistant: {text}")
        if self.muted or self.engine is None:
            return
        self.engine.say(text)
        self.engine.runAndWait()


class Listener:
    def __init__(self, language: str = "en-IN"):
        self.language = language
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold = 0.8
        self.available = True
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.6)
        except Exception as exc:
            print(f"[microphone not available: {exc}]")
            self.available = False

    def listen(self, timeout: int = 6, phrase_limit: int = 10) -> str:
        """Return recognised text, or an empty string if nothing was understood."""
        if not self.available:
            return ""
        with sr.Microphone() as source:
            try:
                audio = self.recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=phrase_limit
                )
            except sr.WaitTimeoutError:
                return ""
        try:
            return self.recognizer.recognize_google(audio, language=self.language)
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as exc:
            print(f"[speech service error: {exc}]")
            return ""
assistant/apis.py
This file calls free public APIs that need no key. Every function returns a short plain-text answer and never raises, so one failing service does not stop the assistant.
"""Public API lookups: Wikipedia, Reddit, Hacker News, weather, news."""

from __future__ import annotations

import requests
import feedparser

HEADERS = {"User-Agent": "voice-assistant-demo/1.0"}
TIMEOUT = 8

WMO_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "foggy", 48: "foggy", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
    95: "thunderstorm",
}


def _get(url: str, **params):
    return requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)


def wikipedia_summary(topic: str, lang: str = "en") -> str:
    try:
        search = _get(
            f"https://{lang}.wikipedia.org/w/api.php",
            action="opensearch", search=topic, limit=1, format="json",
        ).json()
        if not search[1]:
            return f"I could not find anything on Wikipedia about {topic}."
        title = search[1][0]
        data = _get(
            f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title.replace(' ', '_')}"
        ).json()
        extract = data.get("extract", "")
        sentences = extract.split(". ")
        return ". ".join(sentences[:2]).strip() or f"No summary found for {title}."
    except Exception:
        return "Wikipedia is not reachable right now."


def reddit_top(subreddit: str = "news", limit: int = 3) -> str:
    try:
        data = _get(
            f"https://www.reddit.com/r/{subreddit}/top.json", t="day", limit=limit
        ).json()
        posts = [p["data"]["title"] for p in data["data"]["children"]]
        if not posts:
            return f"No posts found in r slash {subreddit}."
        return f"Top posts in {subreddit}: " + ". ".join(posts)
    except Exception:
        return "Reddit is not reachable right now."


def hacker_news_top(limit: int = 3) -> str:
    try:
        ids = _get("https://hacker-news.firebaseio.com/v0/topstories.json").json()[:limit]
        titles = []
        for story_id in ids:
            item = _get(f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json").json()
            titles.append(item.get("title", ""))
        return "Top on Hacker News: " + ". ".join(t for t in titles if t)
    except Exception:
        return "Hacker News is not reachable right now."


def weather(city: str) -> str:
    try:
        geo = _get(
            "https://geocoding-api.open-meteo.com/v1/search", name=city, count=1
        ).json()
        if not geo.get("results"):
            return f"I could not find a place called {city}."
        place = geo["results"][0]
        data = _get(
            "https://api.open-meteo.com/v1/forecast",
            latitude=place["latitude"], longitude=place["longitude"],
            current="temperature_2m,weather_code,wind_speed_10m",
        ).json()["current"]
        sky = WMO_CODES.get(data["weather_code"], "mixed conditions")
        return (
            f"In {place['name']} it is {data['temperature_2m']} degrees Celsius, "
            f"{sky}, wind {data['wind_speed_10m']} kilometres per hour."
        )
    except Exception:
        return "The weather service is not reachable right now."


def news_headlines(limit: int = 4) -> str:
    try:
        feed = feedparser.parse("https://feeds.bbci.co.uk/news/world/rss.xml")
        titles = [e.title for e in feed.entries[:limit]]
        if not titles:
            return "No headlines available right now."
        return "Headlines: " + ". ".join(titles)
    except Exception:
        return "The news feed is not reachable right now."
assistant/skills.py
Built-in skills that need no internet: time, date, jokes, a countdown timer and a notes file.
"""Offline skills."""

from __future__ import annotations

import random
import threading
from datetime import datetime
from pathlib import Path

NOTES_FILE = Path(__file__).resolve().parent.parent / "notes.txt"

JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "I would tell you a UDP joke, but you might not get it.",
    "Why did the developer go broke? Because he used up all his cache.",
    "There are ten kinds of people: those who know binary and those who do not.",
]


def tell_time() -> str:
    return datetime.now().strftime("It is %I:%M %p.")


def tell_date() -> str:
    return datetime.now().strftime("Today is %A, %d %B %Y.")


def tell_joke() -> str:
    return random.choice(JOKES)


def set_timer(seconds: int, callback) -> str:
    """Start a background timer; callback(message) is called when it ends."""
    if seconds <= 0:
        return "Please give me a time greater than zero."
    threading.Timer(seconds, lambda: callback("Your timer is done.")).start()
    minutes, secs = divmod(seconds, 60)
    parts = []
    if minutes:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    if secs:
        parts.append(f"{secs} second{'s' if secs != 1 else ''}")
    return "Timer set for " + " and ".join(parts) + "."


def add_note(text: str) -> str:
    if not text.strip():
        return "What should I note down?"
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M}  {text.strip()}\n")
    return "Noted."


def read_notes(limit: int = 5) -> str:
    if not NOTES_FILE.exists():
        return "You have no notes yet."
    lines = NOTES_FILE.read_text(encoding="utf-8").strip().splitlines()[-limit:]
    return "Your latest notes: " + ". ".join(lines) if lines else "You have no notes yet."
assistant/brain.py
This is the intent model. It learns from labelled example sentences using TF-IDF features and logistic regression, and it is trained by running python train_model.py. If no trained model exists, a keyword fallback is used so the assistant still works.
"""Intent recognition (trained model) and request routing."""

from __future__ import annotations

import re
from pathlib import Path

import joblib

from . import apis, skills

MODEL_PATH = Path(__file__).resolve().parent.parent / "intent_model.joblib"

TRAINING_DATA = {
    "time": [
        "what time is it", "tell me the time", "current time please",
        "what is the time now", "time batao", "abhi kitne baje hain", "samay kya hua hai",
    ],
    "date": [
        "what is the date today", "what day is it", "tell me today's date",
        "which day is today", "aaj ki tarikh kya hai", "aaj kaun sa din hai",
    ],
    "joke": [
        "tell me a joke", "make me laugh", "say something funny",
        "i want a joke", "koi joke sunao", "mujhe hasao",
    ],
    "weather": [
        "what is the weather in delhi", "how is the weather today", "will it rain in mumbai",
        "temperature in pune", "weather in london", "mausam kaisa hai", "delhi ka mausam batao",
    ],
    "news": [
        "tell me the news", "latest headlines", "what is happening in the world",
        "read me the news", "aaj ki khabar", "taaza khabar sunao",
    ],
    "reddit": [
        "what is trending on reddit", "top posts on reddit", "reddit technology",
        "show me reddit posts", "reddit pe kya chal raha hai",
    ],
    "hackernews": [
        "hacker news top stories", "what is on hacker news", "tech news from hacker news",
        "show hacker news",
    ],
    "timer": [
        "set a timer for five minutes", "timer for 30 seconds", "start a timer for 2 minutes",
        "remind me in 10 minutes", "10 minute ka timer lagao",
    ],
    "note": [
        "take a note buy milk", "note down call mom", "remember to submit assignment",
        "add a note meeting at five", "note likho kal exam hai",
    ],
    "read_notes": [
        "read my notes", "what are my notes", "show my notes", "mere notes padho",
    ],
    "search": [
        "who is albert einstein", "tell me about the moon", "what is machine learning",
        "search for python programming", "explain black holes", "who was gandhi",
        "what is photosynthesis", "einstein kaun the", "python kya hai",
    ],
    "greeting": [
        "hello", "hi there", "hey jarvis", "good morning", "namaste", "how are you",
    ],
    "goodbye": [
        "bye", "goodbye", "stop", "exit", "quit", "see you later", "alvida", "band karo",
    ],
}

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10,
    "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60,
}


def train(path: Path = MODEL_PATH):
    """Train the intent classifier and return (pipeline, cross-validation accuracy)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_score
    from sklearn.pipeline import make_pipeline

    texts, labels = [], []
    for intent, examples in TRAINING_DATA.items():
        for sentence in examples:
            texts.append(sentence)
            labels.append(intent)

    model = make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), lowercase=True),
        LogisticRegression(max_iter=1000, C=10),
    )
    scores = cross_val_score(model, texts, labels, cv=3)
    model.fit(texts, labels)
    joblib.dump(model, path)
    return model, float(scores.mean())


def _load_model():
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    return None


def _keyword_intent(text: str) -> str:
    t = text.lower()
    rules = [
        ("goodbye", ["bye", "goodbye", "exit", "quit", "stop"]),
        ("time", ["time", "baje"]),
        ("date", ["date", "day is", "tarikh"]),
        ("joke", ["joke", "funny"]),
        ("weather", ["weather", "mausam", "temperature", "rain"]),
        ("news", ["news", "headline", "khabar"]),
        ("reddit", ["reddit"]),
        ("hackernews", ["hacker news"]),
        ("timer", ["timer", "remind me"]),
        ("read_notes", ["read my notes", "my notes"]),
        ("note", ["note", "remember"]),
        ("greeting", ["hello", "hi", "hey", "namaste"]),
    ]
    for intent, words in rules:
        if any(w in t for w in words):
            return intent
    return "search"


def _extract_seconds(text: str) -> int:
    t = text.lower()
    match = re.search(r"(\d+|" + "|".join(NUMBER_WORDS) + r")\s*(second|sec|minute|min|hour)", t)
    if not match:
        return 0
    raw, unit = match.group(1), match.group(2)
    value = int(raw) if raw.isdigit() else NUMBER_WORDS[raw]
    if unit.startswith("sec"):
        return value
    if unit.startswith("min"):
        return value * 60
    return value * 3600


def _extract_city(text: str) -> str:
    match = re.search(r"(?:in|at|for)\s+([a-zA-Z ]+)$", text.strip(), re.I)
    if match:
        return match.group(1).strip()
    cleaned = re.sub(r"(weather|mausam|ka|kaisa|hai|batao|today|temperature|what|is|the)", "", text, flags=re.I)
    return cleaned.strip() or "Delhi"


def _extract_topic(text: str) -> str:
    t = re.sub(
        r"^(who is|who was|what is|what are|tell me about|search for|explain|search)\s+",
        "", text.strip(), flags=re.I,
    )
    t = re.sub(r"\s+(kaun the|kaun hai|kya hai)$", "", t, flags=re.I)
    return t.strip(" ?.")


class Assistant:
    def __init__(self, speaker, wake_word: str = "jarvis", lang: str = "en"):
        self.speaker = speaker
        self.wake_word = wake_word.lower()
        self.lang = lang
        self.model = _load_model()
        self.running = True
        if self.model is None:
            print("[no trained model found, using keyword rules. Run: python train_model.py]")

    def classify(self, text: str) -> str:
        if self.model is None:
            return _keyword_intent(text)
        return str(self.model.predict([text])[0])

    def respond(self, text: str) -> str:
        text = text.strip()
        if self.wake_word in text.lower():
            text = re.sub(self.wake_word, "", text, flags=re.I).strip(" ,")
        if not text:
            return "Yes? I am listening."

        intent = self.classify(text)

        if intent == "goodbye":
            self.running = False
            return "Goodbye! Talk to you later."
        if intent == "greeting":
            return "Hello! How can I help you?"
        if intent == "time":
            return skills.tell_time()
        if intent == "date":
            return skills.tell_date()
        if intent == "joke":
            return skills.tell_joke()
        if intent == "weather":
            return apis.weather(_extract_city(text))
        if intent == "news":
            return apis.news_headlines()
        if intent == "reddit":
            sub = re.search(r"reddit\s+([a-zA-Z]+)", text, re.I)
            return apis.reddit_top(sub.group(1) if sub else "news")
        if intent == "hackernews":
            return apis.hacker_news_top()
        if intent == "timer":
            seconds = _extract_seconds(text)
            if not seconds:
                return "For how long should I set the timer?"
            return skills.set_timer(seconds, self.speaker.say)
        if intent == "note":
            body = re.sub(r"^(take a note|note down|note|remember to|remember|add a note)\s*", "", text, flags=re.I)
            return skills.add_note(body)
        if intent == "read_notes":
            return skills.read_notes()
        # default: general knowledge lookup
        return apis.wikipedia_summary(_extract_topic(text), self.lang)
train_model.py
Run this once to train and save the intent model. It prints the cross-validation accuracy so you can quote it in your report.
"""Train the intent classifier: python train_model.py"""

from assistant.brain import MODEL_PATH, TRAINING_DATA, train

if __name__ == "__main__":
    model, accuracy = train()
    total = sum(len(v) for v in TRAINING_DATA.values())
    print(f"Trained on {total} sentences across {len(TRAINING_DATA)} intents.")
    print(f"3-fold cross-validation accuracy: {accuracy:.2%}")
    print(f"Model saved to {MODEL_PATH}")
assistant/init.py
"""Alexa-style voice assistant package."""
main.py
The entry point. It accepts speech from the microphone or typed text, and replies in both spoken and written form.
"""Voice assistant: python main.py [--text] [--mute] [--lang hi]"""

from __future__ import annotations

import argparse

from assistant.brain import Assistant
from assistant.speech import Listener, Speaker

RECOGNITION_LANGS = {"en": "en-IN", "hi": "hi-IN"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Alexa-style voice assistant")
    parser.add_argument("--text", action="store_true", help="typing only, no microphone")
    parser.add_argument("--mute", action="store_true", help="do not speak replies")
    parser.add_argument("--lang", choices=["en", "hi"], default="en")
    parser.add_argument("--wake", default="jarvis", help="wake word for voice mode")
    args = parser.parse_args()

    speaker = Speaker(muted=args.mute)
    assistant = Assistant(speaker, wake_word=args.wake, lang=args.lang)
    listener = None if args.text else Listener(RECOGNITION_LANGS[args.lang])
    use_voice = listener is not None and listener.available

    speaker.say("Hello, I am your assistant. Say or type a request.")
    if use_voice:
        print(f"(Voice mode. Say '{args.wake}' then your request. Press Ctrl+C to type instead.)")

    while assistant.running:
        try:
            if use_voice:
                heard = listener.listen()
                if not heard:
                    continue
                print(f"You (voice): {heard}")
                if args.wake.lower() not in heard.lower():
                    continue  # ignore speech that does not start with the wake word
                text = heard
            else:
                text = input("You: ")
        except KeyboardInterrupt:
            print()
            use_voice = False  # switch to typing
            continue
        except EOFError:
            break

        if text.strip():
            speaker.say(assistant.respond(text))


if __name__ == "__main__":
    main()
Train the model and run
1.  Install the libraries: pip install -r requirements.txt and pip install scikit-learn joblib.
2.  Train the intent model: python train_model.py. It saves intent_model.joblib and prints its accuracy.
3.  Start the assistant: python main.py. Say “jarvis, what time is it”, or press Ctrl+C and type.
Add scikit-learn>=1.4 and joblib>=1.3 to requirements.txt.
Project description (for the college report)
Title: Alexa-style Voice Assistant in Python with a trained intent classifier.
Objective: build a assistant that accepts a spoken or typed request, understands what the user wants, finds the answer, and replies in speech and in text.
How it works:
1.  Input arrives from the microphone (Google Web Speech through the SpeechRecognition library) or from the keyboard.
2.  In voice mode the request must contain the wake word, which is “jarvis” by default.
3.  A TF-IDF and logistic regression model classifies the sentence into one of 13 intents, such as time, weather, news or search. Training examples are in English and Hindi written in Roman letters.
4.  The matching skill runs. Offline skills are time, date, jokes, timer and notes. Online skills call free public APIs.
5.  The answer is printed and spoken with the pyttsx3 text-to-speech engine.
Public APIs used (no key needed):
Service	Used for
Wikipedia REST and search API	General knowledge questions
Open-Meteo forecast and geocoding	Weather for any city
Reddit public JSON	Top posts of a subreddit
Hacker News Firebase API	Top technology stories
BBC World RSS feed	News headlines
Technologies: Python, SpeechRecognition, pyttsx3, scikit-learn, requests, feedparser.
Limitations: speech recognition needs internet. The training set is small, about 80 sentences, so unusual phrasing falls back to a Wikipedia search. Hindi support is limited to recognition and Roman-script Hindi phrases. The code was written but not run in this session, so run python train_model.py and test each command before submitting, and report the accuracy it prints.
Future work: add more training sentences, a smart-home skill, music playback, and a neural speech-to-intent model.
GitHub description (public README)
Copy everything below into your repository’s README.md.
# Jarvis: an Alexa-style Voice Assistant in Python

Talk to it or type to it, and it answers out loud and in writing. Jarvis understands what you want with a small machine-learning model, then fetches the answer from built-in skills or free public APIs.

> Say "Jarvis, what's the weather in Delhi?" and hear the answer.

## Features

- **Voice and text input.** Speak into the microphone or type in the terminal.
- **Spoken and written replies.** Every answer is printed and read aloud.
- **Wake word.** In voice mode it responds when you say "jarvis".
- **Trained intent model.** TF-IDF with logistic regression recognises 13 intents in English and Hinglish.
- **Live information from public APIs, no keys needed:** Wikipedia, Open-Meteo weather, Reddit, Hacker News and BBC News.
- **Offline skills.** Time, date, jokes, timers and voice notes.
- **Hindi recognition** with `--lang hi`.

## What you can ask

| Say | Jarvis does |
| --- | --- |
| "What time is it?" | Tells the time |
| "Weather in Mumbai" | Current temperature and sky |
| "Who is Albert Einstein?" | Short Wikipedia summary |
| "Tell me the news" | Latest BBC headlines |
| "Reddit technology" | Top posts from that subreddit |
| "Set a timer for five minutes" | Starts a countdown and speaks when done |
| "Take a note buy milk" | Saves it to notes.txt |
| "Tell me a joke" | Tells a joke |

## How it works

Microphone or keyboard, then the intent model, then a skill or an API, then spoken and printed output.

## Quick start

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
pip install -r requirements.txt
python train_model.py     # trains the intent model
python main.py            # starts the assistant
Options: --text for typing only, --mute for no speech, --lang hi for Hindi, --wake name to change the wake word.
Project structure
main.py            entry point
train_model.py     trains the intent classifier
assistant/
  speech.py        text to speech and microphone input
  brain.py         intent model and request routing
  skills.py        offline skills
  apis.py          public API lookups
Tech stack
Python, SpeechRecognition, pyttsx3, scikit-learn, requests, feedparser.
Roadmap
• More training data and more intents
• Music playback and smart-home control
• Offline speech recognition
License
MIT

**Short repository description (the one-line box on GitHub):** Alexa-style Python voice assistant that listens or reads typed requests, understands them with a trained ML model, and answers aloud using free public APIs.

**Suggested topics:** python, voice-assistant, speech-recognition, machine-learning, nlp, alexa, college-project.
