"""Septima pasada: repara codigos corruptos y alinea Unit A con orchestrator/DTO."""
from pathlib import Path

FIXES_BY_FILE = {
    "src/application/services/ledger_command_registry.py": [
        ('cuenta_por_defecto="1435051"', 'cuenta_por_defecto="143505"'),
    ],
    "src/application/services/ledger_posting_service.py": [
        (
            'payable_codes = {"220505", "238005", "2205051", "2205052", "4211", "421101"}',
            '# PUC: proveedores nacionales (220505) y acreedores varios (238005)' + chr(10) +
            '        payable_codes = {"220505", "238005"}',
        ),
    ],
    "src/application/services/ledger_engine_orchestrator.py": [
        ("retension_honorariosegoria=(", "retension_honorarios=("),
    ],
    "src/application/dto/ledger_engine_output.py": [
        # Campo de retencion de honorarios en AccountingLogicModel
        (
            'class AccountingLogicModel(BaseModel):' + chr(10) +
            '    entries: list[dict[str, Any]] = Field(default_factory=list)' + chr(10) +
            '    summary: dict[str, Any] = Field(default_factory=dict)' + chr(10) +
            '    journal_lines: list[dict[str, Any]] = Field(default_factory=list)',
            'class AccountingLogicModel(BaseModel):' + chr(10) +
            '    entries: list[dict[str, Any]] = Field(default_factory=list)' + chr(10) +
            '    summary: dict[str, Any] = Field(default_factory=dict)' + chr(10) +
            '    journal_lines: list[dict[str, Any]] = Field(default_factory=list)' + chr(10) +
            '    retension_honorarios: Decimal | None = None',
        ),
        # Eliminar RetencionModel duplicado (conservar la version simple)
        (
            'class RetencionModel(BaseModel):' + chr(10) +
            '    aplica: bool = False' + chr(10) +
            '    porcentaje: float | None = None' + chr(10) +
            '    monto: float | None = None' + chr(10) +
            '    codigo_servicio: str | None = None' + chr(10) +
            '    estado: str = "NO_APLICA"' + chr(10) +
            '    observaciones: list[str] = Field(default_factory=list)' + chr(10) +
            chr(10) +
            chr(10) +
            'class RetencionModel(BaseModel):',
            'class RetencionModel(BaseModel):',
        ),
    ],
    "src/data/puc.py": [
        ('cuenta 636101', 'cuenta 513530'),
    ],
    "src/api/routes/purchases.py": [
        ('cuenta 632101', 'cuenta 511005'),
        ('cuenta 635101', 'cuenta 5120'),
    ],
}

total = 0
for rel, fixes in FIXES_BY_FILE.items():
    p = Path(rel)
    if not p.exists():
        print("NO EXISTE:", rel)
        continue
    text = p.read_text(encoding="utf-8")
    original = text
    for old, new in fixes:
        if old in text:
            total += text.count(old)
            text = text.replace(old, new)
    if text != original:
        p.write_text(text, encoding="utf-8")
        print("corregido:", rel)

print("Total correcciones:", total)