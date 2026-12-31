# BSK Construction Platform — Offline-First & Voice-Assisted Reporting Roadmap

> **Status:** Post-Redesign Roadmap Specification (`RD-6-05`)  
> **Note:** The current MVP and UX redesign operate online against live Django REST APIs. This document specifies the architecture required before claiming offline-capable field workflows.

---

## 1. Offline-First Field Operations Architecture

### 1.1 Target Offline Workflows
- **Daily Site Report Drafts & Submissions** (`/api/site/reports/`, `/api/site/activities/`)
- **Material Usage Logs** (`/api/site/material-consumption/`)
- **Equipment Usage Logs** (`/api/site/equipment-usage/`)
- **Site Issue / Observation Reports** (`/api/site/observations/`)
- **Workforce Attendance Check-Ins** (`/api/workforce/attendance/`)
- **Photo Evidence Capture** (`/api/site/attachments/`)

### 1.2 Client Storage & Sync Queue
1. **IndexedDB Store (`bsk-offline-db`):**
   - `reference_cache`: Cached active projects, sites, material allocations, and crew deployments with `cachedAt` timestamps.
   - `outbox_queue`: Pending mutations `{ localId, idempotencyKey, endpoint, method, payload, attachments[], status: 'queued' | 'syncing' | 'failed', retryCount, lastError }`.
2. **Idempotency & Duplicate Prevention:**
   - Generate a UUID `idempotencyKey` per queued submission on the client.
   - Add an `Idempotency-Key` header check (or `client_submission_id` field) on Django `site_operations` / `workforce` endpoints so retries after flaky 3G/4G connections never create duplicate consumption or attendance records.
3. **Sync Status UI:**
   - Surface a subtle connectivity pill in the Mobile Header (`Online` / `Offline — N queued` / `Sync failed — Retry`) and a dedicated Outbox section in `My Work`.
4. **Conflict & Validation Handling:**
   - If a queued material consumption exceeds updated server stock on sync, mark the outbox item `failed` with the server validation message and prompt the supervisor to adjust before re-queuing.

---

## 2. Voice-Assisted Field Reporting

### 2.1 Intended User Flow
1. Supervisor taps **Record voice note** inside `DailyReportWizard` or `IssueReportFlow`.
2. Audio is captured via `MediaRecorder` API and either:
   - Transcribed and structured into `work_summary`, `challenges`, and `delays` via a dedicated backend endpoint (e.g., `/api/site/voice-transcribe/`), or
   - Attached as an audio `SiteReportAttachment` if transcription is unavailable.
3. The supervisor **always reviews and edits** the structured fields before submitting—AI/voice output never bypasses human confirmation.
