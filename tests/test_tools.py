from support_agent import tools


def test_unknown_version_reports_absence_rather_than_inventing_one():
    outcome = tools.get_version_info("9.9.9")
    assert outcome.text.startswith("NO_RESULTS:")
    assert "9.9.9" in outcome.text


def test_known_version_is_answered_from_the_release_file():
    outcome = tools.get_version_info("latest")
    assert "latest stable Caddy release is v" in outcome.text


def test_escalate_is_always_available_and_always_succeeds():
    outcome = tools.escalate_to_human("needs a human")
    assert outcome.escalated
    assert "needs a human" in outcome.text
