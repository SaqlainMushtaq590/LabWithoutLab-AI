"""Preserve the Streamlit interface and use the same workflow as the demo."""
from core.bridge import check_activity
from core.workflow import run_workflow

__all__ = ["check_activity", "plan_class"]


def plan_class(request, previous="", live=False):
    return run_workflow(request, previous, live=live)
