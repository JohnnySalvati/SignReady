"""API de SignReady.

Dos pasos: `POST /jobs` recibe los PDFs, los procesa y contesta el detalle archivo por
archivo; `GET /jobs/{id}/zip` baja el resultado. El .zip vive en un directorio temporal y
se borra solo a la hora: no hay base de datos ni nada que guardar.
"""

from __future__ import annotations

import os
import re
import tempfile
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from signready.batch import run_batch

JOBS_DIR = Path(os.environ.get("SIGNREADY_JOBS_DIR", tempfile.gettempdir())) / "signready-jobs"
JOB_TTL_SECONDS = 60 * 60
MAX_FILES = 2000
JOB_ID = re.compile(r"^[0-9a-f]{32}$")

app = FastAPI(title="SignReady")


class FileResultOut(BaseModel):
    source: str
    ok: bool
    output: str | None
    message: str | None


class JobOut(BaseModel):
    id: str
    processed: int
    failed: int
    results: list[FileResultOut]


def purge_old_jobs() -> None:
    if not JOBS_DIR.exists():
        return
    limit = time.time() - JOB_TTL_SECONDS
    for item in JOBS_DIR.glob("*.zip"):
        try:
            if item.stat().st_mtime < limit:
                item.unlink()
        except FileNotFoundError:
            pass


@app.get("/health/")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/jobs", response_model=JobOut)
def create_job(
    files: list[UploadFile] = File(...),
    paths: list[str] | None = Form(None),
) -> JobOut:
    """`paths[i]` es la ruta relativa de `files[i]` (el `webkitRelativePath` del navegador).

    Es un `def` y no `async def` a propósito: pikepdf y pdfplumber son CPU puro, y así
    FastAPI lo corre en el threadpool sin trabar el loop.
    """
    if len(files) > MAX_FILES:
        raise HTTPException(413, f"Son demasiados archivos (máximo {MAX_FILES} por vez).")
    if paths is not None and len(paths) != len(files):
        raise HTTPException(422, "La cantidad de rutas no coincide con la de archivos.")

    purge_old_jobs()
    JOBS_DIR.mkdir(parents=True, exist_ok=True)

    names = paths or [f.filename or "archivo.pdf" for f in files]
    payload = [(name, upload.file.read()) for name, upload in zip(names, files)]

    job_id = uuid.uuid4().hex
    zip_path = JOBS_DIR / f"{job_id}.zip"
    with zip_path.open("wb") as fh:
        batch = run_batch(payload, fh)

    if not batch.results:
        zip_path.unlink(missing_ok=True)
        raise HTTPException(422, "No llegó ningún PDF.")

    return JobOut(
        id=job_id,
        processed=batch.processed,
        failed=batch.failed,
        results=[FileResultOut(**vars(r)) for r in batch.results],
    )


@app.get("/jobs/{job_id}/zip")
def download_job(job_id: str) -> FileResponse:
    zip_path = JOBS_DIR / f"{job_id}.zip"
    if not JOB_ID.match(job_id) or not zip_path.exists():
        raise HTTPException(404, "El resultado ya no está disponible. Volvé a procesar.")
    stamp = time.strftime("%Y%m%d-%H%M", time.localtime(zip_path.stat().st_mtime))
    return FileResponse(zip_path, media_type="application/zip", filename=f"signready-{stamp}.zip")
