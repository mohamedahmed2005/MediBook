# MediBook Notification Service — Implementation and Test Guide

## 1. Task and phase scope

This guide covers the Phase 2 Notification Service for the IS434 MediBook
clinic appointment system. The service runs as a Flask API on port `5005` and
belongs to the Notification domain. It simulates email and SMS delivery by
printing both messages to its terminal; it does not send real messages through
an external provider.

The Notification Service:

1. Receives an appointment ID and event type.
2. Gets appointment, patient, doctor, and slot details over the services' REST
   APIs.
3. Gets the invoice amount from Billing for confirmations only.
4. Creates readable email and SMS messages using the team's configured clinic
   identifier (`MediBook-3` in this repository).
5. Inserts exactly one `EMAIL` row and one `SMS` row in its own
   `notification_log` table, in one database transaction.
6. Prints the messages only after both rows have committed successfully.
7. Offers an endpoint to retrieve a patient's notification history, newest
   first.

Supported event types are `CONFIRMED`, `CANCELLED`, `COMPLETED`, and
`RESCHEDULED`. Reschedule notification text is supported, but this does not
implement the optional appointment rescheduling feature itself.

## 2. Service boundaries and request sequence

The service owns and queries only `notification_log`. It obtains other domain
data from the owning services:

```mermaid
sequenceDiagram
  participant Caller
  participant N as Notification :5005
  participant A as Appointment :5001
  participant P as Patient :5004
  participant D as Doctor & Schedule :5002
  participant B as Billing :5003
  participant DB as MySQL notification_log
  Caller->>N: POST /api/notifications/send
  N->>A: GET /api/appointments/{appointment_id}
  A-->>N: patient_id, doctor_id, slot_id
  N->>P: GET /api/patients/{patient_id}
  P-->>N: name, email, phone
  N->>D: GET /api/doctors/{doctor_id}
  D-->>N: name, room
  N->>D: GET /api/slots/{slot_id}
  D-->>N: slot_date, start_time
  opt type is CONFIRMED
    N->>B: GET /api/billing/invoices/{appointment_id}
    B-->>N: total
  end
  N->>DB: Insert EMAIL and SMS in one transaction
  DB-->>N: Commit both records
  N-->>Caller: 201 {"logged": 2}
```

Every upstream request uses the configured three-second timeout. A missing
resource is returned as `404 NOT_FOUND`. A connection error, timeout,
unsuccessful upstream status, invalid JSON, or incomplete required response
returns JSON `503 SERVICE_UNAVAILABLE`. A failure to write both log rows also
returns `503`; no successful response or console message is produced.

## 3. Files and configuration

| File | Purpose |
|---|---|
| `services/notification/app.py` | Flask routes, input validation, upstream requests, message composition, JSON errors, console output |
| `services/notification/models.py` | Notification table DDL, transactional two-row insert, patient history query |
| `services/notification/config.py` | Port, team/clinic identifier, request timeout, service URLs, shared database config |
| `services/notification/requirements.txt` | Flask, MySQL Connector, and Requests dependencies |
| `services/notification/migratiions/001_create_notification_log.py` | Existing migration script for the notification table |
| `services/notification/test_notification_service.py` | Automated tests using mocked upstream services and a fake database |

Database settings are read through the shared `services/db_config.py` and
`Common/db_connector.py`. Set the following in the shell before starting the
service; use your own local credentials:

```powershell
$env:MEDIBOOK_DB_HOST = "127.0.0.1"
$env:MEDIBOOK_DB_PORT = "3306"
$env:MEDIBOOK_DB_USER = "YOUR_DB_USER"
$env:MEDIBOOK_DB_PASSWORD = "YOUR_LOCAL_PASSWORD"
$env:MEDIBOOK_DB_NAME = "clinic_system"
```

The notification service URLs can be overridden before startup:

```powershell
$env:MEDIBOOK_APPOINTMENT_SERVICE_URL = "http://127.0.0.1:5001"
$env:MEDIBOOK_PATIENT_SERVICE_URL = "http://127.0.0.1:5004"
$env:MEDIBOOK_DOCTOR_SERVICE_URL = "http://127.0.0.1:5002"
$env:MEDIBOOK_BILLING_SERVICE_URL = "http://127.0.0.1:5003"
```

Defaults point to local loopback addresses on the standard ports. The service
uses `TEAM_NUMBER = 3` and derives `CLINIC_NAME = "MediBook-3"` from that
constant; update the team constant consistently with the rest of the project if
the registered team number differs.

## 4. Install and start

Commands below assume PowerShell and the repository root as the working
directory.

### Prepare MySQL

Start MySQL, then create/load the project schema and sample data using an
administrative account. Do not copy a real password into source control.

```powershell
cmd.exe /c "mysql --user YOUR_ADMIN_USER --password < database\schema.sql"
cmd.exe /c "mysql --user YOUR_ADMIN_USER --password clinic_system < database\sample_data.sql"
```

The full schema creates `clinic_system` and `notification_log`; sample data
contains doctors, appointment slots, and insurance plans. It does not create
patients, appointments, or invoices. Create those through their service APIs.
Do not repeatedly apply sample inserts to a populated database.

Alternatively, if the full schema is already installed and only the
notification table is missing, run the notification migration:

```powershell
python services\notification\migratiions\001_create_notification_log.py
```

The directory is spelled `migratiions` in the current repository. The
migration requires database credentials with permission to create the table.

### Install Python packages

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r services\notification\requirements.txt
```

### Start services

Start each required microservice in a separate terminal. The notification
service can answer `/health` without calling dependencies; sending a message
requires the Appointment, Patient, and Doctor services, and Billing is also
required for `CONFIRMED`.

```powershell
python services\doctor\app.py
python services\patient\app.py
python services\billing\app.py
python services\appointment\app.py
python services\notification\app.py
```

For send/history requests, MySQL must also be running. When testing with a
valid appointment, patient, and invoice, verify those resources exist before
posting a notification.

## 5. API contract

Base URL: `http://127.0.0.1:5005`

All errors use:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "A descriptive error message"
  }
}
```

### Health

`GET /health`

Returns `200`:

```json
{
  "service": "notification",
  "status": "UP"
}
```

This is a process health check, not a MySQL or upstream dependency check.

### Send a notification

`POST /api/notifications/send`

Header: `Content-Type: application/json`

Body:

```json
{
  "appointment_id": 15,
  "type": "CONFIRMED"
}
```

`appointment_id` must be a positive JSON integer. `type` must be one of
`CONFIRMED`, `CANCELLED`, `COMPLETED`, or `RESCHEDULED`.

After both notification rows are committed, returns `201`:

```json
{
  "logged": 2
}
```

Expected errors:

| Status | Error code | Example condition |
|---:|---|---|
| 400 | `VALIDATION_ERROR` | Missing body/field, non-positive or non-integer ID, unsupported type |
| 404 | `NOT_FOUND` | Appointment, patient, doctor, slot, or required confirmation invoice does not exist |
| 503 | `SERVICE_UNAVAILABLE` | Required service unavailable/invalid response or notification database failure |

For `CONFIRMED`, the service requests the invoice and includes the amount with
two decimal places and `EGP`. For all other supported types, Billing is not
called. The email and SMS are simulations and appear in the terminal running
the Notification Service.

### Get a patient's notification history

`GET /api/notifications?patient_id=3`

`patient_id` is required and must be a positive integer. Returns `200` with a
JSON array containing the patient's notification log records, ordered by
`sent_at DESC`, then `notification_id DESC`. Missing or invalid IDs return
`400 VALIDATION_ERROR`.

## 6. Manual Postman tests

### Prepare a valid booking

1. Start MySQL and the four dependency services plus Notification Service.
2. Check `GET http://127.0.0.1:5001/health`, `:5002/health`,
   `:5003/health`, `:5004/health`, and `:5005/health`. Each should return
   `200` JSON with `"status": "UP"`.
3. Register a patient using:
   - Method: `POST`
   - URL: `http://127.0.0.1:5004/api/patients/register`
   - Header: `Content-Type: application/json`
   - Body:

     ```json
     {
       "name": "Sara Ali",
       "email": "sara@example.com",
       "phone": "01012345678",
       "password": "local-test-password"
     }
     ```

   Save the returned `patient_id`. If this test email already exists, use a
   different local test email.
4. Find a doctor and an available slot:
   - `GET http://127.0.0.1:5002/api/doctors`
   - `GET http://127.0.0.1:5002/api/doctors/{doctor_id}/slots`
5. Book a slot:
   - Method: `POST`
   - URL: `http://127.0.0.1:5001/api/appointments/book`
   - Header: `Content-Type: application/json`
   - Body:

     ```json
     {
       "patient_id": 1,
       "doctor_id": 1,
       "slot_id": 1,
       "reason": "Consultation"
     }
     ```

   Substitute the IDs actually returned by your services. Save the returned
   `appointment_id`. Booking itself triggers a `CONFIRMED` notification from
   Appointment; the response reports `"notification": "SENT"` if that call
   succeeds.

### Verify health

- Method: `GET`
- URL: `http://127.0.0.1:5005/health`
- Expected: `200`, `{"service":"notification","status":"UP"}`.

### Send confirmation

- Method: `POST`
- URL: `http://127.0.0.1:5005/api/notifications/send`
- Header: `Content-Type: application/json`
- Body:

  ```json
  {
    "appointment_id": 15,
    "type": "CONFIRMED"
  }
  ```

- Expected: `201`, `{"logged":2}`.
- Verify: Notification Service terminal prints an EMAIL and SMS with the
  actual patient, doctor, room, date, time, clinic name, and invoice total.
  MySQL contains one new EMAIL row and one new SMS row for this event.

Because booking may already have sent a confirmation, sending this request
manually creates another notification event and another pair of rows.

### Send cancellation, completion, or rescheduling messages

Use the same method, URL, and header as the confirmation request, changing
`type` to one of:

```json
{"appointment_id": 15, "type": "CANCELLED"}
```

```json
{"appointment_id": 15, "type": "COMPLETED"}
```

```json
{"appointment_id": 15, "type": "RESCHEDULED"}
```

Expected response for each valid event is `201` with `{"logged":2}`. Verify
that each produces an event-appropriate EMAIL and SMS and two database rows.
Billing should only be called for `CONFIRMED`. `RESCHEDULED` formats the
appointment's current slot; an appointment reschedule endpoint is outside
this service and may not be implemented in this phase checkout.

### Retrieve patient history

- Method: `GET`
- URL: `http://127.0.0.1:5005/api/notifications?patient_id=1`
- Expected: `200`, a JSON array containing only that patient's log rows, newest
  first.
- Verify that the confirmation/cancellation/completion types and both
  `EMAIL`/`SMS` channels are represented.

### Validation and not-found cases

Run each request and verify a JSON error response:

| Request | Expected |
|---|---|
| `POST /api/notifications/send` with no JSON body | 400 `VALIDATION_ERROR` |
| Body `{"type":"CONFIRMED"}` | 400 `VALIDATION_ERROR` |
| Body `{"appointment_id":0,"type":"CONFIRMED"}` | 400 `VALIDATION_ERROR` |
| Body `{"appointment_id":"15","type":"CONFIRMED"}` | 400 `VALIDATION_ERROR` |
| Body `{"appointment_id":15,"type":"UNKNOWN"}` | 400 `VALIDATION_ERROR` |
| `GET /api/notifications` | 400 `VALIDATION_ERROR` |
| `GET /api/notifications?patient_id=abc` | 400 `VALIDATION_ERROR` |
| Send with an unused positive appointment ID | 404 `NOT_FOUND` |

All errors must have the `{"error":{"code":...,"message":...}}` shape. Invalid
requests must not contact dependencies or create records.

### Dependency failure cases

Stop one dependency at a time and send a notification requiring it. For a
confirmation, test Appointment, Patient, Doctor, and Billing. For a
cancellation/completion, Billing should not be required. Expected behavior
for an unavailable required dependency is `503 SERVICE_UNAVAILABLE`, no
notification log rows, and no success-shaped response.

To exercise a timeout rather than connection refusal, point the relevant
`MEDIBOOK_*_SERVICE_URL` to a local test endpoint that delays its response
beyond three seconds, then restart Notification Service. The API should
return `503`; the dependency timeout remains capped at three seconds.

## 7. Automated tests

The automated suite mocks the upstream REST calls and database connection, so
it does not require MySQL or any of the other Flask services:

```powershell
python -m unittest services\notification\test_notification_service.py -v
```

The test cases cover:

- Lowercase health response.
- Valid confirmation calls all five required endpoints, applies the timeout,
  includes the invoice total, and returns `{"logged":2}`.
- Cancellation does not request invoice information.
- `RESCHEDULED` is accepted.
- Missing, malformed, non-positive, and unsupported POST input.
- Missing and invalid patient history query values.
- Patient history serialization and database ordering query.
- Nonexistent appointment response.
- Upstream timeout, connection failure, HTTP error, invalid JSON, and invalid
  JSON shape.
- Database failure returns 503 and does not print a success notification.
- Exactly two channel rows are inserted in a transaction; partial insertion
  rolls back.
- Console output includes the generated email and SMS text.

Python syntax checks:

```powershell
python -m py_compile services\notification\app.py services\notification\models.py services\notification\config.py services\notification\test_notification_service.py services\notification\migratiions\001_create_notification_log.py
```

These are mocked unit tests, not a live MySQL integration test. The tests do
not prove that local MySQL credentials, table setup, or all services are
configured correctly; perform the Postman checks for that.

## 8. Database verification queries

Run these in the `clinic_system` database, substituting the appointment,
patient, and type for the test you just performed.

Inspect the newest rows:

```sql
SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at
FROM notification_log
WHERE appointment_id = 15
ORDER BY sent_at DESC, notification_id DESC;
```

Count the channels for a particular test appointment and event type:

```sql
SELECT channel, COUNT(*) AS row_count
FROM notification_log
WHERE appointment_id = 15
  AND patient_id = 1
  AND type = 'CONFIRMED'
GROUP BY channel
ORDER BY channel;
```

A single successful event should add one EMAIL and one SMS row. If the same
appointment/type has been sent repeatedly (including the automatic booking
confirmation), use a fresh test appointment or isolate the latest rows before
asserting exact counts.

Inspect the full event-channel counts:

```sql
SELECT appointment_id, patient_id, type,
       SUM(channel = 'EMAIL') AS email_count,
       SUM(channel = 'SMS') AS sms_count,
       COUNT(*) AS total_rows
FROM notification_log
WHERE appointment_id = 15
GROUP BY appointment_id, patient_id, type
ORDER BY MAX(sent_at) DESC;
```

Read a patient's history in the same order as the API:

```sql
SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at
FROM notification_log
WHERE patient_id = 1
ORDER BY sent_at DESC, notification_id DESC;
```

## 9. Troubleshooting and verification limits

- **Health succeeds but send returns 503:** health does not test dependencies.
  Check MySQL, all required upstream `/health` endpoints, URL environment
  overrides, and exact response JSON from the upstream endpoints.
- **Database connection errors:** verify `MEDIBOOK_DB_*`, database existence,
  `notification_log`, and user permissions. Details are intentionally not
  returned to API callers.
- **Notification returns 404:** confirm the appointment exists. For
  confirmations also confirm Billing has an invoice for the appointment.
- **No console output:** messages print only after the two-row database
  transaction commits. Check the HTTP status and notification database.
- **Only one row appears:** the two inserts share a transaction; an insertion
  failure rolls back both rows. Check that the target table is InnoDB and that
  the MySQL account can insert.
- **Maven/Tomcat not involved:** this service is a Python Flask microservice;
  start it independently from the Java web application.
- **Integration limits:** the automated suite uses mocks. A successful local
  Postman send plus matching database rows and terminal messages is needed to
  verify the live integration.
