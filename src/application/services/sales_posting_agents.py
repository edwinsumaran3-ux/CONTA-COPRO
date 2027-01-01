from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from src.domain.models.inventory import Product
from src.infrastructure.repositories.inventory_repository import InventoryRepository

CENT = Decimal("0.01")
STOCK_CLASSES = {"MERCADERIA", "MATERIA_PRIMA", "HERRAMIENTAS", "INSUMOS", "CONSUMIBLE"}
ALLOWED_TAX_CATEGORIES = {"GRAVADO", "EXENTO", "EXCLUIDO", "NO_SUJETO"}


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TaxAssessment:
    base: Decimal
    amount: Decimal
    rate: Decimal
    category: str


@dataclass(frozen=True)
class SalesAccounts:
    revenue_code: str
    revenue_name: str
    inventory_code: str | None = None
    cogs_code: str | None = None
    tracks_inventory: bool = False


class SalesPucAgent:
    """Deterministic PUC resolver. Product catalog assignments take precedence."""

    def resolve(
        self,
        item: dict,
        product: Product | None,
        fallback_revenue_account: str,
    ) -> SalesAccounts:
        item_class = str(getattr(product, "item_class", "") or "").upper()
        tracks_inventory = bool(item.get("inventory_tracked")) or bool(product and item_class in STOCK_CLASSES)
        if product and item_class == "ACTIVO_FIJO":
            raise ValueError(
                f"{product.name} está configurado como activo fijo. Registra su venta desde el flujo de activos "
                "para reconocer depreciación acumulada y ganancia o pérdida en la disposición."
            )
        if tracks_inventory and product is None:
            raise ValueError(f"El código {item.get('product_code') or '(vacío)'} no existe en el catálogo activo.")
        if tracks_inventory and item_class not in STOCK_CLASSES:
            raise ValueError(f"El producto {product.sku} no es inventariable para una venta.")

        revenue_code = str(
            (getattr(product, "default_sales_account", None) if product else None)
            or item.get("account_code")
            or fallback_revenue_account
            or "4135"
        ).strip()
        if not revenue_code.isdigit() or not revenue_code.startswith("4"):
            raise ValueError(
                f"La cuenta de ingreso {revenue_code!r} no es una cuenta PUC de ingresos (clase 4). "
                "Corrige la cuenta de venta asignada al producto."
            )

        revenue_name = str(
            item.get("account_name")
            or (f"Ventas - {product.name}" if product else "Ingresos por ventas")
        )
        if not tracks_inventory:
            return SalesAccounts(revenue_code=revenue_code, revenue_name=revenue_name)

        inventory_code = str(getattr(product, "default_cost_account", None) or "1435").strip()
        cogs_code = str(getattr(product, "default_cogs_account", None) or "613505").strip()
        if not inventory_code.isdigit() or not inventory_code.startswith("1"):
            raise ValueError(f"La cuenta de inventario {inventory_code!r} debe pertenecer a la clase 1 del PUC.")
        if not cogs_code.isdigit() or cogs_code[0] not in {"6", "7"}:
            raise ValueError(f"La cuenta de costo de ventas {cogs_code!r} debe pertenecer a la clase 6 o 7 del PUC.")
        return SalesAccounts(
            revenue_code=revenue_code,
            revenue_name=revenue_name,
            inventory_code=inventory_code,
            cogs_code=cogs_code,
            tracks_inventory=True,
        )


class SalesTaxAgent:
    """Calcula IVA por línea y conserva la clasificación tributaria declarada."""

    def assess(self, item: dict) -> TaxAssessment:
        base = money(Decimal(str(item.get("line_subtotal", "0"))))
        if base < 0:
            raise ValueError("La base de una línea de venta no puede ser negativa.")
        category = str(item.get("tax_category") or ("GRAVADO" if item.get("taxable", True) else "EXCLUIDO")).upper()
        if category not in ALLOWED_TAX_CATEGORIES:
            raise ValueError(f"Clasificación tributaria no reconocida: {category}.")
        rate = Decimal(str(item.get("tax_rate", "19")))
        if rate < 0 or rate > 100:
            raise ValueError("La tarifa de IVA debe estar entre 0 y 100.")
        if category != "GRAVADO" and rate != 0:
            raise ValueError(f"La categoría {category} debe llevar tarifa de IVA 0.")
        amount = money(base * rate / Decimal("100")) if category == "GRAVADO" else Decimal("0.00")
        return TaxAssessment(base=base, amount=amount, rate=rate, category=category)


class SalesInventoryAgent:
    """Applies the sale exit to Kardex and weighted-average balance in the caller's transaction."""

    async def consume(
        self,
        repository: InventoryRepository,
        *,
        tenant_id: str,
        product: Product,
        warehouse_id: str | None,
        quantity: Decimal,
        invoice_id: str,
        line_number: int,
        cost_center: str | None,
        user_id: str | None,
    ) -> Decimal:
        if not warehouse_id:
            raise ValueError(f"Selecciona el almacén de salida para {product.name}.")
        try:
            warehouse_uuid = UUID(str(warehouse_id))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"El almacén seleccionado para {product.name} no es válido.") from exc
        if quantity <= 0:
            raise ValueError(f"La cantidad de {product.name} debe ser mayor que cero.")

        locked_product = await repository.lock_product_by_id(tenant_id, str(product.id))
        if locked_product is None or not locked_product.is_active:
            raise ValueError(f"El producto {product.sku} ya no está activo en el catálogo.")
        balance = await repository.get_balance_for_update(tenant_id, str(product.id), str(warehouse_uuid))
        available = Decimal(str(balance.balance_qty)) if balance else Decimal("0")
        if available < quantity:
            raise ValueError(
                f"Stock insuficiente para {product.sku} en el almacén seleccionado: "
                f"disponible {available}, solicitado {quantity}."
            )

        average_cost = Decimal(str(balance.balance_avg_cost)) if balance else Decimal("0")
        if average_cost <= 0:
            raise ValueError(
                f"{product.name} tiene stock sin costo promedio válido en ese almacén. "
                "Registra o corrige el costo de entrada antes de venderlo."
            )
        cost = money(quantity * average_cost)
        remaining = available - quantity
        await repository.create_movement(
            tenant_id=tenant_id,
            product_id=str(product.id),
            warehouse_id=str(warehouse_uuid),
            movement_type="EXIT",
            qty=quantity,
            unit_cost=average_cost,
            balance_qty=remaining,
            balance_avg_cost=average_cost,
            movement_reference=f"SALE:{invoice_id[:65]}:{line_number}",
            source_document=invoice_id,
            area=product.area,
            validated_by=user_id,
            notes=f"Salida automática por factura de venta; centro {cost_center or 'sin centro'}.",
        )
        await repository.upsert_balance(tenant_id, str(product.id), str(warehouse_uuid), remaining, average_cost)
        return cost
