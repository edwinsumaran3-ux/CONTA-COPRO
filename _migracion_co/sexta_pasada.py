"""Sexta pasada: prompt OCR de compras - entidades y cuentas peruanas -> colombianas."""
from pathlib import Path

P = Path("src/api/routes/purchases.py")
text = P.read_text(encoding="utf-8")

FIXES = [
    # Decimales / moneda
    (
        'DECIMALES PERUANOS: Los importes pueden usar punto (.) o coma (,) como separador decimal.' + chr(10)
        + '- "190,10" = 190.10 soles' + chr(10)
        + '- "1.590,20" = 1590.20 soles' + chr(10)
        + '- "50.19" = 50.19 soles',
        'FORMATO NUMERICO COLOMBIANO: Los importes pueden usar punto (.) o coma (,) como separador decimal.' + chr(10)
        + '- "190,10" = 190.10 pesos' + chr(10)
        + '- "1.590,20" = 1590.20 pesos' + chr(10)
        + '- "50.19" = 50.19 pesos',
    ),
    ('Devuelve SIEMPRE los importes como string con punto decimal: "190.10", "1590.20", "50.19".',
     'Devuelve SIEMPRE los importes como string con punto decimal en COP: "190100.00", "1590200.00", "50190.00".'),
    # Organismos reguladores
    ('ORGANISMOS REGULADORES PERUANOS - DESGLOSE OBLIGATORIO por fila visible:',
     'EMPRESAS DE SERVICIOS PUBLICOS COLOMBIA - DESGLOSE OBLIGATORIO por fila visible:'),
    # Electricidad
    ('CREG - Electricidad (HIDRANDINA, ELECTRONORTE, ENEL, LUZ DEL SUR, SEAL, ELECTROCENTRO):',
     'CREG - Energia electrica (EPM, ENEL COLOMBIA, CHEC, ESSA, ELECTRIFICADORA DEL CARIBE):'),
    ('  * Energia activa / Consumo activo → cuenta 636101', '  * Energia activa / Consumo activo → cuenta 513530'),
    ('  * Cargo fijo → cuenta 636102', '  * Cargo fijo → cuenta 513530'),
    ('  * Alumbrado publico → cuenta 636103', '  * Alumbrado publico → cuenta 513530'),
    # Agua
    ('SSPD - Agua y saneamiento (SEDAPAL, SEDALIB, EPS GRAU, EPS ILO, SEDACAJ):',
     'SSPD - Acueducto y alcantarillado (ACUEDUCTO DE BOGOTA, EPM AGUAS, AGUAS DE MANIZALES, TRIPLE A BARRANQUILLA):'),
    ('  * Cargo fijo / Cargo basico → cuenta 636201', '  * Cargo fijo / Cargo basico → cuenta 513506'),
    ('  * Servicio de agua / Consumo agua potable (m3) → cuenta 636202', '  * Servicio de agua / Consumo agua potable (m3) → cuenta 513506'),
    # Recibos de agua
    ('RECIBOS DE AGUA CON TABLA DE RANGOS (SEDALIB, SEDAPAL, EPS):',
     'RECIBOS DE AGUA CON TABLA DE RANGOS (ACUEDUCTO, EPM, TRIPLE A):'),
    # Gas
    ('CREG - Gas natural (CALIDDA, QUAVII, CONTUGAS):',
     'CREG - Gas natural (VANTI, ALCANOS DE COLOMBIA, GASES DE OCCIDENTE, GASES DEL CARIBE):'),
    ('  * Cargo fijo gas → cuenta 636301', '  * Cargo fijo gas → cuenta 519515'),
    ('  * Consumo gas natural → cuenta 636302', '  * Consumo gas natural → cuenta 519515'),
    ('  * Transporte/distribucion gas → cuenta 636303', '  * Transporte/distribucion gas → cuenta 519515'),
    # Telecomunicaciones
    ('CRC - Telecomunicaciones (MOVISTAR, CLARO, ENTEL, BITEL):',
     'CRC - Telecomunicaciones (CLARO, MOVISTAR, WOM, TIGO-UNE):'),
    ('  * Renta basica / cargo fijo → cuenta 636401', '  * Renta basica / cargo fijo → cuenta 513540'),
    ('  * Internet / banda ancha → cuenta 636402', '  * Internet / banda ancha → cuenta 513595'),
    ('  * Telefonia → cuenta 636403', '  * Telefonia → cuenta 513540'),
    # Keywords FAZNI sin ley peruana
    ('"keywords": ("FAZNI", "LEY 27510", "FONDO SOCIAL")', '"keywords": ("FAZNI", "FONDO DE SOLIDARIDAD ENERGETICA")'),
]

count = 0
for old, new in FIXES:
    if old in text:
        count += text.count(old)
        text = text.replace(old, new)

P.write_text(text, encoding="utf-8")
print("Correcciones purchases.py:", count)