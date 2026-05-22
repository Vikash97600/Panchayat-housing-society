import json
import re

file_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\9f2f1955-0dc4-4f80-81c1-773e1b466ec9\.system_generated\logs\transcript.jsonl"

hex_colors = set()
with open(file_path, 'r', encoding='utf-8') as f:
    for line in f:
        matches = re.findall(r'#[0-9a-fA-F]{6}\b', line)
        for m in matches:
            hex_colors.add(m.lower())

print("Found colors:", sorted(list(hex_colors)))
