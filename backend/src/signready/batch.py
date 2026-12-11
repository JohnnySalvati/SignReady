"""Procesa un lote de PDFs y arma el .zip con `procesados/`, `errores/` y `errores.txt`.

Respeta la estructura de carpetas que subió el usuario, igual que el .exe hacía con las
subcarpetas de `para procesar`: lo que estaba en `para procesar/Lote 13/x.pdf` sale en
`procesados/Lote 13/CUIT_COD_PV_NRO.pdf`.
"""

from __future__ import annotations

import posixpath
import zipfile
from dataclasses import dataclass, field
from typing import BinaryIO

from signready.processing import process_pdf


@dataclass
class FileResult:
    source: str
    ok: bool
    output: str | None = None
    message: str | None = None


@dataclass
class BatchResult:
    results: list[FileResult] = field(default_factory=list)

    @property
    def processed(self) -> int:
        return sum(r.ok for r in self.results)

    @property
    def failed(self) -> int:
        return sum(not r.ok for r in self.results)


def clean_relative_path(raw: str) -> str:
    """Normaliza la ruta relativa que manda el navegador y la deja segura para el zip.

    El selector de carpetas manda `carpeta elegida/sub/x.pdf`: la primera parte se descarta,
    porque es la `para procesar` del .exe. Nada de `..` ni rutas absolutas.
    """
    parts = [p for p in raw.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    if len(parts) > 1:
        parts = parts[1:]
    return "/".join(parts) or "archivo.pdf"


def run_batch(files: list[tuple[str, bytes]], zip_target: BinaryIO) -> BatchResult:
    """`files` son pares (ruta relativa tal como llegó, contenido)."""
    batch = BatchResult()
    taken: dict[str, str] = {}
    log_lines: list[str] = []

    with zipfile.ZipFile(zip_target, "w", zipfile.ZIP_DEFLATED) as zf:
        for raw_path, data in files:
            rel = clean_relative_path(raw_path)
            folder = posixpath.dirname(rel)
            if not rel.lower().endswith(".pdf"):
                continue

            outcome = process_pdf(data)
            if outcome.ok and outcome.output_name:
                target = posixpath.join("procesados", folder, outcome.output_name)
                if target in taken:
                    message = f"Duplicado: da el mismo nombre que {taken[target]}"
                    batch.results.append(FileResult(rel, False, None, message))
                    log_lines.append(f"Error: {rel} {message}")
                    zf.writestr(posixpath.join("errores", rel), outcome.pdf or data)
                    continue
                taken[target] = rel
                zf.writestr(target, outcome.pdf or data)
                batch.results.append(FileResult(rel, True, target))
            else:
                batch.results.append(FileResult(rel, False, None, outcome.message))
                log_lines.append(f"Error: {rel} {outcome.message}")
                zf.writestr(posixpath.join("errores", rel), outcome.pdf or data)

        if log_lines:
            zf.writestr("errores.txt", "\r\n".join(log_lines) + "\r\n")

    return batch
