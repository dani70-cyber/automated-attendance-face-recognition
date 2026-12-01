# 04 — Database and Data Model

## 1. Database decision

Use one SQLite database file for the local single-instance assignment. The application has one owner and one backend, so separate database servers would add cost without meeting an additional requirement.

The database file is runtime data and must not be committed to Git. Enable SQLite foreign-key enforcement on every connection. Use transactions for attendance creation and correction.

## 2. Proposed entities

```mermaid
erDiagram
    USERS ||--o{ AUDIT_EVENTS : creates
    STUDENTS ||--o{ CONSENTS : has
    STUDENTS ||--o{ BIOMETRIC_TEMPLATES : owns
    COURSES ||--o{ CLASS_SESSIONS : contains
    CLASS_SESSIONS ||--o{ ATTENDANCE_RECORDS : records
    STUDENTS ||--o{ ATTENDANCE_RECORDS : receives
    ATTENDANCE_RECORDS ||--o{ ATTENDANCE_CHANGES : has
    USERS ||--o{ ATTENDANCE_CHANGES : performs
    STUDENTS ||--o{ REVIEW_CASES : may_create
    CLASS_SESSIONS ||--o{ REVIEW_CASES : belongs_to
```

## 3. Table outline

### `users`
- `id` (primary key)
- `username` (unique, normalized)
- `password_hash`
- `password_salt` or encoded scrypt hash parameters
- `role` (`admin` or `teacher`)
- `is_active`
- `created_at`, `updated_at`

Never store plaintext passwords. Seed an initial admin through a one-time setup command or interactive prompt; do not hardcode default credentials in source.

### `students`
- `id` (opaque UUID or integer internal ID)
- `student_code` (unique institutional identifier; avoid exposing unnecessarily)
- `display_name`
- `is_active`
- `created_at`, `updated_at`

Do not use student name or student code as the biometric subject key exposed to the vision pipeline. Prefer an opaque internal identifier.

### `consents`
- `id`
- `student_id` (foreign key)
- `consent_version`
- `status` (`granted`, `withdrawn`, `expired`)
- `consented_at`
- `withdrawn_at` (nullable)
- `retention_until`
- `recorded_by`
- `notes` (minimal; do not store sensitive unnecessary detail)

Enrollment is blocked unless a current valid consent exists.

### `courses`
- `id`
- `course_code`
- `title`
- `is_active`

### `class_sessions`
- `id`
- `course_id`
- `session_date`
- `starts_at`, `ends_at`
- `status`
- `created_by`

### `biometric_templates`
- `id`
- `student_id` (foreign key)
- `algorithm` and `model_version`
- `encrypted_embedding` (binary ciphertext)
- `nonce` (unique 12-byte AES-GCM nonce)
- `key_version`
- `created_at`
- `last_verified_at` (optional)

Do not store plaintext embeddings. AES-GCM authentication tag is part of the ciphertext output. Never reuse a nonce with the same key. Do not log decrypted vectors.

### `attendance_records`
- `id`
- `student_id`
- `class_session_id`
- `status` (`present`, `late`, `manual_present`, etc.; finalize a small enum)
- `marked_at` (UTC ISO-8601)
- `method` (`face`, `manual`)
- `decision_reference` (opaque ID, no raw image)
- `created_by` (nullable for approved automated operation)

Add a database-level unique constraint on `(student_id, class_session_id)` to prevent duplicates.

### `review_cases`
- `id`
- `student_id` nullable when unknown
- `class_session_id`
- `reason_code`
- `confidence_metadata` (minimal numeric decision metadata only)
- `status` (`pending`, `approved`, `rejected`, `resolved`)
- `created_at`, `resolved_at`, `resolved_by`

Do not retain raw face frames in review cases by default.

### `attendance_changes`
- `id`
- `attendance_record_id`
- `old_status`, `new_status`
- `reason`
- `changed_by`
- `changed_at`

### `audit_events`
- `id`
- `actor_user_id`
- `action`
- `resource_type`, `resource_id`
- `occurred_at`
- `request_id`
- `outcome`
- minimal safe metadata

Do not put passwords, session cookies, encryption keys, raw images, embeddings or full request bodies in audit metadata.

## 4. Integrity rules

- Foreign keys enabled on each connection.
- Unique normalized username.
- Unique student code where institution requires it.
- Unique `(student_id, class_session_id)` attendance.
- Consent required for enrollment.
- Withdrawn consent blocks future enrollment/recognition use.
- Attendance corrections create a history row; do not silently overwrite history.
- All date/time values use a documented convention; store UTC and convert for display.
- Use parameterized SQL or a safe ORM; never concatenate untrusted input into SQL.

## 5. SQLite operational settings

Start simple. Enable foreign keys. Consider WAL mode only after testing the actual access pattern. Keep write transactions short. Do not run simultaneous long-running write transactions during face inference. Database backup must be documented and protected because it contains sensitive records.

## 6. Deletion and retention

A deletion request must:
1. Authenticate and authorize the requester/operator.
2. Verify identity/consent record according to the approved process.
3. Disable the biometric template immediately so it cannot be used for recognition.
4. Delete encrypted templates and any retained raw captures/dataset copies covered by the request.
5. Apply the approved retention policy to attendance records (biometric deletion does not automatically mean academic attendance history must be erased if policy requires retention).
6. Record a minimal audit event proving the deletion workflow.
7. Verify no active template remains and document backup expiry/deletion limitations.

Do not claim deletion from backups unless backups are also addressed.
