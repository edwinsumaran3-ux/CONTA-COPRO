import re
from pathlib import Path

FILES = [
    "src/features/auth/LoginScreen.tsx",
    "src/application/services/ledger_unit_a_classification.py",
    "src/features/business-intelligence/BusinessIntelligenceHub.tsx",
]

pat = re.compile(r"(0[.,]1525|1[.,]18|18%)")

for rel in FILES:
    p = Path(rel)
    if not p.exists():
        continue
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        if pat.search(line):
            print(f"{rel}:{i}: {line.strip()[:160]}")