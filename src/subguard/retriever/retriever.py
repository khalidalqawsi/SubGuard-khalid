"""Direct lookup of each requirement's governing clauses in the requirement-to-clause map.

No similarity search: the map already names the clause(s) for every requirement
(FYP2 design change, report Section 3.1).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_CATALOG = Path(__file__).parents[3] / "data" / "requirement-clause-map.json"


@dataclass(frozen=True)
class RetrievedClause:
    """A governing clause looked up for one requirement."""

    clause_id: str
    source: str
    section_reference: str
    clause_text: str
    similarity: float
    requirement_codes: tuple[str, ...]



class Retriever:
    """Look up the mapped governing clauses for a requirement."""

    def __init__(self, catalog_path: str | Path = DEFAULT_CATALOG) -> None:
        self.catalog_path = Path(catalog_path)
        catalog: Any = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        if not isinstance(catalog, dict):
            raise ValueError("Clause catalog must contain a JSON object.")
        clauses = catalog.get("clauses")
        requirements = catalog.get("requirements")
        if not isinstance(clauses, list) or not isinstance(requirements, list):
            raise ValueError("Clause catalog must contain clauses and requirements lists.")

        self._clauses: dict[str, dict[str, Any]] = {}
        self._requirements: dict[str, dict[str, Any]] = {}
        for clause in clauses:
            if not isinstance(clause, dict) or not isinstance(clause.get("clause_id"), str):
                raise ValueError("Each clause must have a string clause_id.")
            if clause["clause_id"] in self._clauses:
                raise ValueError(f"Duplicate clause_id: {clause['clause_id']}")
            self._clauses[clause["clause_id"]] = clause
        for requirement in requirements:
            if (
                not isinstance(requirement, dict)
                or not isinstance(requirement.get("requirement_code"), str)
            ):
                raise ValueError("Each requirement must have a string requirement_code.")
            code = requirement["requirement_code"]
            if code in self._requirements:
                raise ValueError(f"Duplicate requirement_code: {code}")
            self._requirements[code] = requirement
            for clause_id in requirement.get("clause_ids", []):
                if clause_id not in self._clauses:
                    raise ValueError(
                        f"Requirement {code} references unknown clause {clause_id}."
                    )


    def retrieve_for_requirement(self, requirement_code: str) -> tuple[RetrievedClause, ...]:
        """Return the manually curated governing clauses for a checklist row."""
        try:
            requirement = self._requirements[requirement_code]
        except KeyError as error:
            raise KeyError(f"Unknown requirement code: {requirement_code}") from error
        return tuple(
            self._as_result(self._clauses[clause_id], similarity=1.0)
            for clause_id in requirement["clause_ids"]
        )

    @staticmethod
    def _as_result(
        clause: dict[str, Any], *, similarity: float
    ) -> RetrievedClause:
        return RetrievedClause(
            clause_id=clause["clause_id"],
            source=clause["source"],
            section_reference=clause["section_reference"],
            clause_text=clause["clause_text"],
            similarity=similarity,
            requirement_codes=tuple(clause.get("requirement_codes", ())),
        )
