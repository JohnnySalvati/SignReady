"""La lógica de SignReady, sin web ni disco: recibe los bytes de un PDF y devuelve el resultado.

Es la misma que tenía el .exe (`SignReady.py` en la raíz del repo): las mismas regex, en el
mismo orden, y la misma tabla de códigos. Lo único que cambia es que trabaja en memoria, así
que no hay carpeta `desencriptados` intermedia.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass

import pdfplumber
import pikepdf

# Código de comprobante de ARCA → el que usa el sistema de destino en el nombre del archivo.
# 6 = Factura B, 11 = Factura C, 15 = Recibo C. Cualquier otro código es un error.
CODE_TRANSLATION = {"6": "3", "11": "5", "15": "6"}


@dataclass(frozen=True)
class InvoiceFields:
    cuit: str | None
    code: str | None
    point_of_sale: str | None
    number: str | None

    @property
    def complete(self) -> bool:
        return all((self.cuit, self.code, self.point_of_sale, self.number))

    def filename(self) -> str:
        return f"{self.cuit}_{self.code}_{self.point_of_sale}_{self.number}.pdf"

    def describe(self) -> str:
        return (
            f"CUIT: {self.cuit} Cod: {self.code} "
            f"Punto de Venta: {self.point_of_sale} Nro Factura: {self.number}"
        )


@dataclass(frozen=True)
class Outcome:
    """Resultado de procesar un PDF. `pdf` es siempre el PDF ya desencriptado, si se pudo."""

    ok: bool
    output_name: str | None
    message: str | None
    fields: InvoiceFields | None
    pdf: bytes | None


class DecryptError(Exception):
    pass


def decrypt(data: bytes) -> bytes:
    """Abre el PDF (con la contraseña vacía, como las facturas de ARCA) y lo guarda sin cifrar."""
    try:
        with pikepdf.open(io.BytesIO(data)) as pdf:
            out = io.BytesIO()
            pdf.save(out)
            return out.getvalue()
    except pikepdf.PasswordError as exc:
        raise DecryptError("contraseña incorrecta o cifrado fuerte") from exc
    except Exception as exc:  # pikepdf levanta varias clases según qué esté roto
        raise DecryptError(str(exc)) from exc


def extract_text(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "".join(page.extract_text() or "" for page in pdf.pages)


def parse_fields(text: str) -> InvoiceFields:
    """Saca CUIT, código, punto de venta y número del texto de la factura."""
    code_match = re.search(r"COD\.?\s*0*(\d+)", text, re.IGNORECASE) or re.search(
        r"Codigo\s*nº\s*(\d+)", text, re.IGNORECASE
    )
    raw_code = code_match.group(1) if code_match else None
    code = CODE_TRANSLATION.get(raw_code) if raw_code else None

    cuit: str | None
    cuit_match = re.search(r"CUIT\:?\s*(\d{11})", text)
    if cuit_match:
        cuit = cuit_match.group(1)
    else:
        dashed = re.search(r":\s*(\d{2})-(\d{8})-(\d)", text)
        cuit = "".join(dashed.groups()) if dashed else None

    point_of_sale: str | None = None
    number: str | None = None
    pos_match = re.search(r"Punto de Venta:\s*(\d+)", text)
    if pos_match:
        number_match = re.search(r"Comp\. Nro:\s*(\d+)", text)
        point_of_sale = pos_match.group(1).lstrip("0")
        number = number_match.group(1).lstrip("0") if number_match else None
    else:
        combined = re.search(r"\D*0*(\d{5})\s*-\s*0*(\d{8})", text)
        if combined:
            point_of_sale = combined.group(1).lstrip("0")
            number = combined.group(2).lstrip("0")

    return InvoiceFields(cuit, code, point_of_sale or None, number or None)


def process_pdf(data: bytes) -> Outcome:
    try:
        decrypted = decrypt(data)
    except DecryptError as exc:
        return Outcome(False, None, f"No se pudo abrir: {exc}", None, None)

    try:
        fields = parse_fields(extract_text(decrypted))
    except Exception as exc:
        return Outcome(False, None, f"No se pudo leer el texto: {exc}", None, decrypted)

    if not fields.complete:
        return Outcome(False, None, f"Faltan datos. {fields.describe()}", fields, decrypted)
    return Outcome(True, fields.filename(), None, fields, decrypted)
