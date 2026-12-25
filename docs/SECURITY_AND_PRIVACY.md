# ArogyaMitra — Security & Privacy

- **Password Hashing:** Argon2 via `pwdlib[argon2]`.
- **JWT & Server-Side Revocation:** Signed tokens with `jti` claims; `POST /api/v1/auth/logout` records `jti` in `revoked_tokens` so logged-out tokens are immediately rejected with HTTP 401.
- **Public Admin Block:** `RegisterRequest.role` strictly permits only `patient` or `healthcare_worker`.
- **Staff Verification Gate:** Unapproved doctors and healthcare workers receive HTTP 403 on clinical/patient routes until approved by an administrator.
- **IDOR Prevention:** Every record, prescription, document, history, timeline, reminder, and appointment route validates owner ID, assigned worker grant, or admin role server-side.
- **Private Document Storage:** Files are stored in Supabase private bucket or local `private_uploads/` outside public static serving, with path-traversal guards.
- **Service Worker Privacy:** `frontend/public/sw.js` caches only the public app shell and explicitly bypasses all `/api/*` requests.
- **Rate Limiting:** Sliding-window rate limiting on auth and AI endpoints.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **Synthetic Data Only:** Demo scripts use synthetic accounts and records. No secrets or `.env` files are tracked in Git.
