from app.schemas.application_kit import OperationStatus
from app.services.library import LibraryStore, timestamp


class OperationConflict(ValueError):
    pass


def reserve_operation(
    library: LibraryStore,
    operation_type: str,
    operation_id: str | None,
    request_digest: str,
) -> OperationStatus | None:
    if not operation_id:
        return None
    with library.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM generation_operations WHERE operation_type = ? AND operation_id = ?",
            (operation_type, operation_id),
        ).fetchone()
        if row:
            if row["request_digest"] != request_digest:
                raise OperationConflict("同一操作标识对应了不同请求")
            return OperationStatus(
                operation_id=row["operation_id"],
                operation_type=row["operation_type"],
                state=row["state"],
                resource_id=row["resource_id"],
                created_at=row["created_at"],
            )
        db.execute(
            "INSERT INTO generation_operations (operation_type, operation_id, request_digest, "
            "resource_id, state, created_at) VALUES (?, ?, ?, NULL, 'running', ?)",
            (operation_type, operation_id, request_digest, timestamp()),
        )
    return None


class OperationStore:
    def __init__(self, library: LibraryStore):
        self.library = library

    def get(self, operation_id: str, operation_type: str | None = None) -> OperationStatus | None:
        query = "SELECT * FROM generation_operations WHERE operation_id = ?"
        params: list[str] = [operation_id]
        if operation_type:
            query += " AND operation_type = ?"
            params.append(operation_type)
        with self.library.connection() as db:
            rows = db.execute(query, params).fetchall()
        if len(rows) != 1:
            return None
        row = rows[0]
        return OperationStatus(
            operation_id=row["operation_id"],
            operation_type=row["operation_type"],
            state=row["state"],
            resource_id=row["resource_id"],
            created_at=row["created_at"],
        )
