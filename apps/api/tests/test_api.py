from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Candidate, Commitment, Election, GovernmentPlan, Topic


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    with factory() as db:
        election = Election(id="election", year=2026)
        topic = Topic(id="topic", area="saude", slug="sus", label="Sistema Único de Saúde")
        db.add_all([election, topic])
        for index in range(1, 6):
            candidate = Candidate(
                id=f"candidate-{index}",
                election_id=election.id,
                external_id=f"external-{index}",
                ballot_number=str(index),
                full_name=f"Candidatura {index}",
                ballot_name=f"CANDIDATURA {index}",
                party_abbr=f"P{index}",
                party_name=f"Partido {index}",
                registration_status="apta",
            )
            plan = GovernmentPlan(
                id=f"plan-{index}",
                candidate_id=candidate.id,
                source_url=f"https://example.test/{index}.pdf",
                pdf_path=f"plans/{index}.pdf",
                sha256=str(index) * 64,
            )
            db.add_all([candidate, plan])
        db.flush()
        db.add_all([
            Commitment(
                id="approved",
                plan_id="plan-1",
                topic_id=topic.id,
                plain_language="Explicação pública aprovada.",
                faithful_summary="Resumo público aprovado.",
                source_excerpt="Trecho público aprovado.",
                source_page_start=2,
                source_page_end=2,
                specificity="detailed",
                citation_valid=True,
                editorial_state="approved",
            ),
            Commitment(
                id="draft",
                plan_id="plan-2",
                topic_id=topic.id,
                plain_language="Conteúdo que não pode ser público.",
                faithful_summary="Rascunho interno.",
                source_excerpt="Citação ainda inválida.",
                source_page_start=3,
                source_page_end=3,
                specificity="general_mention",
                citation_valid=False,
                editorial_state="draft",
            ),
            Commitment(
                id="approved-2",
                plan_id="plan-1",
                topic_id=topic.id,
                plain_language="Segunda proposta pública no mesmo tema.",
                faithful_summary="Segundo resumo público no mesmo tema.",
                source_excerpt="Segundo trecho público aprovado.",
                source_page_start=4,
                source_page_end=4,
                specificity="detailed",
                citation_valid=True,
                editorial_state="approved",
            ),
        ])
        db.commit()

    def override_db() -> Generator[Session, None, None]:
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_public_compare_hides_unapproved_content_and_keeps_missing_cell(client: TestClient) -> None:
    response = client.get(
        "/api/compare",
        params=[
            ("candidate_ids", "candidate-1"),
            ("candidate_ids", "candidate-2"),
            ("area", "saude"),
        ],
    )
    assert response.status_code == 200
    row = response.json()["rows"][0]
    assert set(row["cells"]) == {"candidate-1"}
    assert len(row["cells"]["candidate-1"]) == 2
    assert "Conteúdo que não pode ser público" not in response.text


def test_public_areas_include_culture_and_technology(client: TestClient) -> None:
    areas = {item["slug"]: item["label"] for item in client.get("/api/areas").json()}
    assert areas["cultura"] == "Cultura"
    assert areas["tecnologia"] == "Tecnologia"


@pytest.mark.parametrize("count", [1, 5])
def test_compare_requires_two_to_four_candidates(client: TestClient, count: int) -> None:
    params = [("candidate_ids", f"candidate-{index}") for index in range(1, count + 1)]
    response = client.get("/api/compare", params=params)
    assert response.status_code == 422


def test_editorial_requires_login_and_invalid_citation_cannot_be_approved(
    client: TestClient,
) -> None:
    assert client.get("/api/admin/commitments").status_code == 401
    assert client.post("/api/admin/login", json={"password": "admin-local"}).status_code == 200
    response = client.patch("/api/admin/commitments/draft", json={"decision": "approved"})
    assert response.status_code == 422
    assert response.json()["detail"] == "Citação inválida impede aprovação"
