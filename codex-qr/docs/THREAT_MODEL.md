# STRIDE Threat Model

| Category | Example | Mitigation |
| --- | --- | --- |
| Spoofing | Attacker guesses the admin password | Argon2id hashing, login throttling, secure sessions |
| Tampering | Malicious field payload corrupts the JSON store | Schema validation, bounded payloads, atomic writes, backups |
| Repudiation | Admin deletes a record and denies it | JSON audit events with action, path, IP and outcome |
| Information Disclosure | Unauthenticated visitor opens `/P108` | Frontend redirects to login and backend blocks all equipment APIs |
| Denial of Service | Repeated login/API requests | In-memory throttles, max body size, bounded field counts |
| Elevation of Privilege | User bypasses role checks | No multi-user/role system; every protected route checks the admin session |

Residual risk: in-memory throttles are per-process. Use Redis or a gateway rate limiter when running more than one backend instance.
