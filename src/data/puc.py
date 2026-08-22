"""Plan Unico de Cuentas (PUC) - Colombia.

Basado en el Decreto 2650 de 1993 y el catalogo de cuentas usado por
las NIIF para PYMES (Grupo 2). Estructura de tupla compatible con
puc.py para no requerir cambios en accounting.py / ChartAccount.

Each entry: (code, name, statement, nature, accepts_cost_center, accepts_partner)
  statement : "BALANCE" | "PL"
  nature    : "DEBIT"   | "CREDIT"

Clases PUC:
  1 Activo | 2 Pasivo | 3 Patrimonio | 4 Ingresos
  5 Gastos | 6 Costos de Ventas | 7 Costos de Produccion
  8 Cuentas de Orden Deudoras | 9 Cuentas de Orden Acreedoras
"""

PUC_ACCOUNTS: list[tuple[str, str, str, str, bool, bool]] = [
    # ─── CLASE 1: ACTIVO ─────────────────────────────────────────────
    ("11", "Efectivo y Equivalentes al Efectivo", "BALANCE", "DEBIT", False, False),
    ("1105", "Caja", "BALANCE", "DEBIT", False, False),
    ("110505", "Caja general", "BALANCE", "DEBIT", False, False),
    ("110510", "Cajas menores", "BALANCE", "DEBIT", False, False),
    ("1110", "Bancos", "BALANCE", "DEBIT", False, False),
    ("111005", "Moneda nacional", "BALANCE", "DEBIT", False, False),
    ("111010", "Moneda extranjera", "BALANCE", "DEBIT", False, False),
    ("1115", "Remesas en Transito", "BALANCE", "DEBIT", False, False),
    ("1120", "Cuentas de Ahorro", "BALANCE", "DEBIT", False, False),
    ("1125", "Fondos", "BALANCE", "DEBIT", False, False),

    ("12", "Inversiones", "BALANCE", "DEBIT", False, False),
    ("1205", "Acciones", "BALANCE", "DEBIT", False, False),
    ("1210", "Cuotas o Partes de Interes Social", "BALANCE", "DEBIT", False, False),
    ("1215", "Bonos", "BALANCE", "DEBIT", False, False),
    ("1220", "Cedulas", "BALANCE", "DEBIT", False, False),
    ("1225", "Certificados", "BALANCE", "DEBIT", False, False),
    ("1230", "Papeles Comerciales", "BALANCE", "DEBIT", False, False),
    ("1235", "Titulos", "BALANCE", "DEBIT", False, False),
    ("1295", "Provision Inversiones", "BALANCE", "CREDIT", False, False),

    ("13", "Deudores (Cuentas por Cobrar)", "BALANCE", "DEBIT", False, True),
    ("1305", "Clientes Nacionales", "BALANCE", "DEBIT", False, True),
    ("130505", "Clientes nacionales", "BALANCE", "DEBIT", False, True),
    ("1310", "Clientes del Exterior", "BALANCE", "DEBIT", False, True),
    ("1330", "Anticipos y Avances", "BALANCE", "DEBIT", False, True),
    ("1355", "Anticipo de Impuestos y Contribuciones o Saldos a Favor", "BALANCE", "DEBIT", False, False),
    ("135515", "Retencion en la fuente", "BALANCE", "DEBIT", False, False),
    ("135517", "Impuesto sobre las ventas retenido - IVA", "BALANCE", "DEBIT", False, False),
    ("135518", "Impuesto de industria y comercio retenido - ICA", "BALANCE", "DEBIT", False, False),
    ("135595", "Anticipo de impuesto de renta y complementarios", "BALANCE", "DEBIT", False, False),
    ("1360", "Cuentas por Cobrar a Trabajadores", "BALANCE", "DEBIT", False, True),
    ("1365", "Cuentas por Cobrar a Socios y Accionistas", "BALANCE", "DEBIT", False, True),
    ("1380", "Deudores Varios", "BALANCE", "DEBIT", False, True),
    ("1399", "Provision Deudores (Deterioro)", "BALANCE", "CREDIT", False, False),

    ("14", "Inventarios", "BALANCE", "DEBIT", False, False),
    ("1405", "Materias Primas", "BALANCE", "DEBIT", False, False),
    ("1410", "Productos en Proceso", "BALANCE", "DEBIT", False, False),
    ("1430", "Productos Terminados", "BALANCE", "DEBIT", False, False),
    ("1435", "Mercancias no Fabricadas por la Empresa", "BALANCE", "DEBIT", False, False),
    ("1499", "Provision de Inventarios (Deterioro)", "BALANCE", "CREDIT", False, False),

    ("15", "Propiedades, Planta y Equipo", "BALANCE", "DEBIT", False, False),
    ("1504", "Terrenos", "BALANCE", "DEBIT", False, False),
    ("1508", "Construcciones y Edificaciones", "BALANCE", "DEBIT", False, False),
    ("1516", "Maquinaria y Equipo", "BALANCE", "DEBIT", False, False),
    ("1520", "Equipo de Oficina", "BALANCE", "DEBIT", False, False),
    ("1524", "Equipo de Computacion y Comunicacion", "BALANCE", "DEBIT", False, False),
    ("1528", "Equipo de Transporte, Tracción y Elevación", "BALANCE", "DEBIT", False, False),
    ("1592", "Depreciacion Acumulada", "BALANCE", "CREDIT", False, False),
    ("1596", "Provision Propiedades, Planta y Equipo (Deterioro)", "BALANCE", "CREDIT", False, False),

    ("16", "Intangibles", "BALANCE", "DEBIT", False, False),
    ("1605", "Credito Mercantil", "BALANCE", "DEBIT", False, False),
    ("1610", "Marcas", "BALANCE", "DEBIT", False, False),
    ("1615", "Patentes", "BALANCE", "DEBIT", False, False),
    ("1625", "Licencias", "BALANCE", "DEBIT", False, False),
    ("1630", "Software", "BALANCE", "DEBIT", False, False),
    ("1698", "Amortizacion Acumulada de Intangibles", "BALANCE", "CREDIT", False, False),

    ("17", "Diferidos", "BALANCE", "DEBIT", False, False),
    ("1705", "Gastos Pagados por Anticipado", "BALANCE", "DEBIT", False, False),
    ("170505", "Seguros", "BALANCE", "DEBIT", False, False),
    ("170510", "Arrendamientos", "BALANCE", "DEBIT", False, False),

    ("19", "Valorizaciones", "BALANCE", "DEBIT", False, False),

    # ─── CLASE 2: PASIVO ─────────────────────────────────────────────
    ("21", "Obligaciones Financieras", "BALANCE", "CREDIT", False, True),
    ("2105", "Bancos Nacionales", "BALANCE", "CREDIT", False, True),
    ("2110", "Bancos del Exterior", "BALANCE", "CREDIT", False, True),
    ("2115", "Corporaciones Financieras", "BALANCE", "CREDIT", False, True),
    ("2120", "Compromisos de Recompra de Cartera Negociada", "BALANCE", "CREDIT", False, False),

    ("22", "Proveedores", "BALANCE", "CREDIT", False, True),
    ("2205", "Nacionales", "BALANCE", "CREDIT", False, True),
    ("2210", "Del Exterior", "BALANCE", "CREDIT", False, True),
    ("2215", "Cuentas Corrientes Comerciales", "BALANCE", "CREDIT", False, True),

    ("23", "Cuentas por Pagar", "BALANCE", "CREDIT", False, True),
    ("2335", "Costos y Gastos por Pagar", "BALANCE", "CREDIT", False, True),
    ("2355", "Deudas con Accionistas o Socios", "BALANCE", "CREDIT", False, True),
    ("2360", "Dividendos o Participaciones por Pagar", "BALANCE", "CREDIT", False, False),
    ("2365", "Retencion en la Fuente", "BALANCE", "CREDIT", False, False),
    ("236505", "Salarios y pagos laborales", "BALANCE", "CREDIT", False, False),
    ("236515", "Honorarios", "BALANCE", "CREDIT", False, False),
    ("236525", "Servicios", "BALANCE", "CREDIT", False, False),
    ("236530", "Arrendamientos", "BALANCE", "CREDIT", False, False),
    ("236540", "Compras", "BALANCE", "CREDIT", False, False),
    ("2367", "Impuesto de Industria y Comercio Retenido (ICA)", "BALANCE", "CREDIT", False, False),
    ("2368", "Impuesto de Timbre Retenido", "BALANCE", "CREDIT", False, False),
    ("2370", "Retenciones y Aportes de Nomina", "BALANCE", "CREDIT", False, False),
    ("237005", "Aportes a EPS", "BALANCE", "CREDIT", False, False),
    ("237006", "Aportes a fondos de pensiones", "BALANCE", "CREDIT", False, False),
    ("237010", "Aportes al ICBF, SENA y cajas de compensacion", "BALANCE", "CREDIT", False, False),
    ("2380", "Acreedores Varios", "BALANCE", "CREDIT", False, True),

    ("24", "Impuestos, Gravamenes y Tasas", "BALANCE", "CREDIT", False, False),
    ("2404", "De Renta y Complementarios", "BALANCE", "CREDIT", False, False),
    ("2408", "Impuesto sobre las Ventas por Pagar (IVA)", "BALANCE", "CREDIT", False, False),
    ("240801", "IVA generado (tarifa general 19%)", "BALANCE", "CREDIT", False, False),
    ("240802", "IVA descontable", "BALANCE", "DEBIT", False, False),
    ("2412", "De Industria y Comercio (ICA)", "BALANCE", "CREDIT", False, False),
    ("2424", "Impuesto al Patrimonio", "BALANCE", "CREDIT", False, False),
    ("2436", "De Vehiculos", "BALANCE", "CREDIT", False, False),
    ("2440", "Impuesto Nacional al Consumo por Pagar", "BALANCE", "CREDIT", False, False),

    ("25", "Obligaciones Laborales", "BALANCE", "CREDIT", True, False),
    ("2505", "Salarios por Pagar", "BALANCE", "CREDIT", True, False),
    ("2510", "Cesantias Consolidadas", "BALANCE", "CREDIT", True, False),
    ("2515", "Intereses sobre Cesantias", "BALANCE", "CREDIT", True, False),
    ("2520", "Prima de Servicios", "BALANCE", "CREDIT", True, False),
    ("2525", "Vacaciones Consolidadas", "BALANCE", "CREDIT", True, False),

    ("26", "Pasivos Estimados y Provisiones", "BALANCE", "CREDIT", False, False),
    ("2610", "Para Costos y Gastos", "BALANCE", "CREDIT", False, False),
    ("2615", "Para Obligaciones Laborales", "BALANCE", "CREDIT", False, False),
    ("2625", "Para Obligaciones Fiscales", "BALANCE", "CREDIT", False, False),

    ("27", "Diferidos (Pasivo)", "BALANCE", "CREDIT", False, False),
    ("2705", "Ingresos Recibidos por Anticipado", "BALANCE", "CREDIT", False, False),

    ("28", "Otros Pasivos", "BALANCE", "CREDIT", False, False),
    ("2805", "Anticipos y Avances Recibidos", "BALANCE", "CREDIT", False, True),
    ("2810", "Depositos Recibidos", "BALANCE", "CREDIT", False, False),

    # ─── CLASE 3: PATRIMONIO ─────────────────────────────────────────
    ("31", "Capital Social", "BALANCE", "CREDIT", False, False),
    ("3105", "Capital Suscrito y Pagado", "BALANCE", "CREDIT", False, False),
    ("3115", "Aportes Sociales", "BALANCE", "CREDIT", False, False),

    ("32", "Superavit de Capital", "BALANCE", "CREDIT", False, False),
    ("3205", "Prima en Colocacion de Acciones", "BALANCE", "CREDIT", False, False),

    ("33", "Reservas", "BALANCE", "CREDIT", False, False),
    ("3305", "Reserva Legal", "BALANCE", "CREDIT", False, False),
    ("3310", "Reservas Estatutarias", "BALANCE", "CREDIT", False, False),

    ("36", "Resultados del Ejercicio", "BALANCE", "CREDIT", False, False),
    ("3605", "Utilidad del Ejercicio", "BALANCE", "CREDIT", False, False),
    ("3610", "Perdida del Ejercicio", "BALANCE", "DEBIT", False, False),

    ("37", "Resultados de Ejercicios Anteriores", "BALANCE", "CREDIT", False, False),
    ("3705", "Utilidades Acumuladas", "BALANCE", "CREDIT", False, False),
    ("3710", "Perdidas Acumuladas", "BALANCE", "DEBIT", False, False),

    # ─── CLASE 4: INGRESOS ───────────────────────────────────────────
    ("41", "Ingresos Operacionales", "PL", "CREDIT", False, True),
    ("4135", "Comercio al por Mayor y al por Menor", "PL", "CREDIT", False, True),
    ("4140", "Servicios", "PL", "CREDIT", False, True),
    ("414005", "Servicios prestados", "PL", "CREDIT", False, True),
    ("4155", "Actividades Inmobiliarias, Empresariales y de Alquiler", "PL", "CREDIT", False, True),
    ("4175", "Devoluciones en Ventas (DB)", "PL", "DEBIT", False, True),
    ("4185", "Descuentos Comerciales Condicionados", "PL", "DEBIT", False, True),

    ("42", "Ingresos No Operacionales", "PL", "CREDIT", False, False),
    ("4210", "Financieros", "PL", "CREDIT", False, False),
    ("421001", "Intereses", "PL", "CREDIT", False, False),
    ("421005", "Diferencia en cambio", "PL", "CREDIT", False, False),
    ("4218", "Arrendamientos", "PL", "CREDIT", False, False),
    ("4220", "Utilidad en Venta de Propiedades, Planta y Equipo", "PL", "CREDIT", False, False),
    ("4245", "Recuperaciones", "PL", "CREDIT", False, False),
    ("4295", "Diversos", "PL", "CREDIT", False, False),

    # ─── CLASE 5: GASTOS ─────────────────────────────────────────────
    ("51", "Gastos Operacionales de Administracion", "PL", "DEBIT", True, False),
    ("5105", "Gastos de Personal", "PL", "DEBIT", True, False),
    ("510506", "Sueldos", "PL", "DEBIT", True, False),
    ("510527", "Auxilio de transporte", "PL", "DEBIT", True, False),
    ("510530", "Cesantias", "PL", "DEBIT", True, False),
    ("510533", "Intereses sobre cesantias", "PL", "DEBIT", True, False),
    ("510536", "Prima de servicios", "PL", "DEBIT", True, False),
    ("510539", "Vacaciones", "PL", "DEBIT", True, False),
    ("510568", "Aportes a EPS", "PL", "DEBIT", True, False),
    ("510569", "Aportes a fondos de pensiones y/o cesantias", "PL", "DEBIT", True, False),
    ("510570", "Aportes a ARL", "PL", "DEBIT", True, False),
    ("510572", "Aportes al ICBF, SENA y cajas de compensacion", "PL", "DEBIT", True, False),
    ("5110", "Honorarios", "PL", "DEBIT", True, True),
    ("5115", "Impuestos", "PL", "DEBIT", True, False),
    ("511105", "Industria y comercio (ICA)", "PL", "DEBIT", True, False),
    ("511110", "De vehiculos", "PL", "DEBIT", True, False),
    ("511115", "De timbre", "PL", "DEBIT", True, False),
    ("511120", "A la propiedad raiz (predial)", "PL", "DEBIT", True, False),
    ("511195", "IVA descontable no atribuible / mayor valor del gasto", "PL", "DEBIT", True, False),
    ("5120", "Arrendamientos", "PL", "DEBIT", True, True),
    ("5125", "Contribuciones y Afiliaciones", "PL", "DEBIT", True, False),
    ("5130", "Seguros", "PL", "DEBIT", True, False),
    ("5135", "Servicios", "PL", "DEBIT", True, True),
    ("513506", "Acueducto y alcantarillado", "PL", "DEBIT", True, False),
    ("513525", "Aseo y vigilancia", "PL", "DEBIT", True, True),
    ("513530", "Energia electrica", "PL", "DEBIT", True, False),
    ("513535", "Correo, portes y telegramas", "PL", "DEBIT", True, False),
    ("513540", "Telefono", "PL", "DEBIT", True, False),
    ("513595", "Internet y comunicaciones", "PL", "DEBIT", True, False),
    ("5140", "Gastos Legales", "PL", "DEBIT", True, False),
    ("5145", "Mantenimiento y Reparaciones", "PL", "DEBIT", True, True),
    ("5150", "Adecuacion e Instalacion", "PL", "DEBIT", True, False),
    ("5155", "Gastos de Viaje", "PL", "DEBIT", True, False),
    ("5160", "Depreciaciones", "PL", "DEBIT", True, False),
    ("5165", "Amortizaciones", "PL", "DEBIT", True, False),
    ("5195", "Diversos", "PL", "DEBIT", True, False),
    ("519505", "Utiles, papeleria y fotocopias", "PL", "DEBIT", True, False),
    ("519515", "Combustibles y lubricantes", "PL", "DEBIT", True, False),
    ("519595", "Otros", "PL", "DEBIT", True, False),
    ("5199", "Provisiones (Deterioro)", "PL", "DEBIT", True, False),

    ("52", "Gastos Operacionales de Ventas", "PL", "DEBIT", True, False),
    ("5205", "Gastos de Personal (Ventas)", "PL", "DEBIT", True, False),
    ("5235", "Servicios (Ventas)", "PL", "DEBIT", True, True),
    ("5240", "Gastos de Viaje (Ventas)", "PL", "DEBIT", True, False),
    ("5255", "Gastos de Viaje", "PL", "DEBIT", True, False),
    ("5295", "Diversos (Ventas)", "PL", "DEBIT", True, False),
    ("529530", "Publicidad, propaganda y promocion", "PL", "DEBIT", True, True),
    ("529535", "Comisiones", "PL", "DEBIT", True, True),

    ("53", "Gastos No Operacionales", "PL", "DEBIT", False, False),
    ("5305", "Financieros", "PL", "DEBIT", False, False),
    ("530505", "Comision", "PL", "DEBIT", False, False),
    ("530515", "Gravamen a los movimientos financieros (4x1000)", "PL", "DEBIT", False, False),
    ("530520", "Diferencia en cambio", "PL", "DEBIT", False, False),
    ("530525", "Intereses", "PL", "DEBIT", False, True),
    ("5310", "Perdida en Venta y Retiro de Bienes", "PL", "DEBIT", False, False),
    ("5395", "Gastos Diversos", "PL", "DEBIT", False, False),

    ("54", "Impuesto de Renta y Complementarios", "PL", "DEBIT", False, False),
    ("5405", "Impuesto de Renta y Complementarios", "PL", "DEBIT", False, False),

    # ─── CLASE 6: COSTOS DE VENTAS ───────────────────────────────────
    ("61", "Costo de Ventas y de Prestacion de Servicios", "PL", "DEBIT", False, False),
    ("6135", "Comercio al por Mayor y al por Menor", "PL", "DEBIT", False, False),
    ("6140", "Costo de Servicios", "PL", "DEBIT", False, False),

    # ─── CLASE 7: COSTOS DE PRODUCCION O DE OPERACION ────────────────
    ("71", "Materia Prima", "PL", "DEBIT", True, False),
    ("72", "Mano de Obra Directa", "PL", "DEBIT", True, False),
    ("73", "Costos Indirectos", "PL", "DEBIT", True, False),
    ("7305", "Servicios", "PL", "DEBIT", True, False),
    ("7395", "Otros", "PL", "DEBIT", True, False),

    # ─── CLASE 8 y 9: CUENTAS DE ORDEN ───────────────────────────────
    ("81", "Derechos Contingentes", "BALANCE", "DEBIT", False, False),
    ("83", "Deudoras de Control", "BALANCE", "DEBIT", False, False),
    ("91", "Responsabilidades Contingentes", "BALANCE", "CREDIT", False, False),
    ("93", "Acreedoras de Control", "BALANCE", "CREDIT", False, False),
]
