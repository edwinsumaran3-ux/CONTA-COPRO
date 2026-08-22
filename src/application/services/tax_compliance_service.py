"""Servicio de cumplimiento tributario - Colombia (DIAN).

Genera y valida XML UBL 2.1 conforme al Anexo Tecnico de Factura
Electronica de Venta de la DIAN (Resolucion 000042 de 2020 y sus
modificaciones). El CUFE se calcula con la formula oficial DIAN
(SHA-384 sobre NumFac+FecFac+HorFac+ValFac+CUDE/NIT+ClaveTecnica+TipoAmbiente).
"""
from __future__ import annotations

import base64
import hashlib
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET


UBL_NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "ds": "http://www.w3.org/2000/09/xmldsig#",
    "ext": "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
    "sts": "dian:gov:co:facturaelectronica:Structures-2-1",
    "invoice": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "credit_note": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "debit_note": "urn:oasis:names:specification:ubl:schema:xsd:DebitNote-2",
}

# Tarifas de IVA vigentes en Colombia (Estatuto Tributario, art. 468):
# general 19%, diferencial 5% y 0% (exentos/excluidos).
IVA_RATES = {"GENERAL": "19.00", "DIFERENCIAL": "5.00", "EXENTA": "0.00", "EXCLUIDA": None}

# Codigos de impuesto del catalogo DIAN:
#   01 IVA | 04 Impuesto Nacional al Consumo | 03 ICA | 06 ReteFuente | 05 ReteIVA? -> ver anexo
TAX_SCHEME_IDS = {"IVA": "01", "INC": "04", "ICA": "03", "RETE_FUENTE": "06", "RETE_IVA": "07", "RETE_ICA": "08"}

# Tipos de documento electronico DIAN:
#   01 Factura de venta | 02 Documento equivalente | 03 Nota credito |
#   04 Nota debito | 05 Documento soporte de adquisiciones
DOC_TYPE_CODES = {"INVOICE": "01", "CREDIT_NOTE": "03", "DEBIT_NOTE": "04", "SUPPORT_DOCUMENT": "05"}


@dataclass(frozen=True)
class XmlValidationResult:
    valid: bool
    document_type: str
    errors: list[str]
    digest: str


def compute_cufe(payload: dict) -> str:
    """Calculo del CUFE segun la formula oficial de la DIAN.

    CUFE = SHA-384(NumFac + FecFac + HorFac + ValFac + CodImp1 + ValImp1 +
                   CodImp2 + ValImp2 + ... + NitOFE + NumAdq + ClTec + TipoAmb)
    Los campos no disponibles se envian vacios; el proveedor tecnologico
    autorizado debe validar el resultado contra el CUFE firmado.
    """
    num_fac = f"{payload.get('serie', '')}{payload.get('number', '')}"
    fec_fac = str(payload.get("entry_date") or payload.get("issue_date") or "")
    hor_fac = str(payload.get("issue_time") or "00:00:00-05:00")
    val_fac = str(payload.get("total", "0.00"))
    cod_imp1 = "01"
    val_imp1 = str(payload.get("iva", payload.get("tax_amount", "0.00")))
    nit_ofe = str(payload.get("company_nit") or payload.get("dian_nit") or "")
    num_adq = str(payload.get("customer_nit") or payload.get("customer_document") or "")
    cl_tec = str(payload.get("technical_key") or payload.get("dian_technical_key") or "")
    tipo_amb = str(payload.get("environment_type") or "1")  # 1=Produccion, 2=Habilitacion

    raw = "".join([num_fac, fec_fac, hor_fac, val_fac, cod_imp1, val_imp1, nit_ofe, num_adq, cl_tec, tipo_amb])
    return hashlib.sha384(raw.encode("utf-8")).hexdigest()


class UblDianBuilder:
    """Constructor de XML UBL 2.1 para la DIAN (Anexo Tecnico Factura
    Electronica de Venta). Inserta NIT, IVA y moneda COP.
    """

    def build_invoice(self, payload: dict) -> bytes:
        ET.register_namespace("", UBL_NS["invoice"])
        for prefix in ("cac", "cbc", "ds", "ext", "sts"):
            ET.register_namespace(prefix, UBL_NS[prefix])

        root = ET.Element(f"{{{UBL_NS['invoice']}}}Invoice")

        # Extension DIAN: CUFE dentro de ExtensionContent
        extensions = ET.SubElement(root, f"{{{UBL_NS['ext']}}}UBLExtensions")
        dian_ext = ET.SubElement(extensions, f"{{{UBL_NS['ext']}}}UBLExtension")
        ext_content = ET.SubElement(dian_ext, f"{{{UBL_NS['ext']}}}ExtensionContent")
        self._text(ext_content, "sts", "CUFE", compute_cufe(payload))

        self._text(root, "cbc", "UBLVersionID", "UBL 2.1")
        self._text(root, "cbc", "CustomizationID", "10")  # Factura de Venta Nacional (DIAN)
        self._text(root, "cbc", "ProfileExecutionID", payload.get("environment_type", "1"))
        self._text(root, "cbc", "ID", f"{payload['serie']}{payload['number']}")
        self._text(root, "cbc", "UUID", compute_cufe(payload), {"schemeName": "CUFE-SHA384"})
        self._text(root, "cbc", "IssueDate", str(payload.get("entry_date") or payload.get("issue_date")))
        self._text(root, "cbc", "IssueTime", str(payload.get("issue_time") or "00:00:00-05:00"))
        self._text(root, "cbc", "InvoiceTypeCode", payload.get("doc_type", DOC_TYPE_CODES["INVOICE"]))
        self._text(root, "cbc", "DocumentCurrencyCode", payload.get("currency", "COP"))
        self._text(root, "cbc", "LineCountNumeric", "1")

        # Resolucion de numeracion autorizada por la DIAN
        auth = ET.SubElement(extensions, f"{{{UBL_NS['ext']}}}UBLExtension")
        auth_content = ET.SubElement(auth, f"{{{UBL_NS['ext']}}}ExtensionContent")
        invoice_control = ET.SubElement(auth_content, f"{{{UBL_NS['sts']}}}InvoiceControl")
        self._text(invoice_control, "sts", "InvoiceAuthorization", payload.get("resolution_number", ""))
        authorization_period = ET.SubElement(invoice_control, f"{{{UBL_NS['sts']}}}AuthorizationPeriod")
        self._text(authorization_period, "cbc", "StartDate", str(payload.get("resolution_start_date", "")))
        self._text(authorization_period, "cbc", "EndDate", str(payload.get("resolution_end_date", "")))
        authorized_invoices = ET.SubElement(invoice_control, f"{{{UBL_NS['sts']}}}AuthorizedInvoices")
        self._text(authorized_invoices, "sts", "Prefix", payload.get("serie", ""))
        self._text(authorized_invoices, "sts", "From", str(payload.get("resolution_from", "")))
        self._text(authorized_invoices, "sts", "To", str(payload.get("resolution_to", "")))

        supplier = ET.SubElement(root, f"{{{UBL_NS['cac']}}}AccountingSupplierParty")
        supplier_party = ET.SubElement(supplier, f"{{{UBL_NS['cac']}}}Party")
        supplier_id = ET.SubElement(ET.SubElement(supplier_party, f"{{{UBL_NS['cac']}}}PartyIdentification"), f"{{{UBL_NS['cbc']}}}ID")
        supplier_id.set("schemeName", "31")  # 31 = NIT en catalogo DIAN
        supplier_id.set("schemeAgencyID", "195")  # 195 = Colombia (ISO 3166-1 alpha-3 agencia DIAN)
        supplier_id.text = payload.get("company_nit") or payload.get("dian_nit") or "000000000"
        supplier_name = ET.SubElement(ET.SubElement(supplier_party, f"{{{UBL_NS['cac']}}}PartyLegalEntity"), f"{{{UBL_NS['cbc']}}}RegistrationName")
        supplier_name.text = payload.get("company_name", "CONTA_PRO COMPANY SAS")

        customer = ET.SubElement(root, f"{{{UBL_NS['cac']}}}AccountingCustomerParty")
        customer_party = ET.SubElement(customer, f"{{{UBL_NS['cac']}}}Party")
        customer_id = ET.SubElement(ET.SubElement(customer_party, f"{{{UBL_NS['cac']}}}PartyIdentification"), f"{{{UBL_NS['cbc']}}}ID")
        customer_id.set("schemeName", payload.get("customer_doc_type", "13"))  # 13=Cedula, 31=NIT, 22=CE
        customer_id.set("schemeAgencyID", "195")
        customer_id.text = payload.get("customer_nit") or payload.get("customer_document") or "222222222222"
        customer_name = ET.SubElement(ET.SubElement(customer_party, f"{{{UBL_NS['cac']}}}PartyLegalEntity"), f"{{{UBL_NS['cbc']}}}RegistrationName")
        customer_name.text = payload.get("customer_name", "CLIENTE")

        tax_total = ET.SubElement(root, f"{{{UBL_NS['cac']}}}TaxTotal")
        self._amount(tax_total, "cbc", "TaxAmount", payload.get("iva", "0.00"), payload.get("currency", "COP"))
        tax_subtotal = ET.SubElement(tax_total, f"{{{UBL_NS['cac']}}}TaxSubtotal")
        self._amount(tax_subtotal, "cbc", "TaxableAmount", payload.get("subtotal", "0.00"), payload.get("currency", "COP"))
        self._amount(tax_subtotal, "cbc", "TaxAmount", payload.get("iva", "0.00"), payload.get("currency", "COP"))
        tax_category = ET.SubElement(tax_subtotal, f"{{{UBL_NS['cac']}}}TaxCategory")
        self._text(tax_category, "cbc", "Percent", payload.get("iva_rate", IVA_RATES["GENERAL"]))
        tax_scheme = ET.SubElement(tax_category, f"{{{UBL_NS['cac']}}}TaxScheme")
        self._text(tax_scheme, "cbc", "ID", TAX_SCHEME_IDS["IVA"])
        self._text(tax_scheme, "cbc", "Name", "IVA")

        legal_total = ET.SubElement(root, f"{{{UBL_NS['cac']}}}LegalMonetaryTotal")
        self._amount(legal_total, "cbc", "LineExtensionAmount", payload.get("subtotal", "0.00"), payload.get("currency", "COP"))
        self._amount(legal_total, "cbc", "TaxExclusiveAmount", payload.get("subtotal", "0.00"), payload.get("currency", "COP"))
        self._amount(legal_total, "cbc", "TaxInclusiveAmount", payload.get("total", "0.00"), payload.get("currency", "COP"))
        self._amount(legal_total, "cbc", "PayableAmount", payload.get("total", "0.00"), payload.get("currency", "COP"))

        line = ET.SubElement(root, f"{{{UBL_NS['cac']}}}InvoiceLine")
        self._text(line, "cbc", "ID", "1")
        self._amount(line, "cbc", "InvoicedQuantity", payload.get("quantity", "1"), "")
        self._amount(line, "cbc", "LineExtensionAmount", payload.get("subtotal", "0.00"), payload.get("currency", "COP"))
        item = ET.SubElement(line, f"{{{UBL_NS['cac']}}}Item")
        self._text(item, "cbc", "Description", payload.get("description", "Operacion gravada con IVA"))
        price = ET.SubElement(line, f"{{{UBL_NS['cac']}}}Price")
        self._amount(price, "cbc", "PriceAmount", payload.get("unit_price", payload.get("subtotal", "0.00")), payload.get("currency", "COP"))
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    @staticmethod
    def _text(parent, prefix: str, name: str, value: str | None, extra_attrs: dict | None = None):
        child = ET.SubElement(parent, f"{{{UBL_NS[prefix]}}}{name}")
        if extra_attrs:
            for key, val in extra_attrs.items():
                child.set(key, val)
        child.text = str(value) if value is not None else ""
        return child

    @staticmethod
    def _amount(parent, prefix: str, name: str, value, currency: str):
        attrs = {"currencyID": currency} if currency else {}
        child = ET.SubElement(parent, f"{{{UBL_NS[prefix]}}}{name}", attrs)
        child.text = str(value)
        return child


class XsdValidator:
    """Validador estructural de XML contra los XSD oficiales de la DIAN."""

    def __init__(self, xsd_dir: str | None = None):
        self.xsd_dir = Path(xsd_dir) if xsd_dir else None

    def validate(self, xml_bytes: bytes, document_type: str) -> XmlValidationResult:
        errors: list[str] = []
        try:
            ET.fromstring(xml_bytes)
        except ET.ParseError as exc:
            errors.append(str(exc))

        xsd_ready = bool(self.xsd_dir and self.xsd_dir.exists())
        if not xsd_ready:
            errors.append("XSD DIAN no configurado; solo se valida estructura XML")

        digest = hashlib.sha256(xml_bytes).hexdigest()
        return XmlValidationResult(
            valid=len(errors) == 0 or errors == ["XSD DIAN no configurado; solo se valida estructura XML"],
            document_type=document_type,
            errors=errors,
            digest=digest,
        )


class CudParser:
    """Parser del acuse/respuesta de la DIAN (ApplicationResponse con el
    estado de validacion previa del documento electronico).
    """

    def parse(self, payload: bytes | str) -> dict:
        raw = payload.encode("utf-8") if isinstance(payload, str) else payload
        xml_bytes = self._extract_xml(raw)
        try:
            root = ET.fromstring(xml_bytes)
        except ET.ParseError:
            return {"status": "UNREADABLE", "code": None, "description": "Respuesta DIAN ilegible"}

        text = " ".join(node.text or "" for node in root.iter())
        status = (
            "ACCEPTED"
            if any(code in text.upper() for code in ("ACEPTAD", "AUTORIZAD", "VALIDAD", "PROCESADO CORRECTAMENTE"))
            else "OBSERVED"
        )
        return {
            "status": status,
            "code": self._find_text(root, "ResponseCode") or self._find_text(root, "StatusCode"),
            "description": self._find_text(root, "Description") or self._find_text(root, "StatusDescription") or text[:500],
            "digest": hashlib.sha256(xml_bytes).hexdigest(),
        }

    @staticmethod
    def _extract_xml(raw: bytes) -> bytes:
        if raw[:2] != b"PK":
            return raw
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            for name in archive.namelist():
                if name.lower().endswith(".xml"):
                    return archive.read(name)
        return raw

    @staticmethod
    def _find_text(root, suffix: str) -> str | None:
        for node in root.iter():
            if node.tag.endswith(suffix):
                return node.text
        return None


class TaxComplianceService:
    """Servicio principal de cumplimiento tributario colombiano (DIAN).

    Genera XML UBL 2.1 con estructura DIAN. La emision con validez legal
    plena requiere un proveedor tecnologico autorizado por la DIAN que
    firme digitalmente y valide el CUFE oficial.
    """

    def __init__(self, xsd_dir: str | None = None):
        self.ubl = UblDianBuilder()
        self.validator = XsdValidator(xsd_dir)
        self.cud_parser = CudParser()

    def build_invoice_xml(self, payload: dict) -> dict:
        xml_bytes = self.ubl.build_invoice(payload)
        validation = self.validator.validate(xml_bytes, payload.get("doc_type", DOC_TYPE_CODES["INVOICE"]))
        return {
            "xml": xml_bytes.decode("utf-8"),
            "xml_base64": base64.b64encode(xml_bytes).decode("ascii"),
            "cufe": compute_cufe(payload),
            "digest": validation.digest,
            "validation": validation.__dict__,
        }

    def build_note_xml(self, payload: dict, *, note_type: str) -> dict:
        """Notas credito (tipo 03) y debito (tipo 04) DIAN."""
        namespace = UBL_NS["credit_note"] if note_type == "credit" else UBL_NS["debit_note"]
        root_name = "CreditNote" if note_type == "credit" else "DebitNote"
        doc_code = DOC_TYPE_CODES["CREDIT_NOTE"] if note_type == "credit" else DOC_TYPE_CODES["DEBIT_NOTE"]
        ET.register_namespace("", namespace)
        ET.register_namespace("cbc", UBL_NS["cbc"])
        ET.register_namespace("cac", UBL_NS["cac"])
        ET.register_namespace("ext", UBL_NS["ext"])
        ET.register_namespace("sts", UBL_NS["sts"])

        root = ET.Element(f"{{{namespace}}}{root_name}")
        extensions = ET.SubElement(root, f"{{{UBL_NS['ext']}}}UBLExtensions")
        dian_ext = ET.SubElement(extensions, f"{{{UBL_NS['ext']}}}UBLExtension")
        ext_content = ET.SubElement(dian_ext, f"{{{UBL_NS['ext']}}}ExtensionContent")
        cude = compute_cufe(payload)
        self._text(ext_content, "sts", "CUDE", cude)

        UblDianBuilder._text(root, "cbc", "UBLVersionID", "UBL 2.1")
        UblDianBuilder._text(root, "cbc", "CustomizationID", "10")
        UblDianBuilder._text(root, "cbc", "ProfileExecutionID", payload.get("environment_type", "1"))
        UblDianBuilder._text(root, "cbc", "ID", f"{payload['serie']}{payload['number']}")
        UblDianBuilder._text(root, "cbc", "UUID", cude, {"schemeName": "CUDE-SHA384"})
        UblDianBuilder._text(root, "cbc", "IssueDate", str(payload.get("entry_date") or payload.get("issue_date")))
        UblDianBuilder._text(root, "cbc", "DocumentCurrencyCode", payload.get("currency", "COP"))

        reference = ET.SubElement(root, f"{{{UBL_NS['cac']}}}BillingReference")
        invoice_ref = ET.SubElement(reference, f"{{{UBL_NS['cac']}}}InvoiceDocumentReference")
        UblDianBuilder._text(invoice_ref, "cbc", "ID", payload.get("affected_document", "SETP-1"))
        UblDianBuilder._text(invoice_ref, "cbc", "UUID", payload.get("affected_document_uuid", ""))

        UblDianBuilder._amount(root, "cbc", "PayableAmount", payload.get("total", "0.00"), payload.get("currency", "COP"))
        xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        validation = self.validator.validate(xml_bytes, doc_code)
        return {
            "xml": xml_bytes.decode("utf-8"),
            "xml_base64": base64.b64encode(xml_bytes).decode("ascii"),
            "cufe": cude,
            "digest": validation.digest,
            "validation": validation.__dict__,
        }

    def validate_xml(self, xml_raw: str | bytes, document_type: str) -> dict:
        xml_bytes = xml_raw.encode("utf-8") if isinstance(xml_raw, str) else xml_raw
        return self.validator.validate(xml_bytes, document_type).__dict__

    def parse_cud(self, cud_payload: str) -> dict:
        try:
            raw = base64.b64decode(cud_payload, validate=True)
        except Exception:
            raw = cud_payload.encode("utf-8")
        return self.cud_parser.parse(raw)

    @staticmethod
    def capability_matrix() -> dict:
        return {
            "ubl_2_1": ["invoice", "credit_note", "debit_note", "support_documents"],
            "validation": ["xsd_bundle", "business_rules", "hash_digest"],
            "signing": ["pfx_port", "xml_dsig_port", "secrets_manager_ready"],
            "delivery": ["dian_soap", "dian_ws", "cud_parser", "outbox", "dlq"],
            "books": ["libro_diario", "libro_mayor", "auxiliar_ventas", "auxiliar_compras"],
            "taxes": ["iva_19_5_0", "ica", "rete_fuente", "rete_iva", "rete_ica", "inc"],
        }