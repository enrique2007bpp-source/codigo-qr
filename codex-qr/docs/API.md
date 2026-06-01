# API Documentation

Responses use `{"data": ...}` for success and `{"error": {"code": "...", "message": "..."}}` for failures.

| Method | Path | Auth | CSRF | Status |
| --- | --- | --- | --- | --- |
| `POST` | `/api/login` | No | No | `200`, `401`, `429` |
| `POST` | `/api/logout` | Yes | Yes | `200` |
| `GET` | `/api/session` | No | No | `200` |
| `GET` | `/api/equipment?q=<query>&limit=25` | Yes | No | `200`, `401`, `429` |
| `GET` | `/api/equipment/<id>` | Yes | No | `200`, `401`, `404`, `429` |
| `POST` | `/api/equipment` | Yes | Yes | `201`, `409`, `422` |
| `PUT` | `/api/equipment/<id>` | Yes | Yes | `200`, `404`, `422` |
| `DELETE` | `/api/equipment/<id>` | Yes | Yes | `204`, `404` |
| `GET` | `/api/equipment/<id>/qr?download=1` | Yes | No | `200`, `404` |

Create body:

```json
{
  "id": "P108",
  "fields": {
    "RAM": "16GB DDR5",
    "CPU": "Intel i5-12400"
  }
}
```

Update body:

```json
{
  "fields": {
    "Serial Number": "LAB-001"
  }
}
```
