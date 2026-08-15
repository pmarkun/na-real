import io
import zipfile

import pytest

from app.services.tse import parse_candidates, safe_zip_members


def make_zip(name: str, content: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, content)
    return buffer.getvalue()


def test_parse_presidential_candidates() -> None:
    csv_data = (
        '"SG_UF";"DS_CARGO";"SQ_CANDIDATO";"NR_CANDIDATO";"NM_CANDIDATO";'
        '"NM_URNA_CANDIDATO";"SG_PARTIDO";"NM_PARTIDO";"DS_SITUACAO_CANDIDATURA"\n'
        '"BR";"PRESIDENTE";"123";"10";"NOME";"NOME URNA";"ABC";"PARTIDO";"CADASTRADO"\n'
        '"SP";"GOVERNADOR";"456";"11";"OUTRO";"OUTRO";"DEF";"PARTIDO 2";"CADASTRADO"\n'
    ).encode("latin-1")
    rows = parse_candidates(make_zip("consulta.csv", csv_data))
    assert [row["SQ_CANDIDATO"] for row in rows] == ["123"]


def test_zip_slip_is_rejected() -> None:
    with pytest.raises(ValueError, match="inseguro"):
        safe_zip_members(make_zip("../segredo.txt", b"x"))
