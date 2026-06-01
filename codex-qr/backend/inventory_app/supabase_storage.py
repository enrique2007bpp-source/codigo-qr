from typing import Any

from supabase import create_client

from .storage import DuplicateEquipmentError, EquipmentNotFoundError, utc_now


def _is_duplicate_error(error: Exception) -> bool:
    message = str(error).lower()
    return "23505" in message or "duplicate key" in message or "already exists" in message


class SupabaseDocumentStore:
    def __init__(self, url: str, service_role_key: str, table_name: str, public_base_url: str) -> None:
        if not url or not service_role_key:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required")
        self.client = create_client(url, service_role_key)
        self.table_name = table_name
        self.public_base_url = public_base_url.rstrip("/")

    def _table(self):
        return self.client.table(self.table_name)

    @staticmethod
    def _record(row: dict[str, Any]) -> dict:
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "qr_url": row["qr_url"],
            "fields": row.get("fields") or {},
        }

    def create(self, equipment_id: str, fields: dict[str, str]) -> dict:
        try:
            self.get(equipment_id)
        except EquipmentNotFoundError:
            pass
        else:
            raise DuplicateEquipmentError(equipment_id)

        now = utc_now()
        row = {
            "id": equipment_id,
            "created_at": now,
            "updated_at": now,
            "qr_url": f"{self.public_base_url}/{equipment_id}",
            "fields": fields,
        }
        try:
            response = self._table().insert(row).execute()
        except Exception as exc:
            if _is_duplicate_error(exc):
                raise DuplicateEquipmentError(equipment_id) from exc
            raise
        if not response.data:
            raise RuntimeError("Supabase insert returned no data")
        return self._record(response.data[0])

    def get(self, equipment_id: str) -> dict:
        response = (
            self._table()
            .select("id,created_at,updated_at,qr_url,fields")
            .eq("id", equipment_id)
            .limit(1)
            .execute()
        )
        if not response.data:
            raise EquipmentNotFoundError(equipment_id)
        return self._record(response.data[0])

    def update(self, equipment_id: str, fields: dict[str, str]) -> dict:
        self.get(equipment_id)
        row = {
            "updated_at": utc_now(),
            "qr_url": f"{self.public_base_url}/{equipment_id}",
            "fields": fields,
        }
        response = (
            self._table()
            .update(row)
            .eq("id", equipment_id)
            .execute()
        )
        if not response.data:
            raise EquipmentNotFoundError(equipment_id)
        return self._record(response.data[0])

    def delete(self, equipment_id: str) -> None:
        self.get(equipment_id)
        self._table().delete().eq("id", equipment_id).execute()

    def search(self, query: str, limit: int = 25) -> list[dict]:
        normalized = query.strip().upper()
        response = (
            self._table()
            .select("id,created_at,updated_at,qr_url,fields")
            .order("id")
            .limit(1000)
            .execute()
        )
        records = [self._record(row) for row in response.data or []]
        if not normalized:
            return records[:limit]

        matches = [
            record
            for record in records
            if normalized in record["id"].upper()
            or normalized in record.get("qr_url", "").upper()
            or any(normalized in str(value).upper() for value in record.get("fields", {}).values())
        ]
        return matches[:limit]
