"""Case management and membership enforcement."""

from dataclasses import dataclass, field


@dataclass
class Case:
    case_id: str
    title: str
    created_by: str
    members: set[str] = field(default_factory=set)


class CaseStore:
    """In-memory case store with explicit membership checks."""

    def __init__(self) -> None:
        self._cases: dict[str, Case] = {}

    def create_case(self, case_id: str, title: str, created_by: str) -> Case:
        if case_id in self._cases:
            raise ValueError(f"case {case_id} already exists")
        case = Case(case_id=case_id, title=title, created_by=created_by, members={created_by})
        self._cases[case_id] = case
        return case

    def get_case(self, case_id: str) -> Case | None:
        return self._cases.get(case_id)

    def add_member(self, case_id: str, user_id: str) -> None:
        case = self._cases.get(case_id)
        if case is None:
            raise KeyError(case_id)
        case.members.add(user_id)

    def is_member(self, case_id: str, user_id: str) -> bool:
        case = self._cases.get(case_id)
        return case is not None and user_id in case.members

    def list_for_user(self, user_id: str) -> list[Case]:
        return [c for c in self._cases.values() if user_id in c.members]
