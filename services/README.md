# MediBook — Team Contributions

## Phase 1 Contributions

| Name | ID | Responsibilities |
| --- | --- | --- |
| Mostafa Ehab Mostafa | 20231167 | Set up `clinic_system` MySQL DB, wrote `schema.sql` and `sample_data.sql`, implemented `GET /health` across all 5 services, defined the unified JSON error format, and created a limited DB user for services. |
| Marwan Hussein Mohamed | 20230382 | Implemented the Doctor model and CRUD endpoints for Doctor Service (`:5002`), developed the Schedule model and slot management, created `GET /api/doctors?specialty=...`, implemented safe reserve logic, and prevented cross-service table access. |
| Mohamed Atef Abd Elkader | 20231143 | Developed the Patient model for Patient Service (`:5004`), implemented `POST /register` with password hashing, email validation, and phone constraints, built `POST /login`, and created `GET /patients/{id}`. |
| Mahmoud Abdelaziz Mahmoud | 20230603 | Created the `insurance_plans` table for Billing Plans (`:5003`), developed `GET /api/billing/plans`, populated initial insurance data, defined the Billing service structure, and prepared future invoice logic. |
| Mohamed Ahmed Mohamed | 20231134 | Co-led JSP Auth & Session (`P5`: Tomcat/Servlets setup, `LoginServlet`, `RegisterServlet`, `error.jsp`, `patient_id` session management) and JSP Doctors & Slots (`P6`: `index.jsp`, `DoctorServlet`, specialty filtering, `slots.jsp`, `SlotServlet`). |
| Mostafa Mahmoud Fathy | 20231244 | Co-led JSP Auth & Session (`P5`: Tomcat/Servlets setup, `LoginServlet`, `RegisterServlet`, `error.jsp`, `patient_id` session management) and JSP Doctors & Slots (`P6`: `index.jsp`, `DoctorServlet`, specialty filtering, `slots.jsp`, `SlotServlet`). |

## Phase 2 Contributions

| Name | ID | Responsibilities |
| --- | --- | --- |
| Mahmoud Abdelaziz Mahmoud | 20230603 | Implemented the Billing Service (`quote` + `invoices`) API and database layer independently. |
| Mostafa Ehab Mostafa | 20231167 | Implemented the Appointment Service `Book` flow using mock responses for Billing and Notification while coordinating `models.py` with the team. |
| Mohamed Atef Abd Elkader | 20231143 | Implemented the Appointment Service `GET` endpoints independently after aligning `models.py` with the booking flow owner. |
| Marwan Hussein Mohamed | 20230382 | Implemented the Notification Service end-to-end independently. |
| Mohamed Ahmed Mohamed | 20231134 | Co-led `book` JSP and Servlet integration with dummy data and Tomcat alignment, and contributed to `confirmation` JSP, backend wiring, and end-to-end testing. |
| Mostafa Mahmoud Fathy | 20231244 | Co-led `confirmation` JSP and end-to-end integration/testing with Tomcat alignment, and contributed to `book` JSP/Servlet UI setup. |

## Phase 3 Contributions

| Name | ID | Responsibilities |
| --- | --- | --- |
| Mahmoud Abdelaziz Mahmoud | 20230603 | Implemented the Cancel flow endpoint (`services/appointment`) to transition appointment status to `CANCELLED`, release the doctor slot, and trigger a notification via `Notification.Service`. |
| Marwan Hussein Mohamed | 20230382 | Implemented the Complete flow endpoint (`services/appointment`) to transition appointment status to `COMPLETED`, increment patient visits, and review/finalize all Compensation and `503` error cases (Section 6) in the shared appointment service file. |
| Mostafa Mahmoud Fathy | 20231244 | Built `my-appointments.jsp` and its Servlet (`webapp/medibook`) to fetch patient appointments and connect the Cancel action to the Cancel endpoint, and contributed to `error.jsp` and global `503`/error handling across existing and new Servlets. |
| Mostafa Ehab Mostafa | 20231167 | Built the Doctor Dashboard JSP and Servlet (`webapp/medibook`) to display doctor appointments, manage slots, and connect the Complete action to the Complete endpoint, and contributed to the JSP/Servlet layer. |
| Mohamed Atef Abd Elkader | 20231143 | Implemented the Reschedule bonus endpoint (`F2`), updated `README.md` and the Postman collection, and led end-to-end system testing. |
| Mohamed Ahmed Mohamed | 20231134 | Worked on `error.jsp`, consolidated the team's Phase 3 deliverables, and executed end-to-end system testing. |

## How to Run

### 1. Database Setup (MySQL)
Start MySQL, then create and seed the `clinic_system` database:
```powershell
mysql -u root -p < database/schema.sql
mysql -u root -p < database/sample_data.sql
```

### 2. Run the 5 Python Microservices
From the project root (`d:\ML\MediBook`), install dependencies if needed and launch all 5 services (`appointment` :5001, `doctor` :5002, `billing` :5003, `patient` :5004, `notification` :5005):
```powershell
python main_app.py
```

### 3. Build & Deploy the JSP Webapp (Tomcat 10)
```powershell
cd webapp\medibook
mvn clean package
Copy-Item "target\*.war" "<TOMCAT_HOME>\webapps\medibook.war"
```
Start Tomcat (`startup.bat` or `catalina.bat run`), then open:
`http://localhost:8080/medibook/`

## How to Run

### 1. Database Setup (MySQL)
Start MySQL, then create and seed the `clinic_system` database:
```powershell
mysql -u root -p < database/schema.sql
mysql -u root -p < database/sample_data.sql
```

### 2. Run the 5 Python Microservices
From the project root (`d:\ML\MediBook`), install dependencies if needed and launch all 5 services (`appointment` :5001, `doctor` :5002, `billing` :5003, `patient` :5004, `notification` :5005):
```powershell
python main_app.py
```

### 3. Build & Deploy the JSP Webapp (Tomcat 10)
```powershell
cd webapp\medibook
mvn clean package
Copy-Item "target\*.war" "<TOMCAT_HOME>\webapps\medibook.war"
```
Start Tomcat (`startup.bat` or `catalina.bat run`), then open:
`http://localhost:8080/medibook/`
