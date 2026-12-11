from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def good_pdf() -> bytes:
    lote = "para procesar/2-FC-P-DIC 24-(20-12-24)(1fc AUDITADA X O.S.)"
    return (REPO / lote / "27302460936_011_00001_00000019.pdf").read_bytes()


@pytest.fixture
def incomplete_pdf() -> bytes:
    return (REPO / "errores/30716231107_0010_00043696.pdf").read_bytes()
