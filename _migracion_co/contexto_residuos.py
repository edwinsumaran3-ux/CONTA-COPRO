"""Muestra las lineas concretas que contienen residuos para revision."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = sys.argv[1:] or [
    "src/features/payroll/ColombianPayrollEngine.ts",
    "src/features/payroll/PayrollGrid.tsx",
    "src/api/routes/purchases.py",
    "src/config/catalog.json",
    "src/api/routes/inventory.py",
    "src/main.py",
    "src/application/services/financial_reporting_service.py",
    "src/application/services/hr_ai_service.py",
    "src/api/routes/hr.py",
    "src/application/services/payroll_service.py",
    "src/domain/services/payroll_calculator.py",
    "src/features/inventory/WarehouseCommandCenter.tsx",
    "src/components/PlanSelectorModal.tsx",
    "src/features/client-portal/OwnerDashboard.tsx",
    "src/features/auth/LoginScreen.tsx",
    "src/features/accounting/EnterpriseWorkspace.tsx",
]

BS = chr(92)
# Tokens con contexto: solo coincidencias de alta confianza
PATTERNS = {
    "afp": re.compile(BS + "bafp" + BS + "b|" + BS + "bAFP" + BS + "b|(?<=[a-z0-9_])afp(?![a-zA-Z0-9_])|(?<=[a-z0-9_])AFP(?![a-zA-Z0-9_])", re.IGNORECASE),
    "onp": re.compile(BS + "bonp" + BS + "b|" + BS + "bONP" + BS + "b|(?<=[a-z0-9_])onp(?![a-zA-Z0-9_])|(?<=[a-z0-9_])ONP(?![a-zA-Z0-9_])", re.IGNORECASE),
    "fose/fise": re.compile("fose|fise|FAZNI", re.IGNORECASE),
    "essalud": re.compile("essalud", re.IGNORECASE),
    "peru": re.compile("peru", re.IGNORECASE),
    "dni": re.compile(BS + "bdni" + BS + "b|" + BS + "bDNI" + BS + "b|(?<=[a-z0-9_])dni(?![a-zA-Z0-9_])", re.IGNORECASE),
    "uit": re.compile(BS + "buit" + BS + "b|" + BS + "bUIT" + BS + "b|(?<=[a-z0-9_])uit(?![a-zA-Z0-9_])", re.IGNORECASE),
    "cts": re.compile(BS + "bcts" + BS + "b|" + BS + "bCTS" + BS + "b|(?<=[a-z0-9_])cts(?![a-zA-Z0-9_])", re.IGNORECASE),
    "ruc": re.compile(BS + "bruc" + BS + "b|" + BS + "bRUC" + BS + "b|(?<=[a-z0-9_])ruc(?![a-zA-Z0-9_])|(?<=[a-z0-9_])Ruc(?![a-z])|Ruc(?=[A-Z])", re.IGNORECASE),
    "ple": re.compile(BS + "bple" + BS + "b|" + BS + "bPLE" + BS + "b|(?<=[a-z0-9_])ple(?![a-zA-Z0-9_])|(?<=[a-z0-9_])Ple(?![a-z])|Ple(?=[A-Z])", re.IGNORECASE),
}


def main() -> None:
    for rel in TARGETS:
        p = ROOT / rel
        if not p.exists():
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception:
            continue
        found = []
        for i, line in enumerate(lines, 1):
            for label, pat in PATTERNS.items():
                if pat.search(line):
                    found.append((i, label, line.strip()[:160]))
                    break
        if found:
            print("=" * 90)
            print(rel)
            for i, label, txt in found[:40]:
                print("%5d [%s] %s" % (i, label, txt))
            if len(found) > 40:
                print("   ... %d lineas mas" % (len(found) - 40))


if __name__ == "__main__":
    main()