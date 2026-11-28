# MediBook — Clinic Appointment System (SOA Project)

---

## 1. Overview
**MediBook** is a booking and billing system for a private clinic built using a **Service-Oriented Architecture (SOA)**. Patients can register, log in, browse doctors by specialty, pick an available slot, view pricing (accounting for loyalty discounts and insurance coverage), book or reschedule appointments, view confirmation and notifications, and cancel appointments.

The system consists of:
- **1 Java JSP + Jakarta Servlets Web App** (UI & API Gateway on Apache Tomcat, Port `8080`)
- **5 Python Flask Microservices** (each owning its business domain and communicating via REST/JSON)
- **1 Shared MySQL 8.0 Database** (`clinic_system`, Port `3306`) with strict table ownership per service.

---

## 2. Architecture & Microservices

| Component | Tech Stack | Port | Owned Tables | Calls / Dependencies |
| :--- | :--- | :---: | :--- | :--- |
| **Web App (UI + Gateway)** | Java JSP + Jakarta Servlets (Tomcat 10.x, `HttpClient`) | `8080` | None (Session & UI) | Appointment, Doctor & Schedule, Patient, Billing |
| **Appointment Service** | Python 3.8+ / Flask | `5001` | `appointments` | Orchestrator: Doctor & Schedule, Patient, Billing, Notification |
| **Doctor & Schedule Service** | Python / Flask + MySQL | `5002` | `doctors`, `slots` | None (Calls no other service) |
| **Billing Service** | Python / Flask + MySQL | `5003` | `insurance_plans`, `invoices` | Doctor & Schedule, Patient |
| **Patient Service** | Python / Flask + MySQL | `5004` | `patients` | Billing (plan check), Appointment (appointments list) |
| **Notification Service** | Python / Flask + MySQL | `5005` | `notification_log` | Appointment, Patient, Doctor & Schedule, Billing |

> **Golden Rule:** No service may directly query tables owned by another service. Cross-service data must be fetched via REST APIs.

---

## 3. Team Parameters (`T`)
Register your team via Google Classroom by **Thursday, 26 November 2026** to receive your team number `T`. Store `T` in a single constant in each service's `config.py` and in the JSP app configuration.

| Parameter | Formula | Example (`T = 7`) |
| :--- | :--- | :--- |
| **Clinic Name** | `MediBook-T` | `MediBook-7` |
| **Booking Fee (EGP)** | `20 + T` *(never covered by insurance)* | `27.00` |
| **Loyalty Threshold** | `3 + (T mod 3)` *(completed visits)* | `4` |
| **Loyalty Discount** | `10%` of consultation fee *(when `completed_visits >= threshold`)* | `10%` |

---

## 4. Ground Rules (Enforced Across All Phases)
1. **Strict Table Ownership:** Each service runs SQL only on its own tables (`cursor.execute(sql, params)` — parameterized queries only, no string concatenation).
2. **JSON & Formatting:** All responses are JSON. Money is rounded to 2 decimal places (`150.00`), dates are `YYYY-MM-DD`, and times are `HH:MM`.
3. **Standard Error Format:**
   ```json
   {
     "error": {
       "code": "SLOT_NOT_AVAILABLE",
       "message": "Slot 12 is already booked"
     }
   }
   ```
   - `200` / `201`: OK / Created
   - `400`: `VALIDATION_ERROR`
   - `401`: `INVALID_CREDENTIALS`
   - `404`: `NOT_FOUND`
   - `409`: `SLOT_NOT_AVAILABLE`, `EMAIL_EXISTS`, `INVALID_STATUS`
   - `503`: `SERVICE_UNAVAILABLE` (dependent service down or timeout)
4. **Health Check:** Every Flask service exposes `GET /health` returning `{"service": "<name>", "status": "UP"}`.
5. **Timeouts & Resilience:** Inter-service `requests` calls must use `timeout=3`. On failure/timeout, return `503 SERVICE_UNAVAILABLE` without crashing or returning HTML stack traces.
6. **Centralized Config:** No hardcoded URLs or DB credentials scattered in code; keep them in `config.py` (per service) and `config.properties` / constants class (in JSP app).
7. **Password Security:** Hash passwords using `werkzeug.security.generate_password_hash` and never return `password_hash` in responses.

---

## 5. Database Setup (`clinic_system`)
- Create database `clinic_system` and run `database/schema.sql` and `database/sample_data.sql`.
- Create a restricted MySQL user (`clinic_user`) with `SELECT, INSERT, UPDATE` privileges on `clinic_system.*`.
- **Do not** insert test patients via raw SQL; register at least **3 test patients** via `POST /api/patients/register` (no insurance, `BASIC`, and `GOLD`).
- Remember to convert `Decimal`, `timedelta` (`%H:%M`), and `date` (`.isoformat()`) before `jsonify`, and always call `conn.commit()` after `INSERT`/`UPDATE`.

---

## 6. Endpoints Summary

### 6.1 Doctor & Schedule (`:5002`)
- `GET /api/doctors?specialty=ENT` (optional `specialty`)
- `GET /api/doctors/{doctor_id}`
- `GET /api/doctors/{doctor_id}/slots?date=2026-12-27` (available slots only, sorted by date & time; optional `date`)
- `GET /api/slots/{slot_id}`
- `PUT /api/slots/{slot_id}/reserve` *(Atomic update: `WHERE slot_id=%s AND status='AVAILABLE'`, check `rowcount` for `404`/`409`)*
- `PUT /api/slots/{slot_id}/release`

### 6.2 Patient (`:5004`)
- `POST /api/patients/register` *(Validate non-empty name, `@` in email, 11-digit phone starting with `01`, password >= 6 chars, optional `insurance_plan_code` verified via Billing)*
- `POST /api/patients/login`
- `GET /api/patients/{patient_id}`
- `GET /api/patients/{patient_id}/appointments` *(Calls Appointment service)*
- `PUT /api/patients/{patient_id}/visits` *(Increments `completed_visits` by 1; called by Appointment service)*

### 6.3 Billing (`:5003`)
- `GET /api/billing/plans/{plan_code}`
- `POST /api/billing/quote` *(Body: `patient_id`, `doctor_id` — calculates breakdown without saving)*
- `POST /api/billing/invoices` *(Body: `appointment_id`, `patient_id`, `doctor_id` — calculates and persists invoice, returns `201`)*
- `GET /api/billing/invoices/{appointment_id}`
- `PUT /api/billing/invoices/{appointment_id}/cancel`

**Pricing Formula (using Python `Decimal`, rounded to 2 decimals):**
1. `fee` = doctor's `consultation_fee`
2. `loyalty_discount` = `0.10 * fee` if `completed_visits >= loyalty_threshold`, else `0`
3. `after_discount` = `fee - loyalty_discount`
4. `insurance_covered` = `min(after_discount * coverage_percent / 100, max_coverage)` if patient has a plan, else `0`
5. `booking_fee` = `20 + T`
6. `total` = `after_discount - insurance_covered + booking_fee`

### 6.4 Appointment (`:5001`)
- `POST /api/appointments/book` *(Body: `patient_id`, `doctor_id`, `slot_id`, `reason` — returns `201`)*
- `GET /api/appointments/{appointment_id}`
- `GET /api/appointments?patient_id=3` *(Newest first)*
- `GET /api/appointments?doctor_id=1&date=2026-12-27` *(F1: fetches slot details from Doctor service to filter by date)*
- `PUT /api/appointments/{appointment_id}/cancel`
- `PUT /api/appointments/{appointment_id}/complete`
- `PUT /api/appointments/{id}/reschedule` *(F2: Body `new_slot_id`, same doctor, `CONFIRMED` only: reserve new slot -> release old slot -> update `slot_id` -> notify `RESCHEDULED`; invoice unchanged)*

### 6.5 Notification (`:5005`)
- `POST /api/notifications/send` *(Body: `appointment_id`, `type`: `CONFIRMED` | `CANCELLED` | `COMPLETED` | `RESCHEDULED` — prints EMAIL & SMS to console and inserts 2 rows into `notification_log`; fetches invoice total for `CONFIRMED`)*
- `GET /api/notifications?patient_id=3` *(Newest first)*

---

## 7. End-to-End Orchestration & Compensation Flows
- **Book (`POST /api/appointments/book`):**
  1. Validate body & positive integer IDs (`400`).
  2. Verify patient exists (`404`).
  3. Verify slot exists (`404`) and belongs to `doctor_id` (`400`).
  4. Reserve slot (`409 SLOT_NOT_AVAILABLE` if taken).
  5. Insert appointment (`CONFIRMED`).
  6. Create invoice via Billing; **if it fails, compensate** by releasing the slot, marking appointment `CANCELLED`, and returning `503`.
  7. Send `CONFIRMED` notification; if it fails, keep booking (`201`) and set `"notification": "FAILED"`.
- **Cancel (`PUT /api/appointments/{id}/cancel`):**
  1. Check appointment exists (`404`) and status is `CONFIRMED` (`409 INVALID_STATUS`).
  2. Mark `CANCELLED`, release slot in Doctor service, cancel invoice in Billing service, send `CANCELLED` notification (non-blocking on failure), return `200`.
- **Complete (`PUT /api/appointments/{id}/complete`):**
  1. Check appointment exists (`404`) and status is `CONFIRMED` (`409 INVALID_STATUS`).
  2. Mark `COMPLETED`, increment patient visits (`PUT /api/patients/{patient_id}/visits`), send `COMPLETED` notification, return `200`.

---

## 8. JSP Frontend & Required Pages
- JSP pages **never** call Flask directly; all requests pass through Servlets using `java.net.http.HttpClient` and a JSON library (`Gson` or `org.json` — never hand-crafted JSON strings).
- Store logged-in `patient_id` in `HttpSession`; redirect unauthenticated users to `login.jsp` (except `login.jsp` and `register.jsp`).
- Required pages:
  - `register.jsp` (`RegisterServlet`)
  - `login.jsp` (`LoginServlet`)
  - `index.jsp` (`DoctorServlet` — specialty filter)
  - `slots.jsp` (`SlotServlet` — available slots grouped by date)
  - `book.jsp` (`QuoteServlet` — summary, price breakdown, reason)
  - `confirmation.jsp` (`BookServlet` — booking details, total, notification status)
  - `my-appointments.jsp` (`MyAppointmentsServlet`, `CancelServlet`, reschedule action for `CONFIRMED` appointments)
  - `doctor.jsp` (`DoctorDashboardServlet` — F1: filter by doctor & date, "Mark completed" button)
  - `error.jsp` (friendly error display from service `error.message` or `"This service is temporarily unavailable, please try again"` on connection failure)

---

## 9. Phases, Deliverables & Repository Structure

| Phase | Period | Key Scope | Deadline (11:59 PM) | Weight (of 100) |
| :--- | :--- | :--- | :--- | :---: |
| **Phase 1: Foundations** | Nov 22 – Dec 2 | Schema + sample data; Doctor & Schedule; Patient (register, login, profile, visits); Billing `GET /plans`; `/health` on all services; JSP (`register`, `login`, `index`, `slots`) | **Wed, 2 Dec 2026** | **20** *(3/15)* |
| **Phase 2: Booking** | Dec 3 – Dec 10 | Billing (`quote`, `invoices`); Appointment (`book`, `GET`); Notification; JSP (`book`, `confirmation`); Postman collection | **Thu, 10 Dec 2026** | **40** *(6/15)* |
| **Phase 3: Full System** | Dec 11 – Dec 18 | `cancel`, `complete`, compensation & `503` handling; Patient `.../appointments`; JSP (`my-appointments`, `error`); **F1** Doctor Dashboard & **F2** Reschedule; `README.md` | **Fri, 18 Dec 2026** | **20** *(3/15)* |
| **Final Discussion** | Dec 19 – Dec 24 | Live demo + individual technical Q&A / live code changes | **Team Slot** | **20** *(3/15)* |

### Required Repository Structure (`medibook-T`)
```text
medibook-T/
├── README.md
├── database/
│   ├── schema.sql
│   └── sample_data.sql
├── services/
│   ├── appointment/
│   │   ├── app.py
│   │   ├── config.py
│   │   └── requirements.txt
│   ├── doctor/
│   ├── billing/
│   ├── patient/
│   └── notification/
├── webapp/
│   └── (JSP/Servlet project)
└── postman/
    └── medibook-T.postman_collection.json
```
