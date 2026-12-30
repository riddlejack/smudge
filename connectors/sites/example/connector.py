"""A made-up prep site. Copy this folder to start a real one.

Reads one line, {"since": <time or null>, "exam": "gre"}, and prints one JSON result per line. Print only results: which question, right
or wrong, how long. Never the question, its choices or its explanation. Only read from the site: never answer, reset or mark anything.
Send progress and problems to stderr, and exit with a code other than 0 if you could not finish.
"""
import json
import sys

ask = json.loads(sys.stdin.readline())

# A real connector gets this from the student's own account: a results page they are signed in to, or a file the site lets them download.
HISTORY = [
    {"question": 101, "category": "Algebra", "result": "correct", "picked": "C", "right": "C", "time": 74, "done": "2026-12-01T10:00:00Z", "exam": "gre"},
    {"question": 102, "category": "Algebra", "result": "incorrect", "picked": "A", "right": "D", "time": 131, "done": "2026-12-01T10:02:10Z", "exam": "gre"},
    {"question": 233, "category": "Sentence Equivalence", "result": "incorrect", "picked": "B, E", "right": "B, F", "time": 58, "done": "2026-12-02T18:30:00Z", "exam": "gre"},
]

for h in HISTORY:
    if h["exam"] != ask["exam"] or (ask["since"] and h["done"] <= ask["since"]):
        continue
    print(json.dumps({
        "id": str(h["question"]), "topic": h["category"], "correct": h["result"] == "correct", "given": h["picked"], "key": h["right"],
        "seconds": h["time"], "at": h["done"], "url": f"https://prep.example/q/{h['question']}",
    }))
