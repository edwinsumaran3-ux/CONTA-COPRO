"""Servicio de nomina - Colombia.

Motor de liquidacion mensual conforme a la normativa colombiana:
  - Aportes a seguridad social (Ley 100 de 1993): pension 4% empleado /
    12% empleador, EPS 4% empleado / 8.5% empleador, ARL segun riesgo.
  - Parafiscales: CCF 4%, SENA 2%, ICBF 3% (exonerados salario < 10 SMMLV,
    Ley 1607 de 2012 art. 65).
  - Provisiones: cesantias 8.33%, intereses sobre cesantias 1%,
    primas de servicios 8.33%, vacaciones 4.17%.
  - Retencion en la fuente: procedimiento 1, tabla art. 383 del Estatuto
    Tributario expresada en UVT.
  - PILA: Planilla Integrada de Liquidacion de Aportes (PILA).
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.models.accounting import HrWorker, PayrollJournalEntry, PayrollJournalLine, PayrollProvision

NL = chr(10)  # salto de linea para archivos planos

try:
    from weasyprint import HTML  # type: ignore
except ImportError:
    HTML = None  # type: ignore


# Valores legales configurables (actualizar cada ano segun decreto)
SMMLV_2026 = Decimal("1623500")          # Salario minimo legal mensual vigente
AUXILIO_TRANSPORTE_2026 = Decimal("200000")  # Auxilio de transporte (salario <= 2 SMMLV)
UVT_2026 = Decimal("53506")              # Unidad de Valor Tributario


def _round(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def retencion_en_la_fuente(salario: Decimal, uvt: Decimal = UVT_2026) -> Decimal:
    """Retencion en la fuente por rentas de trabajo - Procedimiento 1
    (art. 383 Estatuto Tributario). Tabla en UVT:
      0-95: 0% | 95-150: 19% | 150-360: 28% | 360-640: 33% |
      640-945: 35% | 945-2300: 37% | >2300: 39%
    """
    base_uvt = (salario / uvt).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if base_uvt <= 95:
        impuesto_uvt = Decimal("0")
    elif base_uvt <= 150:
        impuesto_uvt = (base_uvt - 95) * Decimal("0.19")
    elif base_uvt <= 360:
        impuesto_uvt = (base_uvt - 150) * Decimal("0.28") + 10
    elif base_uvt <= 640:
        impuesto_uvt = (base_uvt - 360) * Decimal("0.33") + 69
    elif base_uvt <= 945:
        impuesto_uvt = (base_uvt - 640) * Decimal("0.35") + 162
    elif base_uvt <= 2300:
        impuesto_uvt = (base_uvt - 945) * Decimal("0.37") + 268
    else:
        impuesto_uvt = (base_uvt - 2300) * Decimal("0.39") + 868
    return _round(impuesto_uvt * uvt)


def fondo_solidaridad_pensional(salario: Decimal) -> Decimal:
    """Fondo de Solidaridad Pensional (FSP) - Ley 797 de 2003:
      1% entre 4 y 16 SMMLV | 2% entre 16 y 17 | 3% entre 17 y 18 |
      4% entre 18 y 19 | 5% entre 19 y 20 | 20% superior a 20 SMMLV.
    """
    smmlv = salario / SMMLV_2026
    if smmlv < 4:
        return Decimal("0.00")
    if smmlv <= 16:
        tasa = Decimal("0.01")
    elif smmlv <= 17:
        tasa = Decimal("0.02")
    elif smmlv <= 18:
        tasa = Decimal("0.03")
    elif smmlv <= 19:
        tasa = Decimal("0.04")
    elif smmlv <= 20:
        tasa = Decimal("0.05")
    else:
        tasa = Decimal("0.20")
    return _round(salario * tasa)


def tarifa_arl(nivel_riesgo: str) -> Decimal:
    """Tarifas ARL (Decreto 1072 de 2015, clases I a V)."""
    tarifas = {
        "I": Decimal("0.00522"),
        "II": Decimal("0.01044"),
        "III": Decimal("0.02336"),
        "IV": Decimal("0.04350"),
        "V": Decimal("0.06960"),
    }
    return tarifas.get((nivel_riesgo or "I").upper(), Decimal("0.00522"))


class PayrollMasterCalculator:
    """Calculos tributarios y de seguridad social de nomina colombiana."""

    def __init__(self, uvt: Decimal = UVT_2026):
        self.uvt = uvt

    def calcular_retencion_fuente(self, salario_mensual: Decimal) -> Decimal:
        return retencion_en_la_fuente(salario_mensual, self.uvt)

    def calcular_arl(self, salario_mensual: Decimal, nivel_riesgo: str = "I") -> Decimal:
        return _round(salario_mensual * tarifa_arl(nivel_riesgo))


class PayrollMasterEngine:
    """Motor de liquidacion y automatizacion contable de nomina - Colombia."""

    def __init__(self, tasas_pension: Optional[Dict[str, Decimal]] = None):
        self.calculator = PayrollMasterCalculator()
        # Aportes del sistema de seguridad social (Ley 100 de 1993)
        self.tasas_pension = tasas_pension or {
            "empleado": Decimal("0.04"),    # 4% aporte del trabajador
            "empleador": Decimal("0.12"),   # 12% aporte del empleador
        }

    def procesar_cierre_mensual(self, trabajador: Any) -> Dict[str, Any]:
        sueldo = Decimal(str(trabajador.sueldo_pactado))
        # Auxilio de transporte: solo si el salario es <= 2 SMMLV
        auxilio_transporte = AUXILIO_TRANSPORTE_2026 if sueldo <= (SMMLV_2026 * 2) else Decimal("0")
        total_devengado = sueldo + auxilio_transporte

        # Base de aportes: salario (sin auxilio de transporte)
        base_aportes = sueldo

        # ── Descuentos del empleado ──────────────────────────────────
        pension_empleado = _round(base_aportes * self.tasas_pension["empleado"])
        eps_empleado = _round(base_aportes * Decimal("0.04"))
        fsp = fondo_solidaridad_pensional(base_aportes)
        retefuente = self.calculator.calcular_retencion_fuente(sueldo)
        total_deducciones = pension_empleado + eps_empleado + fsp + retefuente
        neto_pagar = total_devengado - total_deducciones

        # ── Aportes del empleador (no descuentan al empleado) ────────
        pension_empleador = _round(base_aportes * self.tasas_pension["empleador"])
        eps_empleador = _round(base_aportes * Decimal("0.085"))
        nivel_riesgo = getattr(trabajador, "nivel_riesgo_arl", "I") or "I"
        arl = self.calculator.calcular_arl(base_aportes, nivel_riesgo)

        # Exoneracion parafiscales (Ley 1607 de 2012 art. 65):
        # salario < 10 SMMLV exime SENA, ICBF y EPS del empleador.
        exonerado = sueldo < (SMMLV_2026 * 10)
        ccf = _round(base_aportes * Decimal("0.04"))
        sena = Decimal("0") if exonerado else _round(base_aportes * Decimal("0.02"))
        icbf = Decimal("0") if exonerado else _round(base_aportes * Decimal("0.03"))
        eps_empleador_final = Decimal("0") if exonerado else eps_empleador
        total_aportes_empleador = pension_empleador + eps_empleador_final + arl + ccf + sena + icbf

        # ── Provisiones de prestaciones sociales ─────────────────────
        provisiones = {
            "cesantias": _round(sueldo * Decimal("0.0833")),            # 8.33% mensual
            "intereses_cesantias": _round(sueldo * Decimal("0.01")),   # 1% mensual
            "prima_servicios": _round(sueldo * Decimal("0.0833")),     # 8.33% mensual
            "vacaciones": _round(sueldo * Decimal("0.0417")),          # 4.17% mensual
        }
        total_provisiones = sum(provisiones.values())
        costo_total_empleador = total_devengado + total_aportes_empleador + total_provisiones

        asiento = self._construir_asiento(
            trabajador,
            sueldo,
            auxilio_transporte,
            pension_empleado,
            eps_empleado,
            fsp,
            retefuente,
            neto_pagar,
            pension_empleador,
            eps_empleador_final,
            arl,
            ccf,
            sena,
            icbf,
        )

        return {
            "boleta": {
                "sueldo_basico": sueldo,
                "auxilio_transporte": auxilio_transporte,
                "total_devengado": total_devengado,
                "pension_empleado": pension_empleado,
                "eps_empleado": eps_empleado,
                "fondo_solidaridad": fsp,
                "retefuente": retefuente,
                "total_deducciones": total_deducciones,
                "neto": neto_pagar,
                "aportes_empleador": {
                    "pension": pension_empleador,
                    "eps": eps_empleador_final,
                    "arl": arl,
                    "ccf": ccf,
                    "sena": sena,
                    "icbf": icbf,
                    "total": total_aportes_empleador,
                },
                "provisiones": provisiones,
                "costo_total_empleador": costo_total_empleador,
            },
            "provisiones": provisiones,
            "asiento": asiento,
        }

    def _construir_asiento(
        self,
        trabajador: Any,
        sueldo: Decimal,
        auxilio_transporte: Decimal,
        pension_empleado: Decimal,
        eps_empleado: Decimal,
        fsp: Decimal,
        retefuente: Decimal,
        neto: Decimal,
        pension_empleador: Decimal,
        eps_empleador: Decimal,
        arl: Decimal,
        ccf: Decimal,
        sena: Decimal,
        icbf: Decimal,
    ) -> Dict[str, Any]:
        """Asiento de nomina con cuentas PUC (Decreto 2650):
          510506 Sueldos | 510527 Auxilio de transporte
          510568 Aportes EPS empleador | 510569 Aportes pension empleador
          510570 ARL | 510572 ICBF/SENA/CCF
          237005 EPS por pagar | 237006 Pension por pagar
          236520 ARL por pagar | 236530 CCF | 236535 ICBF | 236540 SENA
          236705 Retencion en la fuente por pagar
          250505 Salarios por pagar
        """
        items = [
            {"cuenta": "510506", "desc": "Sueldos", "monto": sueldo, "tipo": "D"},
        ]
        if auxilio_transporte > 0:
            items.append({"cuenta": "510527", "desc": "Auxilio de transporte", "monto": auxilio_transporte, "tipo": "D"})
        if pension_empleador > 0:
            items.append({"cuenta": "510569", "desc": "Aportes a fondos de pensiones (empleador)", "monto": pension_empleador, "tipo": "D"})
        if eps_empleador > 0:
            items.append({"cuenta": "510568", "desc": "Aportes a EPS (empleador)", "monto": eps_empleador, "tipo": "D"})
        if arl > 0:
            items.append({"cuenta": "510570", "desc": "Aportes a ARL", "monto": arl, "tipo": "D"})
        if ccf > 0:
            items.append({"cuenta": "510572", "desc": "Aportes CCF", "monto": ccf, "tipo": "D"})
        if sena > 0:
            items.append({"cuenta": "510572", "desc": "Aportes SENA", "monto": sena, "tipo": "D"})
        if icbf > 0:
            items.append({"cuenta": "510572", "desc": "Aportes ICBF", "monto": icbf, "tipo": "D"})

        # Pasivos: descuentos del empleado + aportes del empleador
        if pension_empleado > 0:
            items.append({"cuenta": "237006", "desc": "Pension del empleado por pagar", "monto": pension_empleado, "tipo": "H"})
        if eps_empleado > 0:
            items.append({"cuenta": "237005", "desc": "EPS del empleado por pagar", "monto": eps_empleado, "tipo": "H"})
        if fsp > 0:
            items.append({"cuenta": "237006", "desc": "Fondo de solidaridad pensional por pagar", "monto": fsp, "tipo": "H"})
        if retefuente > 0:
            items.append({"cuenta": "236705", "desc": "Retencion en la fuente por pagar", "monto": retefuente, "tipo": "H"})
        if pension_empleador > 0:
            items.append({"cuenta": "237006", "desc": "Pension del empleador por pagar", "monto": pension_empleador, "tipo": "H"})
        if eps_empleador > 0:
            items.append({"cuenta": "237005", "desc": "EPS del empleador por pagar", "monto": eps_empleador, "tipo": "H"})
        if arl > 0:
            items.append({"cuenta": "236520", "desc": "ARL por pagar", "monto": arl, "tipo": "H"})
        if ccf > 0:
            items.append({"cuenta": "236530", "desc": "CCF por pagar", "monto": ccf, "tipo": "H"})
        if sena > 0:
            items.append({"cuenta": "236540", "desc": "SENA por pagar", "monto": sena, "tipo": "H"})
        if icbf > 0:
            items.append({"cuenta": "236535", "desc": "ICBF por pagar", "monto": icbf, "tipo": "H"})
        items.append({"cuenta": "250505", "desc": "Salarios por pagar", "monto": neto, "tipo": "H"})

        return {
            "glosa": f"Liquidacion de nomina - {trabajador.documento_identidad} - {datetime.now().strftime('%m/%Y')}",
            "items": items,
        }


class DocumentService:
    @staticmethod
    def generar_boleta_pdf(data: Dict[str, Any]) -> str:
        filename = f"desprendible_{data['documento_identidad']}_{data.get('periodo', datetime.now().strftime('%Y-%m'))}.pdf"
        if HTML is not None:
            html_content = f"""
            <html>
            <style>
                body {{ font-family: Helvetica, Arial, sans-serif; font-size: 12px; }}
                .header {{ text-align: center; background: #1a365d; color: white; padding: 12px; }}
                .section {{ margin-top: 16px; }}
                .table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
                .table th, .table td {{ border: 1px solid #333; padding: 8px; }}
                .total-row {{ background: #edf2f7; font-weight: bold; }}
            </style>
            <body>
                <div class="header"><h1>DESPRENDIBLE DE NOMINA</h1></div>
                <div class="section">
                    <p><b>Trabajador:</b> {data['nombres']} | <b>CEDULA:</b> {data['documento_identidad']}</p>
                    <p><b>Periodo:</b> {data.get('periodo', datetime.now().strftime('%B %Y'))}</p>
                </div>
                <table class="table">
                    <thead>
                        <tr><th>Concepto</th><th>Devengado</th><th>Deduccion</th></tr>
                    </thead>
                    <tbody>
                        <tr><td>Sueldo basico</td><td>$ {data['sueldo_basico']:.2f}</td><td>-</td></tr>
                        <tr><td>Auxilio de transporte</td><td>$ {data['auxilio_transporte']:.2f}</td><td>-</td></tr>
                        <tr><td>Aporte a pension (4%)</td><td>-</td><td>$ {data['pension_empleado']:.2f}</td></tr>
                        <tr><td>Aporte a EPS (4%)</td><td>-</td><td>$ {data['eps_empleado']:.2f}</td></tr>
                        <tr><td>Fondo de solidaridad pensional</td><td>-</td><td>$ {data['fondo_solidaridad']:.2f}</td></tr>
                        <tr><td>Retencion en la fuente</td><td>-</td><td>$ {data['retefuente']:.2f}</td></tr>
                        <tr class="total-row"><td>NETO A PAGAR</td><td colspan="2" style="text-align:right;">$ {data['neto']:.2f}</td></tr>
                    </tbody>
                </table>
            </body>
            </html>
            """
            HTML(string=html_content).write_pdf(filename)
            return filename

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        import os

        filepath = os.path.join("temp", filename)
        os.makedirs("temp", exist_ok=True)
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        elements = [Paragraph("DESPRENDIBLE DE NOMINA", styles["Title"]), Spacer(1, 12)]
        data_rows = [
            ["Empresa:", "CONTA PRO ENTERPRISE"],
            ["Trabajador:", f"{data['nombres']} {data['apellidos']}"],
            ["CEDULA:", data["documento_identidad"]],
            ["Periodo:", data.get("periodo", datetime.now().strftime("%Y-%m"))],
        ]
        table = Table(data_rows)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.extend([table, Spacer(1, 12)])
        payment_data = [
            ["Concepto", "Devengado", "Deduccion"],
            ["Sueldo basico", f"$ {data['sueldo_basico']:.2f}", ""],
            ["Auxilio de transporte", f"$ {data['auxilio_transporte']:.2f}", ""],
            ["Aporte a pension (4%)", "", f"$ {data['pension_empleado']:.2f}"],
            ["Aporte a EPS (4%)", "", f"$ {data['eps_empleado']:.2f}"],
            ["Fondo de solidaridad pensional", "", f"$ {data['fondo_solidaridad']:.2f}"],
            ["Retencion en la fuente", "", f"$ {data['retefuente']:.2f}"],
            ["NETO A PAGAR", f"$ {data['neto']:.2f}", ""],
        ]
        payment_table = Table(payment_data)
        payment_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ]))
        elements.append(payment_table)
        doc.build(elements)
        return filepath


class PayrollService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.engine = PayrollMasterEngine()

    async def calcular_neto_y_provisiones(self, worker_id: str):
        worker = await self.db.get(HrWorker, worker_id)
        if not worker:
            raise ValueError("Trabajador no encontrado.")

        resultado = self.engine.procesar_cierre_mensual(worker)
        await self._persistir_asiento(worker, resultado["asiento"])
        await self._persistir_provisiones(worker, resultado["provisiones"])
        await self.db.commit()

        return {
            "status": "success",
            "neto": resultado["boleta"]["neto"],
            "detalles": resultado["boleta"],
        }

    async def generar_boleta_pago(self, worker_id: str, periodo: str = None):
        if periodo is None:
            periodo = datetime.now().strftime("%Y-%m")

        worker = await self.db.get(HrWorker, worker_id)
        if not worker:
            raise ValueError("Trabajador no encontrado.")

        resultado = self.engine.procesar_cierre_mensual(worker)
        boleta_data = {
            **resultado["boleta"],
            "nombres": worker.nombres,
            "apellidos": worker.apellidos,
            "documento_identidad": worker.documento_identidad,
            "periodo": periodo,
        }
        filepath = DocumentService.generar_boleta_pdf(boleta_data)
        worker.ruta_cv_pdf = filepath
        await self.db.commit()
        return {"status": "success", "boleta_path": filepath}

    async def ejecutar_flujo_contratacion_y_pago(self, worker_id: str, periodo: str | None = None):
        if periodo is None:
            periodo = datetime.now().strftime("%Y-%m")

        worker = await self.db.get(HrWorker, worker_id)
        if not worker:
            raise ValueError("Trabajador no encontrado.")

        resultado = self.engine.procesar_cierre_mensual(worker)
        if not self._validar_partida_doble(resultado["asiento"]):
            raise Exception("Alerta de Auditoria: El asiento contable esta descuadrado.")

        await self._persistir_asiento(worker, resultado["asiento"])
        await self._persistir_provisiones(worker, resultado["provisiones"], periodo)

        boleta_data = {
            **resultado["boleta"],
            "nombres": worker.nombres,
            "apellidos": worker.apellidos,
            "documento_identidad": worker.documento_identidad,
            "periodo": periodo,
        }
        filepath = DocumentService.generar_boleta_pdf(boleta_data)
        worker.ruta_cv_pdf = filepath
        await self.db.commit()

        return {
            "status": "success",
            "message": "Proceso completado: Contabilidad asentada y desprendible generado.",
            "boleta_path": filepath,
        }

    async def cerrar_planilla_mes(self, periodo: str):
        from sqlalchemy import update

        stmt = update(PayrollProvision).where(
            PayrollProvision.periodo_mes == periodo,
            PayrollProvision.estado_pago == "PENDIENTE",
        ).values(estado_pago="PAGADO")

        result = await self.db.execute(stmt)
        await self.db.commit()
        return {"status": "success", "provisiones_actualizadas": result.rowcount}

    async def generar_archivo_bancario(self, periodo: str):
        """Archivo plano para pagos de nomina via ACH bancario colombiano."""
        from sqlalchemy import select

        stmt = select(HrWorker).where(HrWorker.estado_laboral == "ACTIVO")
        result = await self.db.execute(stmt)
        workers = result.scalars().all()

        filename = f"ach_nomina_{periodo}.txt"
        filepath = os.path.join("temp", filename)
        os.makedirs("temp", exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("HEADER|ACH|CONTA_PRO|" + datetime.now().strftime("%Y-%m-%d") + NL)
            for worker in workers:
                if worker.cuenta_bancaria:
                    sueldo = Decimal(str(worker.sueldo_pactado))
                    pension = _round(sueldo * Decimal("0.04"))
                    eps = _round(sueldo * Decimal("0.04"))
                    neto = sueldo - pension - eps
                    line = f"DETAIL|{worker.documento_identidad}|{worker.cuenta_bancaria}|{neto}|{worker.nombres} {worker.apellidos}{NL}"
                    f.write(line)
            f.write("TRAILER|TOTAL_REGISTROS{NL}")

        return {"status": "success", "archivo_path": filepath}

    async def generar_archivo_pila(self, periodo: str):
        """Genera el archivo plano de la PILA (Planilla Integrada de
        Liquidacion de Aportes) para su carga en el operador de PILA."""
        from sqlalchemy import select

        filename = f"pila_{periodo}.txt"
        filepath = os.path.join("temp", filename)
        os.makedirs("temp", exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("1|CONTA_PRO|NIT_EMPRESA|" + periodo.replace("-", "") + NL)
            stmt = select(HrWorker).where(HrWorker.estado_laboral == "ACTIVO")
            result = await self.db.execute(stmt)
            workers = result.scalars().all()
            for worker in workers:
                tipo_doc = "CC"  # Cedula de ciudadania
                sueldo = Decimal(str(worker.sueldo_pactado))
                pension_empleado = _round(sueldo * Decimal("0.04"))
                pension_empleador = _round(sueldo * Decimal("0.12"))
                eps_empleado = _round(sueldo * Decimal("0.04"))
                eps_empleador = _round(sueldo * Decimal("0.085"))
                arl = self.engine.calculator.calcular_arl(sueldo, getattr(worker, "nivel_riesgo_arl", "I") or "I")
                line = (
                    f"2|{tipo_doc}|{worker.documento_identidad}|{worker.apellidos}|{worker.nombres}"
                    f"|{sueldo}|{pension_empleado}|{pension_empleador}|{eps_empleado}|{eps_empleador}|{arl}{NL}"
                )
                f.write(line)

        return {"status": "success", "pila_path": filepath}

    async def _persistir_asiento(self, worker: HrWorker, asiento: Dict[str, Any]):
        total_debe = sum(item["monto"] for item in asiento["items"] if item["tipo"] == "D")
        total_haber = sum(item["monto"] for item in asiento["items"] if item["tipo"] == "H")

        entry = PayrollJournalEntry(
            fecha_asiento=datetime.now().date(),
            glosa=asiento["glosa"],
            total_debe=total_debe,
            total_haber=total_haber,
            tipo_asiento="NOMINA",
            tenant_id=worker.tenant_id,
        )
        self.db.add(entry)
        await self.db.flush()

        lineas = [
            PayrollJournalLine(
                asiento_id=entry.id,
                cuenta_contable=item["cuenta"],
                denominacion=item.get("desc"),
                monto=item["monto"],
                tipo_movimiento=item["tipo"],
                tenant_id=worker.tenant_id,
                company_id=worker.company_id,
            )
            for item in asiento["items"]
        ]
        self.db.add_all(lineas)

    async def _persistir_provisiones(self, worker: HrWorker, provisiones: Dict[str, Decimal], periodo: str | None = None):
        if periodo is None:
            periodo = datetime.now().strftime("%Y-%m")
        provision = PayrollProvision(
            trabajador_id=worker.id,
            periodo_mes=periodo,
            monto_cesantias=provisiones["cesantias"],
            monto_prima_servicios=provisiones["prima_servicios"],
            monto_vacaciones=provisiones["vacaciones"],
            tenant_id=worker.tenant_id,
            company_id=worker.company_id,
        )
        self.db.add(provision)

    def _validar_partida_doble(self, asiento: Dict[str, Any]) -> bool:
        total_debe = sum(item["monto"] for item in asiento["items"] if item["tipo"] == "D")
        total_haber = sum(item["monto"] for item in asiento["items"] if item["tipo"] == "H")
        return abs(total_debe - total_haber) <= Decimal("0.01")


import os  # noqa: E402  (usado por generar_archivo_bancario / generar_archivo_pila)