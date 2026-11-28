from app.db.database import init_db, create_connection
from app.services.proposals.models import CorrectiveProposal, ProposalStatus, ProposalType
from app.services.proposals.repository import ProposalRepository


def setup_database(tmp_path):
    db_path = str(tmp_path / "proposal_test.db")
    init_db(db_path)
    conn = create_connection(db_path)

    conn.execute(
        """
        INSERT INTO integrity_contracts (
            contract_id, experiment_name, description, version,
            lifecycle_state, project_id, environment_id, feature_name,
            payload_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "contract-1", "test", "test contract", 1,
            "draft", 1, "env-1", "feature-1",
            "{}", "2026-01-01", "2026-01-01",
        ),
    )

    conn.execute(
        """
        INSERT INTO investigation_reports (
            investigation_id, contract_id, contract_version,
            readiness, summary, report_json, started_at, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "investigation-1", "contract-1", 1,
            "review_required", "test report", "{}",
            "2026-01-01", "2026-01-01",
        ),
    )
    conn.commit()
    return conn


def make_proposal(finding_id="finding-1"):
    return CorrectiveProposal(
        investigation_id="investigation-1",
        contract_id="contract-1",
        finding_id=finding_id,
        check_name="feature_binding",
        proposal_type=ProposalType.CORRECTION,
        title="Test proposal",
        problem="Test problem",
        action="Test action",
        rationale="Test rationale",
        verification_plan=["Verify the binding"],
        risk="Advisory only",
        evidence_refs=["evidence-1"],
    )


def test_save_and_retrieve_by_id(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)
    proposal = make_proposal()

    saved = repo.save_many([proposal])
    assert len(saved) == 1
    assert saved[0].id == proposal.id

    retrieved = repo.get_by_id(proposal.id)
    assert retrieved is not None
    assert retrieved.finding_id == proposal.finding_id
    assert retrieved.evidence_refs == proposal.evidence_refs
    conn.close()


def test_save_many_is_idempotent(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)
    proposal = make_proposal()

    first = repo.save_many([proposal])
    second = repo.save_many([make_proposal()])

    assert len(first) == 1
    assert len(second) == 1
    assert first[0].id == second[0].id
    conn.close()


def test_list_by_investigation(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)

    repo.save_many([
        make_proposal("finding-1"),
        make_proposal("finding-2"),
    ])

    results = repo.list_by_investigation("investigation-1")
    assert len(results) == 2
    assert {item.finding_id for item in results} == {
        "finding-1", "finding-2"
    }
    conn.close()


def test_list_by_contract(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)

    repo.save_many([
        make_proposal("finding-1"),
        make_proposal("finding-2"),
    ])

    results = repo.list_by_contract("contract-1")
    assert len(results) == 2
    conn.close()


def test_empty_save_returns_empty_list(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)

    assert repo.save_many([]) == []
    conn.close()


def test_missing_proposal_returns_none(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)

    assert repo.get_by_id("missing") is None
    assert repo.get_by_investigation_and_finding(
        "investigation-1", "missing-finding"
    ) is None
    conn.close()


def test_valid_proposal_status_transitions(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)
    proposal = make_proposal()
    repo.save_many([proposal])

    accepted = repo.update_status(
        proposal.id, ProposalStatus.ACCEPTED
    )
    assert accepted is not None
    assert accepted.status == ProposalStatus.ACCEPTED

    resolved = repo.update_status(
        proposal.id, ProposalStatus.RESOLVED
    )
    assert resolved is not None
    assert resolved.status == ProposalStatus.RESOLVED

    stored = repo.get_by_id(proposal.id)
    assert stored is not None
    assert stored.status == ProposalStatus.RESOLVED
    conn.close()


def test_invalid_proposal_status_transition_is_rejected(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)
    proposal = make_proposal()
    repo.save_many([proposal])

    import pytest

    with pytest.raises(ValueError, match="Invalid proposal status transition"):
        repo.update_status(proposal.id, ProposalStatus.RESOLVED)

    stored = repo.get_by_id(proposal.id)
    assert stored is not None
    assert stored.status == ProposalStatus.PROPOSED
    conn.close()


def test_rejected_proposal_is_terminal(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)
    proposal = make_proposal()
    repo.save_many([proposal])

    repo.update_status(proposal.id, ProposalStatus.REJECTED)

    import pytest

    with pytest.raises(ValueError, match="Invalid proposal status transition"):
        repo.update_status(proposal.id, ProposalStatus.ACCEPTED)

    conn.close()


def test_update_status_for_missing_proposal_returns_none(tmp_path):
    conn = setup_database(tmp_path)
    repo = ProposalRepository(conn)

    assert repo.update_status(
        "missing", ProposalStatus.ACCEPTED
    ) is None
    conn.close()
