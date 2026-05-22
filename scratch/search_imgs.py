import json
import re

file_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\9f2f1955-0dc4-4f80-81c1-773e1b466ec9\.system_generated\logs\transcript.jsonl"

images = []
with open(file_path, 'r', encoding='utf-8') as f:
    for line in f:
        matches = re.findall(r'[\w\-]+\.(?:png|jpg|jpeg|gif)', line)
        for m in matches:
            images.append(m)

print("Images referenced in previous conversation:", set(images))
