from __future__ import annotations

import csv
import hashlib
import io
import re
import shutil
import zipfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Candidate, Election, GovernmentPlan

CANDIDATES_URL = (
    "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_2026.zip"
)
PHOTOS_URL = (
    "https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/fotos/foto_cand2026_BR_div.zip"
)
PLANS_URL = (
    "https://cdn.tse.jus.br/estatistica/sead/odsele/proposta_governo/proposta_governo_2026_BR.zip"
)
MAX_DOWNLOAD_BYTES = 80 * 1024 * 1024


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def safe_zip_members(content: bytes) -> list[tuple[str, bytes]]:
    result: list[tuple[str, bytes]] = []
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if info.is_dir():
                continue
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Caminho inseguro no ZIP: {info.filename}")
            if info.file_size > MAX_DOWNLOAD_BYTES:
                raise ValueError(f"Arquivo grande demais no ZIP: {info.filename}")
            result.append((info.filename, archive.read(info)))
    return result


async def download(url: str, settings: Settings) -> bytes:
    timeout = httpx.Timeout(settings.request_timeout_seconds, connect=20.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        content = response.content
    if not content or len(content) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Download inválido para {url}")
    return content


def parse_candidates(content: bytes) -> list[dict[str, str]]:
    csv_files = [item for item in safe_zip_members(content) if item[0].lower().endswith(".csv")]
    if not csv_files:
        raise ValueError("ZIP de candidaturas não contém CSV")
    unique_rows: dict[str, dict[str, str]] = {}
    for _, raw in csv_files:
        text = raw.decode("latin-1")
        for row in csv.DictReader(io.StringIO(text), delimiter=";"):
            if row.get("SG_UF") == "BR" and row.get("DS_CARGO") == "PRESIDENTE":
                normalized = {key: value or "" for key, value in row.items()}
                unique_rows[normalized["SQ_CANDIDATO"]] = normalized
    if not unique_rows:
        raise ValueError("Nenhuma candidatura presidencial encontrada no CSV do TSE")
    return list(unique_rows.values())


def extract_media(
    members: list[tuple[str, bytes]], destination: Path, pattern: re.Pattern[str]
) -> dict[str, Path]:
    destination.mkdir(parents=True, exist_ok=True)
    mapped: dict[str, Path] = {}
    for name, content in members:
        match = pattern.search(Path(name).name)
        if not match:
            continue
        external_id = match.group(1)
        suffix = Path(name).suffix.lower()
        target = destination / f"{external_id}{suffix}"
        target.write_bytes(content)
        mapped[external_id] = target
    return mapped


async def sync_tse(session: Session, settings: Settings) -> dict[str, int]:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    candidates_zip, photos_zip, plans_zip = await __import__("asyncio").gather(
        download(CANDIDATES_URL, settings),
        download(PHOTOS_URL, settings),
        download(PLANS_URL, settings),
    )
    rows = parse_candidates(candidates_zip)
    photo_map = extract_media(
        safe_zip_members(photos_zip),
        settings.media_dir / "photos",
        re.compile(r"FBR(\d+)_div\.jpe?g$", re.IGNORECASE),
    )
    plan_members = [
        item for item in safe_zip_members(plans_zip) if Path(item[0]).name.lower() != "leiame.pdf"
    ]
    plan_map = extract_media(
        plan_members,
        settings.media_dir / "plans",
        re.compile(r"2026BR(\d+)_\d+\.pdf$", re.IGNORECASE),
    )

    election = session.scalar(select(Election).where(Election.year == settings.tse_election_year))
    if election is None:
        election = Election(year=settings.tse_election_year, scope=settings.tse_scope)
        session.add(election)
        session.flush()

    seen: set[str] = set()
    plans_created = 0
    for row in rows:
        external_id = row["SQ_CANDIDATO"]
        seen.add(external_id)
        candidate = session.scalar(select(Candidate).where(Candidate.external_id == external_id))
        if candidate is None:
            candidate = Candidate(
                election_id=election.id,
                external_id=external_id,
                ballot_number=row["NR_CANDIDATO"],
                full_name=row["NM_CANDIDATO"],
                ballot_name=row["NM_URNA_CANDIDATO"],
                party_abbr=row["SG_PARTIDO"],
                party_name=row["NM_PARTIDO"],
                registration_status=row["DS_SITUACAO_CANDIDATURA"],
            )
            session.add(candidate)
            session.flush()
        else:
            candidate.ballot_name = row["NM_URNA_CANDIDATO"]
            candidate.party_abbr = row["SG_PARTIDO"]
            candidate.party_name = row["NM_PARTIDO"]
            candidate.registration_status = row["DS_SITUACAO_CANDIDATURA"]
        candidate.active = True
        candidate.synced_at = datetime.now(UTC)
        if external_id in photo_map:
            candidate.photo_path = str(photo_map[external_id].relative_to(settings.data_dir))

        pdf_path = plan_map.get(external_id)
        if pdf_path is None:
            continue
        pdf_hash = sha256_bytes(pdf_path.read_bytes())
        existing = session.scalar(
            select(GovernmentPlan).where(
                GovernmentPlan.candidate_id == candidate.id,
                GovernmentPlan.sha256 == pdf_hash,
            )
        )
        if existing is None:
            current = list(
                session.scalars(
                    select(GovernmentPlan).where(GovernmentPlan.candidate_id == candidate.id)
                )
            )
            for old in current:
                old.current = False
            plan = GovernmentPlan(
                candidate_id=candidate.id,
                version=len(current) + 1,
                source_url=PLANS_URL,
                pdf_path=str(pdf_path.relative_to(settings.data_dir)),
                sha256=pdf_hash,
            )
            session.add(plan)
            plans_created += 1

    for candidate in session.scalars(select(Candidate).where(Candidate.election_id == election.id)):
        if candidate.external_id not in seen:
            candidate.active = False
    session.commit()
    return {"candidates": len(rows), "photos": len(photo_map), "plans_created": plans_created}


def copy_fixture(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
