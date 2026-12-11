import io
import zipfile

from signready.batch import clean_relative_path, run_batch
from signready.processing import parse_fields, process_pdf


def test_renames_a_good_invoice(good_pdf: bytes) -> None:
    outcome = process_pdf(good_pdf)
    assert outcome.ok
    assert outcome.output_name == "27302460936_5_1_19.pdf"
    assert outcome.pdf and outcome.pdf.startswith(b"%PDF")


def test_incomplete_invoice_is_an_error(incomplete_pdf: bytes) -> None:
    outcome = process_pdf(incomplete_pdf)
    assert not outcome.ok
    assert "Punto de Venta: None" in (outcome.message or "")


def test_garbage_is_an_error() -> None:
    outcome = process_pdf(b"no es un pdf")
    assert not outcome.ok
    assert outcome.message and outcome.message.startswith("No se pudo abrir")


def test_parse_fields_variants() -> None:
    text = "COD. 011 CUIT: 20123456789 Punto de Venta: 00003 Comp. Nro: 00000045"
    f = parse_fields(text)
    assert (f.cuit, f.code, f.point_of_sale, f.number) == ("20123456789", "5", "3", "45")

    dashed = "Codigo nº 6 CUIT: 30-71623110-7 Nro 00012 - 00000099"
    f = parse_fields(dashed)
    assert (f.cuit, f.code, f.point_of_sale, f.number) == ("30716231107", "3", "12", "99")

    assert parse_fields("COD. 001 CUIT: 20123456789").code is None


def test_clean_relative_path() -> None:
    assert clean_relative_path("para procesar/Lote 1/a.pdf") == "Lote 1/a.pdf"
    assert clean_relative_path("a.pdf") == "a.pdf"
    assert clean_relative_path("x/../../etc/a.pdf") == "etc/a.pdf"
    assert clean_relative_path("C:\\x\\a.pdf") == "x/a.pdf"


def test_batch_zip_layout(good_pdf: bytes, incomplete_pdf: bytes) -> None:
    buf = io.BytesIO()
    batch = run_batch(
        [
            ("para procesar/Lote 1/a.pdf", good_pdf),
            ("para procesar/Lote 1/copia.pdf", good_pdf),
            ("para procesar/b.pdf", incomplete_pdf),
            ("para procesar/notas.txt", b"ignorar"),
        ],
        buf,
    )
    assert (batch.processed, batch.failed) == (1, 2)
    names = set(zipfile.ZipFile(buf).namelist())
    assert names == {
        "procesados/Lote 1/27302460936_5_1_19.pdf",
        "errores/Lote 1/copia.pdf",
        "errores/b.pdf",
        "errores.txt",
    }
