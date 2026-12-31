# Flujo de IA para compras en Colombia

## Responsabilidad de la IA

La IA lee la factura o soporte y devuelve un borrador estructurado para los formularios de compras. Debe preservar el vínculo entre encabezado, líneas, impuestos y asignaciones de cada producto.

Por cada documento identifica proveedor y NIT del emisor, tipo/serie/número, fechas, moneda, subtotal, IVA impreso, retenciones que consten en el soporte y total. No inventa identificadores ni impuestos. La tarifa tributaria se conserva por línea desde la factura; no se presume 19 % para completar una lectura ausente.

Por cada línea identifica descripción, unidad, cantidad, precio, subtotal, IVA/base cuando se encuentre, naturaleza de inventario/activo/gasto/servicio, cuenta PUC, nombre de cuenta, centro de costo, tratamiento tributario, motivo, confianza y necesidad de revisión. Para artículos de inventario también entrega clase del artículo, código estructurado de catálogo, naturaleza, rubro, tipo, coincidencia de catálogo y cuenta asociada.

## Reglas de asignación y revisión

- La IA evalúa cinco dimensiones por producto: naturaleza, destino, tratamiento contable, IVA y centro de costo/proyecto. 1415 se usa cuando el documento vincula el material con aplicación directa a una obra en curso; si queda almacenado sin asignación a una obra, se conserva en inventario (1405). Los flexómetros, palas y martillos de consumo operativo se asignan a 1455; activos de vida útil prolongada quedan sujetos a la política de capitalización.
- Cada línea lleva su propio centro de costo hasta el asiento, incluidas las líneas de inventario. Para productos operativos se propone OPS-PROD; si hay proyecto/centro explícito en la factura, se conserva y se envía a Almacén junto al destino.
- Los productos reconocidos por catálogo o regla local llevan confianza de clasificación y no piden digitación manual de cuenta/centro. Se marca revisión cuando falta evidencia, hay ambigüedad material, posible capitalización u obligación tributaria/documental que no se puede resolver con los datos disponibles.
- El IVA descontable depende del soporte, destinación y reglas aplicables. Conceptos compartidos entre operaciones gravadas, exentas o excluidas requieren el tratamiento proporcional pertinente. ICA y reteICA dependen del municipio y sus reglas configuradas; no se inventan tarifas.
- La IA no crea una retención solo porque exista una categoría genérica. Identifica la retención impresa y deja el análisis de aplicación sujeto a la condición del pagador, proveedor, concepto, base y jurisdicción.

## Propagación a formularios y módulos relacionados

1. **Formulario de compras:** el resultado llena encabezado, proveedor, fechas, valores, líneas, PUC, centros, IVA, advertencias y conciliación. La persona confirma o corrige el borrador antes de guardar.
2. **Plan de cuentas y centros de costo:** se envían `accounts_to_upsert`, `cost_centers_to_upsert` y el asiento por línea a `POST /api/v1/ledger/purchase-invoice`.
3. **Contabilidad / libro diario / auxiliar de compras:** el servicio registra la factura como cuenta por pagar, conserva proveedor, valores y líneas clasificadas en el metadato financiero, y genera el asiento contable balanceado.
4. **Almacén / kardex:** las líneas físicas mantienen `is_inventory`, `item_class`, cuenta PUC, centro, `catalog_code`, atributos del catálogo y unidad/cantidad/costo dentro de `items` y `line_items`. El endpoint de compras mantiene esas líneas en pendientes de almacén para validación del movimiento físico, sin duplicar el asiento de proveedor.
5. **Guía de remisión:** al abrirse desde la factura, usa fecha y cantidad de bultos derivados; el detalle de productos y cantidades procede de las líneas reconocidas en la misma factura.
6. **Auditoría:** se preservan fuente IA/manual, nombre de archivo, confianza, motivos, conciliación, advertencias contables, tributarias y legales, y sustento de cambios.

## Condiciones de integridad

- Debe y haber deben cuadrar con el total del documento y las retenciones aplicables.
- Los productos no se deben perder ni reagrupar entre OCR, vista previa, payload de compra, metadatos financieros y pendientes de almacén.
- El almacén puede completar ubicación, bodega y recepción física; no vuelve a pedir la cuenta PUC ni el centro que ya asignó la IA.
- La creación/posteo ocurre al confirmar el formulario. La lectura IA es un borrador; no transmite por sí misma documentos a DIAN ni confirma una recepción física.
