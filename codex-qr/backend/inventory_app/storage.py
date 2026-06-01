import json
import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class DuplicateEquipmentError(ValueError):
    pass


class EquipmentNotFoundError(KeyError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JsonDocumentStore:
    def __init__(self, data_path: Path, backup_dir: Path, public_base_url: str) -> None:
        self.data_path = data_path
        self.backup_dir = backup_dir
        self.lock_path = data_path.with_suffix(data_path.suffix + ".lock")
        self.public_base_url = public_base_url.rstrip("/")
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        if not self.data_path.exists():
            self._atomic_write({"equipment": {}})

    @contextmanager
    def _file_lock(self) -> Iterator[None]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock_path.open("a+b") as lock_file:
            if os.name == "nt":
                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
            else:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _read(self) -> dict:
        try:
            with self.data_path.open("r", encoding="utf-8") as db_file:
                data = json.load(db_file)
        except FileNotFoundError:
            return {"equipment": {}}
        except json.JSONDecodeError as exc:
            raise RuntimeError("JSON database is corrupted") from exc

        if not isinstance(data, dict) or not isinstance(data.get("equipment"), dict):
            raise RuntimeError("JSON database has an invalid structure")
        return data

    def _backup_current(self) -> None:
        if not self.data_path.exists():
            return
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = self.backup_dir / f"equipment-{timestamp}.json"
        shutil.copy2(self.data_path, backup_path)

        backups = sorted(self.backup_dir.glob("equipment-*.json"), key=lambda p: p.stat().st_mtime)
        for old_backup in backups[:-25]:
            old_backup.unlink(missing_ok=True)

    def _atomic_write(self, data: dict) -> None:
        self.data_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{self.data_path.name}.", suffix=".tmp", dir=self.data_path.parent
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                json.dump(data, tmp_file, ensure_ascii=False, indent=2, sort_keys=True)
                tmp_file.write("\n")
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_name, self.data_path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    def create(self, equipment_id: str, fields: dict[str, str]) -> dict:
        with self._file_lock():
            data = self._read()
            equipment = data["equipment"]
            if equipment_id in equipment:
                raise DuplicateEquipmentError(equipment_id)
            now = utc_now()
            record = {
                "id": equipment_id,
                "created_at": now,
                "updated_at": now,
                "qr_url": f"{self.public_base_url}/{equipment_id}",
                "fields": fields,
            }
            equipment[equipment_id] = record
            self._backup_current()
            self._atomic_write(data)
            return record

    def get(self, equipment_id: str) -> dict:
        with self._file_lock():
            record = self._read()["equipment"].get(equipment_id)
            if record is None:
                raise EquipmentNotFoundError(equipment_id)
            return record

    def update(self, equipment_id: str, fields: dict[str, str]) -> dict:
        with self._file_lock():
            data = self._read()
            equipment = data["equipment"]
            if equipment_id not in equipment:
                raise EquipmentNotFoundError(equipment_id)
            record = equipment[equipment_id]
            record["fields"] = fields
            record["updated_at"] = utc_now()
            record["qr_url"] = f"{self.public_base_url}/{equipment_id}"
            self._backup_current()
            self._atomic_write(data)
            return record

    def delete(self, equipment_id: str) -> None:
        with self._file_lock():
            data = self._read()
            equipment = data["equipment"]
            if equipment_id not in equipment:
                raise EquipmentNotFoundError(equipment_id)
            del equipment[equipment_id]
            data["deleted_at"] = time.time()
            self._backup_current()
            self._atomic_write(data)

    def search(self, query: str, limit: int = 25) -> list[dict]:
        normalized = query.strip().upper()
        with self._file_lock():
            records = list(self._read()["equipment"].values())

        if not normalized:
            return sorted(records, key=lambda item: item["id"])[:limit]

        matches = [
            record
            for record in records
            if normalized in record["id"]
            or normalized in record.get("qr_url", "").upper()
            or any(normalized in str(value).upper() for value in record.get("fields", {}).values())
        ]
        return sorted(matches, key=lambda item: item["id"])[:limit]
