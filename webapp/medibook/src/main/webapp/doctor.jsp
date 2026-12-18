<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List" %>
<%@ page import="java.util.Locale" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.Appointment" %>
<%@ page import="com.medibook.model.Doctor" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    if (request.getAttribute("dashboardLoaded") == null) {
        request.getRequestDispatcher("/doctor-dashboard").forward(request, response);
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");
    String successMessage = (String) request.getAttribute("successMessage");
    String warningMessage = (String) request.getAttribute("warningMessage");
    String errorMessage = (String) request.getAttribute("errorMessage");

    Integer selectedDoctorId = (Integer) request.getAttribute("selectedDoctorId");
    Doctor selectedDoctor = (Doctor) request.getAttribute("selectedDoctor");
    String selectedDate = (String) request.getAttribute("selectedDate");
    if (selectedDate == null) {
        selectedDate = "";
    }
    boolean hasSelection = Boolean.TRUE.equals(request.getAttribute("hasSelection"));

    @SuppressWarnings("unchecked")
    List<Doctor> doctors = (List<Doctor>) request.getAttribute("doctors");
    @SuppressWarnings("unchecked")
    List<Appointment> appointments = (List<Appointment>) request.getAttribute("appointments");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Doctor Dashboard - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=5">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/doctors"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <span class="nav-user">Welcome, <%= HtmlUtil.escape(patientName) %></span>
      <a href="<%= ctx %>/doctors">Doctors</a>
      <a href="<%= ctx %>/my-appointments">My Appointments</a>
      <a href="<%= ctx %>/doctor-dashboard" class="nav-active">Doctor Dashboard</a>
      <a href="<%= ctx %>/logout">Logout</a>
    </nav>
  </header>

  <main class="page-container">
    <section class="page-header">
      <div>
        <h1>Doctor Dashboard</h1>
        <p class="subtitle">Select a doctor and date to view that day's appointments and mark visits completed.</p>
      </div>

      <form method="get" action="<%= ctx %>/doctor-dashboard" class="filter-bar">
        <div class="filter-field">
          <label for="doctor_id">Doctor</label>
          <select id="doctor_id" name="doctor_id" required>
            <option value="">-- Select a doctor --</option>
            <% if (doctors != null) {
                 for (Doctor doc : doctors) {
                   boolean isSelected = selectedDoctorId != null && doc.getDoctorId() == selectedDoctorId;
            %>
              <option value="<%= doc.getDoctorId() %>" <%= isSelected ? "selected" : "" %>>
                <%= HtmlUtil.escape(doc.getName()) %> (<%= HtmlUtil.escape(doc.getSpecialty()) %>)
              </option>
            <%   }
               } %>
          </select>
        </div>

        <div class="filter-field">
          <label for="date">Date</label>
          <input type="date" id="date" name="date" value="<%= HtmlUtil.escape(selectedDate) %>" required>
        </div>

        <button type="submit" class="btn btn-inline">View Schedule</button>
        <% if (hasSelection) { %>
          <a href="<%= ctx %>/doctor-dashboard" class="btn-secondary">Clear</a>
        <% } %>
      </form>
    </section>

    <% if (successMessage != null && !successMessage.isEmpty()) { %>
      <div class="alert alert-success"><%= HtmlUtil.escape(successMessage) %></div>
    <% } %>

    <% if (warningMessage != null && !warningMessage.isEmpty()) { %>
      <div class="alert alert-warn"><%= HtmlUtil.escape(warningMessage) %></div>
    <% } %>

    <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
      <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
    <% } %>

    <% if (hasSelection && selectedDoctor != null) { %>
      <section class="doctor-summary card">
        <div class="doctor-summary-info">
          <div class="doctor-card-top">
            <h2><%= HtmlUtil.escape(selectedDoctor.getName()) %></h2>
            <span class="badge"><%= HtmlUtil.escape(selectedDoctor.getSpecialty()) %></span>
          </div>
          <p class="subtitle">
            Schedule Date: <strong><%= HtmlUtil.escape(selectedDate) %></strong>
            &middot;
            Room: <strong><%= (selectedDoctor.getRoom() != null && !selectedDoctor.getRoom().isEmpty()) ? HtmlUtil.escape(selectedDoctor.getRoom()) : "—" %></strong>
          </p>
        </div>
        <span class="slot-count">
          <%= appointments != null ? appointments.size() : 0 %> appointment<%= (appointments != null && appointments.size() == 1) ? "" : "s" %>
        </span>
      </section>
    <% } %>

    <% if (hasSelection) { %>
      <% if (appointments != null && !appointments.isEmpty()) { %>
        <p class="results-summary">
          Showing <strong><%= appointments.size() %></strong> appointment<%= appointments.size() == 1 ? "" : "s" %> for <strong><%= HtmlUtil.escape(selectedDate) %></strong>
        </p>

        <section class="appointment-list">
          <% for (Appointment appt : appointments) {
               String statusUpper = appt.getStatus() == null ? "" : appt.getStatus().trim().toUpperCase(Locale.US);
               String pillClass = "status-pill-neutral";
               if ("CONFIRMED".equals(statusUpper)) {
                   pillClass = "status-pill-success";
               } else if ("CANCELLED".equals(statusUpper)) {
                   pillClass = "status-pill-danger";
               } else if ("COMPLETED".equals(statusUpper)) {
                   pillClass = "status-pill-info";
               }

               String patientDisplay = !appt.getPatientName().isEmpty()
                       ? appt.getPatientName()
                       : "Patient #" + appt.getPatientId();
               String dateDisplay = !appt.getSlotDate().isEmpty() ? appt.getSlotDate() : selectedDate;
               String timeDisplay = !appt.getStartTime().isEmpty() ? appt.getStartTime() : "—";
               String roomDisplay = (selectedDoctor != null && selectedDoctor.getRoom() != null && !selectedDoctor.getRoom().isEmpty())
                       ? selectedDoctor.getRoom()
                       : "—";
               String reasonDisplay = !appt.getReason().isEmpty() ? appt.getReason() : "—";
          %>
            <article class="card appointment-card appointment-card-<%= HtmlUtil.escape(statusUpper.toLowerCase(Locale.US)) %>">
              <div class="appointment-card-top">
                <div>
                  <div class="appointment-title-row">
                    <h2><%= HtmlUtil.escape(patientDisplay) %></h2>
                    <span class="badge">Patient #<%= appt.getPatientId() %></span>
                  </div>
                  <p class="appointment-id-line">
                    Appointment <strong>#<%= appt.getAppointmentId() %></strong>
                    <% if (!appt.getCreatedAt().isEmpty()) { %>
                      &middot; Booked on <%= HtmlUtil.escape(appt.getCreatedAt()) %>
                    <% } %>
                  </p>
                </div>
                <span class="status-pill <%= pillClass %>"><%= HtmlUtil.escape(statusUpper) %></span>
              </div>

              <dl class="meta-list appointment-meta">
                <div>
                  <dt>Date</dt>
                  <dd><%= HtmlUtil.escape(dateDisplay) %></dd>
                </div>
                <div>
                  <dt>Time</dt>
                  <dd><%= HtmlUtil.escape(timeDisplay) %></dd>
                </div>
                <div>
                  <dt>Room</dt>
                  <dd><%= HtmlUtil.escape(roomDisplay) %></dd>
                </div>
                <div>
                  <dt>Reason</dt>
                  <dd><%= HtmlUtil.escape(reasonDisplay) %></dd>
                </div>
              </dl>

              <% if (appt.isConfirmed()) { %>
                <div class="appointment-actions">
                  <form method="post" action="<%= ctx %>/doctor-dashboard" class="inline-action-form">
                    <input type="hidden" name="appointment_id" value="<%= appt.getAppointmentId() %>">
                    <input type="hidden" name="doctor_id" value="<%= selectedDoctorId %>">
                    <input type="hidden" name="date" value="<%= HtmlUtil.escape(selectedDate) %>">
                    <button type="submit" class="btn btn-inline btn-action">Mark Completed</button>
                  </form>
                </div>
              <% } %>
            </article>
          <% } %>
        </section>
      <% } else if (errorMessage == null || errorMessage.isEmpty()) { %>
        <section class="card empty-state">
          <h2>No appointments scheduled</h2>
          <p class="subtitle">
            No appointments were found for
            <strong><%= selectedDoctor != null ? HtmlUtil.escape(selectedDoctor.getName()) : "Doctor #" + selectedDoctorId %></strong>
            on <strong><%= HtmlUtil.escape(selectedDate) %></strong>.
          </p>
        </section>
      <% } %>
    <% } else if (errorMessage == null || errorMessage.isEmpty()) { %>
      <section class="card empty-state">
        <h2>Select a Doctor and Date</h2>
        <p class="subtitle">Choose a doctor and appointment date above to view that day's patients and mark visits as completed.</p>
      </section>
    <% } %>
  </main>
</body>
</html>
