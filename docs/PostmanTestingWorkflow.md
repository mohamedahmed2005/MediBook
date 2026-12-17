# MediBook Lifecycle Testing with Postman

Follow this guide to test appointment booking, cancellation, completion,
compensation, and dependency failures with Postman. The examples use the
service URLs in the
[Postman collection](../postman/medibook-3.postman_collection.json).

## 1. Prepare the database and test records

1. Start MySQL and create the `clinic_system` database.
2. Apply [`database/schema.sql`](../database/schema.sql) to create the tables.
3. Configure the database connection using local environment variables,
   including `MEDIBOOK_DB_HOST`, `MEDIBOOK_DB_PORT`, `MEDIBOOK_DB_USER`,
   `MEDIBOOK_DB_PASSWORD`, and `MEDIBOOK_DB_NAME`.
4. From the repository root, run:

   ```powershell
   python Seed.py
   ```

   This seeds doctors, schedule slots, insurance plans, and example patients.
   The example patient logins are:

   | Email | Password | Plan |
   |---|---|---|
   | `sara.hassan@example.test` | `DemoPass123!` | BASIC |
   | `omar.nabil@example.test` | `DemoPass123!` | GOLD |
   | `mona.khaled@example.test` | `DemoPass123!` | None |

   Passwords are stored as hashes. The seeder skips existing patient email
   addresses, so it can be rerun safely.

## 2. Start the services

Install each service's requirements if needed, then run each command in its
own terminal from the repository root:

```powershell
python services\doctor\app.py
python services\patient\app.py
python services\billing\app.py
python services\notification\app.py
python services\appointment\app.py
```

In Postman, import the collection file. Its variables already point to:

| Variable | Local URL |
|---|---|
| `appointment_url` | `http://127.0.0.1:5001` |
| `doctor_url` | `http://127.0.0.1:5002` |
| `billing_url` | `http://127.0.0.1:5003` |
| `patient_url` | `http://127.0.0.1:5004` |
| `notification_url` | `http://127.0.0.1:5005` |

Add these collection variables under **Edit → Variables** so the requests below
can reuse returned IDs:

| Variable | Initial value |
|---|---|
| `patient_id` | (set after login) |
| `doctor_id` | (set after choosing a doctor) |
| `slot_id` | (set after choosing an available slot) |
| `appointment_id` | (set after booking) |

Send `GET {{service_url}}/health` for all five services, replacing
`service_url` with the corresponding URL variable. Continue after each returns
`200`.

> The existing collection does not yet include cancellation or completion
> requests. Create those requests manually below. Its booking example may also
> need the corrected request body shown in this guide.

## 3. Get a patient ID

Create a request:

- Method: `POST`
- URL: `{{patient_url}}/api/patients/login`
- Body: **raw → JSON**

```json
{
  "email": "sara.hassan@example.test",
  "password": "DemoPass123!"
}
```

Expect `200` with `patient_id` and `name`. Save `patient_id` as the Postman
collection variable. Use one of the other seeded accounts if this account is
not available.

## 4. Choose a doctor and an available slot

1. Send `GET {{doctor_url}}/api/doctors`.
2. Choose a returned doctor and set `doctor_id`.
3. Send `GET {{doctor_url}}/api/doctors/{{doctor_id}}/slots`.
4. Choose an available slot and set `slot_id`.
5. Optionally verify it with `GET {{doctor_url}}/api/slots/{{slot_id}}`; its
   status should be `AVAILABLE`.

## 5. Book a confirmed appointment

Create or update the collection's booking request:

- Method: `POST`
- URL: `{{appointment_url}}/api/appointments/book`
- Header: `Content-Type: application/json`
- Body: **raw → JSON**

```json
{
  "patient_id": {{patient_id}},
  "doctor_id": {{doctor_id}},
  "slot_id": {{slot_id}},
  "reason": "Postman lifecycle test"
}
```

Postman substitutes collection variables in the JSON body. If your Postman
version does not resolve them there, replace the values with integer IDs.
`reason` is required; do not send an `insurance_plan` field in place of it.

Expect `201` with `status: "CONFIRMED"`, an `appointment_id`, slot details,
invoice totals, and notification status. Save `appointment_id`. Notification
status may be `FAILED` without invalidating the booking.

Verify the saved appointment:

- `GET {{appointment_url}}/api/appointments/{{appointment_id}}` → `200`,
  status `CONFIRMED`
- `GET {{doctor_url}}/api/slots/{{slot_id}}` → `200`, status `BOOKED`
- `GET {{billing_url}}/api/billing/invoices/{{appointment_id}}` → `200`,
  status `ISSUED`

## 6. Cancel the appointment

Create a new request:

- Method: `PUT`
- URL: `{{appointment_url}}/api/appointments/{{appointment_id}}/cancel`
- Body: none

Expect `200` with the appointment status `CANCELLED`. Verify the effects:

- `GET {{appointment_url}}/api/appointments/{{appointment_id}}` → status
  `CANCELLED`
- `GET {{doctor_url}}/api/slots/{{slot_id}}` → status `AVAILABLE`
- `GET {{billing_url}}/api/billing/invoices/{{appointment_id}}` → status
  `CANCELLED`
- `GET {{notification_url}}/api/notifications?patient_id={{patient_id}}` →
  includes the cancellation notification when Notification Service is up

Send the same cancel request again to test the state guard. Expect `409` with
error code `INVALID_STATUS`.

## 7. Complete a different appointment

A cancelled appointment cannot be completed. Choose another available slot
and repeat the booking steps to create a second confirmed appointment. Update
`slot_id` and `appointment_id` to the new values.

Create a request:

- Method: `PUT`
- URL: `{{appointment_url}}/api/appointments/{{appointment_id}}/complete`
- Body: none

Expect `200` with status `COMPLETED`. Verify:

- `GET {{appointment_url}}/api/appointments/{{appointment_id}}` → status
  `COMPLETED`
- `GET {{patient_url}}/api/patients/{{patient_id}}` → `completed_visits`
  increased by one
- `GET {{notification_url}}/api/notifications?patient_id={{patient_id}}` →
  includes the completion notification when Notification Service is up

Send the same complete request again to test the state guard. Expect `409`
with error code `INVALID_STATUS`.

## 8. Test compensation and 503 responses

Perform these checks only in a local test environment. Stop a service with
`Ctrl+C` in its terminal only for the corresponding test, then restart it
before continuing.

### Billing unavailable during booking

1. Stop Billing Service.
2. Book using a different available slot.
3. Expect `503` with `error.code: "SERVICE_UNAVAILABLE"`.
4. Restart Billing Service.
5. Query `GET {{appointment_url}}/api/appointments?patient_id={{patient_id}}`
   to find the newest booking attempt. It should be `CANCELLED`.
6. Query the attempted slot with Doctor Service; it should be `AVAILABLE`.

### Billing unavailable during cancellation

1. Create a confirmed appointment and note its appointment and slot IDs.
2. Stop Billing Service and send the cancel request.
3. Expect `503` with `error.code: "SERVICE_UNAVAILABLE"`.
4. Restart Billing Service.
5. If compensation succeeds, the appointment is `CONFIRMED` and the slot is
   `BOOKED`; retry cancellation after Billing is healthy.

### Patient unavailable during completion

1. Create a confirmed appointment.
2. Stop Patient Service and send the complete request.
3. Expect `503` with `error.code: "SERVICE_UNAVAILABLE"`.
4. Restart Patient Service.
5. The appointment should have been restored to `CONFIRMED`; retry completion
   after Patient Service is healthy.

### Notification unavailable

1. Stop Notification Service while keeping the other dependencies available.
2. Cancel or complete a confirmed appointment.
3. The lifecycle request should still return `200`; notification delivery is
   best-effort.
4. Restart Notification Service before the next test.

## Interpreting failures

The standard dependency error is a JSON `503` response:

```json
{
  "error": {
    "code": "SERVICE_UNAVAILABLE",
    "message": "A service needed for this request is temporarily unavailable"
  }
}
```

The services own separate databases/tables, so compensation is best-effort,
not a distributed transaction. If a dependency also fails during rollback,
inspect appointment, slot, invoice, and visit state before retrying or
manually reconciling records. A successful cancellation or completion should
not be repeated; it will return `409 INVALID_STATUS`.
