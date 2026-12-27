"""Orchestrator unit tests: transition table and state validation."""
import pytest

from dovia import orchestrator
from dovia.models import Project, Workflow


def test_invalid_transitions_raise(isolated_env):
    from dovia.db import init_engine, new_session
    from dovia.models import Base

    init_engine()
    s = new_session()
    Base.metadata.create_all(bind=s.get_bind())
    wf = Workflow(project_id="X", prompt="p", status="draft")
    s.add(Project(id="X", name="X", workspace_path="/tmp"))
    s.commit()
    s.add(wf)
    s.commit()
    with pytest.raises(orchestrator.TransitionError):
        orchestrator.transition(s, wf, "completed")
    s.close()


def test_terminal_states_have_no_transitions():
    for state in ("completed", "cancelled"):
        assert orchestrator.VALID_TRANSITIONS[state] == set()


def test_transition_table_declares_all_states():
    expected = {
        "draft", "validating", "planning", "awaiting_approval", "scheduled",
        "implementing", "implementation_review", "testing", "fixing",
        "paused", "blocked", "failed", "completed", "cancelled",
    }
    assert set(orchestrator.VALID_TRANSITIONS) == expected
