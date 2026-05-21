import re
import json

file_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\089b29c4-9205-42a2-a2ad-5a732f0be2f9\.system_generated\steps\2259\content.md"

with open(file_path, "r", encoding="utf-8") as f:
    html_content = f.read()

print("HTML Length:", len(html_content))

# Look for any JSON-like strings or script tags containing state
# Next.js page data is often in self.__next_f.push([1, ...]) or __NEXT_DATA__
next_f_matches = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\s*\]\)', html_content)
print("Found self.__next_f.push matches:", len(next_f_matches))

# Print the first few matches
for i, match in enumerate(next_f_matches[:20]):
    # Unescape the string
    try:
        clean = match.replace('\\"', '"').replace('\\\\', '\\')
        print(f"Match {i}: {clean[:200]}")
    except Exception as e:
        print(f"Error printing match {i}: {e}")

# Let's search for "console", "error", "steps" or "network" or any readable English text in the html
# We can print all script tags or text within tags that looks like session information
print("\nSearching for keywords like 'console', 'error', 'bug', 'fail', 'exception'...")
for line in html_content.splitlines():
    if any(k in line.lower() for k in ["console", "error", "fail", "exception"]):
        if len(line) < 500:
            print(line)
