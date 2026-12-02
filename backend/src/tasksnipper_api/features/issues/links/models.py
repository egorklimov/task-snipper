from dataclasses import dataclass


@dataclass(frozen=True)
class IssueLinkCreate:
    source_issue_id: int
    target_issue_id: int
    link_type: str
    comment: str


class InvalidIssueLink(ValueError):
    """The requested relationship is invalid for the issues or project."""
