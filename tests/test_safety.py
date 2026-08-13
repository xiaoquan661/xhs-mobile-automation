from xhs_mobile.domain import PageKind, RiskKind
from xhs_mobile.safety import SubmissionContext, evaluate_submission


def valid_context(**overrides) -> SubmissionContext:
    values = {
        "page": PageKind.COMMENT_COMPOSER,
        "risk": RiskKind.NONE,
        "expected_account": "ACC03",
        "observed_account": "ACC03",
        "expected_note_id": "note-1",
        "observed_note_id": "note-1",
        "prepared_fingerprint": "sha256:abc",
        "expected_fingerprint": "sha256:abc",
    }
    values.update(overrides)
    return SubmissionContext(**values)


def test_submission_requires_identity_target_and_content_gates() -> None:
    assert evaluate_submission(valid_context()).allowed is True
    decision = evaluate_submission(valid_context(observed_account="ACC02", expected_fingerprint="sha256:changed"))
    assert decision.allowed is False
    assert "account identity mismatch" in decision.reasons
    assert "prepared content fingerprint mismatch" in decision.reasons


def test_risk_state_always_blocks_submission() -> None:
    decision = evaluate_submission(valid_context(risk=RiskKind.VERIFICATION))
    assert decision.allowed is False
    assert decision.reasons[0] == "blocked risk state: verification"
