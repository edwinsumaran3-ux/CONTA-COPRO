from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
import unicodedata

import httpx


def normalize_text(value: object | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.replace("_", " ").upper().split())


def compute_nit_check_digit(nit: str) -> int | None:
    """Calcula el digito de verificacion del NIT colombiano (algoritmo DIAN,
    Resolucion 12557 de 2013 / mod 11 con vector de pesos oficial).
    """
    digits = "".join(ch for ch in nit if ch.isdigit())
    if not digits:
        return None
    weights = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]
    padded = digits.zfill(15)
    total = sum(int(d) * w for d, w in zip(padded, reversed(weights)))
    remainder = total % 11
    if remainder in (0, 1):
        return remainder
    return 11 - remainder


def normalize_nit(value: object | None) -> str | None:
    """Normaliza un NIT quitando puntos/guiones, sin el digito de verificacion."""
    normalized = normalize_text(value)
    if normalized is None:
        return None
    digits = "".join(ch for ch in normalized if ch.isdigit())
    return digits or None


def normalize_document_status(value: object | None) -> str | None:
    normalized = normalize_text(value)
    if normalized is None:
        return None
    code_map = {
        "0": "ACTIVO",
        "1": "ANULADO",
        "2": "NO EXISTE",
        "3": "AUTORIZADO",
        "4": "NO AUTORIZADO",
        "A": "ACTIVA",
        "C": "CANCELADA",
        "I": "INACTIVA",
    }
    return code_map.get(normalized, normalized)


@dataclass(frozen=True)
class DianDocumentReference:
    """Referencia de un documento electronico DIAN (factura, nota) para
    verificacion posterior. Reemplaza a DianDocumentReference.
    """
    document_type: str | None = None
    series: str | None = None
    number: str | None = None
    issue_date: str | None = None
    total_amount: str | None = None
    company_nit: str | None = None
    cufe: str | None = None

    @classmethod
    def from_payload(cls, payload: dict) -> "DianDocumentReference":
        document = payload.get("document") or payload.get("financial_document") or {}
        issue_date = document.get("issue_date") or payload.get("entry_date")
        total_amount = (
            document.get("total_amount")
            or document.get("total")
            or payload.get("total")
            or payload.get("total_amount")
        )
        return cls(
            document_type=document.get("document_type") or payload.get("doc_type"),
            series=document.get("series") or document.get("serie") or payload.get("serie"),
            number=document.get("number") or payload.get("number"),
            issue_date=issue_date.isoformat() if hasattr(issue_date, "isoformat") else issue_date,
            total_amount=str(Decimal(str(total_amount))) if total_amount is not None else None,
            company_nit=normalize_nit(document.get("company_nit") or payload.get("company_nit")),
            cufe=document.get("cufe") or payload.get("cufe"),
        )

    def is_complete_for_lookup(self) -> bool:
        return bool(self.company_nit and self.document_type and self.series and self.number)


@dataclass
class ColombiaRealtimeResult:
    """Resultado de verificacion de NIT (RUES/DIAN) y estado de documento.
    Reemplaza a ColombiaRealtimeResult.
    """
    nit: str | None
    check_digit: int | None = None
    taxpayer_status: str | None = None
    taxpayer_condition: str | None = None  # HABIDO / NO HABIDO (RUES DIAN)
    tax_regime: str | None = None
    document_status: str | None = None
    source: str = "not_configured"
    checked_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    raw_response: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "nit": self.nit,
            "check_digit": self.check_digit,
            "taxpayer_status": self.taxpayer_status,
            "taxpayer_condition": self.taxpayer_condition,
            "tax_regime": self.tax_regime,
            "document_status": self.document_status,
            "source": self.source,
            "checked_at": self.checked_at,
            "raw_response": self.raw_response,
            "warnings": self.warnings,
        }


class ColombiaRealtimeVerifier:
    """Verificacion configurable de NIT (RUES) y estado de documentos DIAN.
    Reemplaza a ColombiaRealtimeVerifier.

    IMPORTANTE: la DIAN no ofrece una API publica equivalente a la consulta
    NIT de DIAN. Las opciones reales son:
      1) Consultar el RUES (Registro Unico Empresarial y Social, camara de
         comercio) via su servicio de consulta publica, para existencia y
         estado de la empresa.
      2) Consultar el estado de un documento electronico (aceptado/
         rechazado) a traves del proveedor tecnologico autorizado por la
         DIAN que se use para emitir (Factus, Siigo, Alegra, etc.), cada
         uno con su propio endpoint y formato de respuesta.
    Esta clase deja ambos puntos de extension listos via URLs configurables.
    """

    def __init__(
        self,
        *,
        rues_lookup_url: str | None,
        dian_document_status_url: str | None = None,
        token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        self.rues_lookup_url = rues_lookup_url
        self.dian_document_status_url = dian_document_status_url
        self.token = token
        self.timeout_seconds = timeout_seconds

    def verify(self, nit: str | None, document: DianDocumentReference | None = None) -> ColombiaRealtimeResult:
        clean_nit = normalize_nit(nit)
        result = ColombiaRealtimeResult(nit=clean_nit, check_digit=compute_nit_check_digit(clean_nit) if clean_nit else None)
        if not clean_nit:
            result.warnings.append("NIT no enviado para verificacion RUES.")
            return result

        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        if not self.rues_lookup_url and not self.dian_document_status_url:
            result.warnings.append("RUES_LOOKUP_URL/DIAN_DOCUMENT_STATUS_URL no configurado.")
            return result

        try:
            with httpx.Client(timeout=self.timeout_seconds, headers=headers) as client:
                if self.rues_lookup_url:
                    rues_payload = self._get_json(client, self.rues_lookup_url, {"nit": clean_nit, "numero": clean_nit})
                    result.raw_response["rues"] = rues_payload
                    result.taxpayer_status = self._extract_first(
                        rues_payload,
                        "estado",
                        "status",
                        "estado_matricula",
                        "taxpayer_status",
                    )
                    result.tax_regime = self._extract_first(
                        rues_payload,
                        "regimen",
                        "responsabilidad_tributaria",
                        "tax_regime",
                    )
                    result.source = "rues_lookup"

                if self.dian_document_status_url and document and document.is_complete_for_lookup():
                    doc_params = {
                        "nit": document.company_nit,
                        "document_type": document.document_type,
                        "tipo": document.document_type,
                        "serie": document.series,
                        "numero": document.number,
                        "number": document.number,
                        "fecha": document.issue_date,
                        "issue_date": document.issue_date,
                        "total": document.total_amount,
                        "cufe": document.cufe,
                    }
                    doc_payload = self._get_json(client, self.dian_document_status_url, doc_params)
                    result.raw_response["dian_document"] = doc_payload
                    result.document_status = normalize_document_status(
                        self._extract_first(
                            doc_payload,
                            "estadoDocumento",
                            "estado_documento",
                            "document_status",
                            "status",
                            "estado",
                        )
                    )
                    result.source = "rues_and_dian_document"
        except Exception as exc:
            result.source = "unavailable"
            result.warnings.append(f"No se pudo consultar RUES/DIAN en tiempo real: {exc}")

        result.taxpayer_status = normalize_text(result.taxpayer_status)
        result.tax_regime = normalize_text(result.tax_regime)
        return result

    def _get_json(self, client: httpx.Client, url: str, params: dict) -> dict:
        formatted_url = url.format(**{key: value or "" for key, value in params.items()})
        if "{" in url and "}" in url:
            response = client.get(formatted_url)
        else:
            clean_params = {key: value for key, value in params.items() if value not in (None, "")}
            response = client.get(formatted_url, params=clean_params)
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else {"payload": payload}

    def _extract_first(self, payload: dict, *keys: str) -> object | None:
        for key in keys:
            if key in payload:
                return payload[key]
        for value in payload.values():
            if isinstance(value, dict):
                nested = self._extract_first(value, *keys)
                if nested is not None:
                    return nested
        return None
