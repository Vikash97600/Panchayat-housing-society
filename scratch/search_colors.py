import json
import re

file_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\9f2f1955-0dc4-4f80-81c1-773e1b466ec9\.system_generated\logs\transcript.jsonl"

found_matches = set()
with open(file_path, 'r', encoding='utf-8') as f:
    for line_num, line in enumerate(f):
        # search for any hex code starting with #3
        matches = re.findall(r'#3[0-9a-fA-F]{5}\b', line)
        for m in matches:
            found_matches.add((m.lower(), line_num))

print("Found #3xxxxxx colors:")
for color, line in sorted(list(found_matches)):
    print(f"Color: {color} at line {line}")
