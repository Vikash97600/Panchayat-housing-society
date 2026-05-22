import subprocess
import re

cmd = ["git", "show", "d47093b8eae82f90511cae72238eeca46e5eb161"]
res = subprocess.run(cmd, capture_output=True, text=True, cwd=r"d:\Projects\Panchayat-housing-society-main\Panchayat-housing-society-main")

colors = set()
for line in res.stdout.splitlines():
    if line.startswith("+"):
        matches = re.findall(r'#[0-9a-fA-F]{6}\b', line)
        for m in matches:
            colors.add(m.lower())

print("Added/modified colors in entire commit d47093b8:", sorted(list(colors)))
