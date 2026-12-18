<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List" %>
<%@ page import="java.util.Locale" %>
<%@ page import="java.util.Map" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.Doctor" %>
<%@ page import="com.medibook.model.Slot" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    if (request.getAttribute("slotsLoaded") == null) {
        request.getRequestDispatcher("/slots").forward(request, response);
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");
    String errorMessage = (String) request.getAttribute("errorMessage");
    String selectedDate = (String) request.getAttribute("selectedDate");
    if (selectedDate == null) {
        selectedDate = "";
    }

    Doctor doctor = (Doctor) request.getAttribute("doctor");
    @SuppressWarnings("unchecked")
    Map<String, List<Slot>> slotsByDate =
            (Map<String, List<Slot>>) request.getAttribute("slotsByDate");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Available Slots - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=2">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/doctors"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <span class="nav-user">Welcome, <%= HtmlUtil.escape(patientName) %></span>
      <a href="<%= ctx %>/doctors">Doctors</a>
      <a href="<%= ctx %>/my-appointments">My Appointments</a>
      <a href="<%= ctx %>/doctor-dashboard">Doctor Dashboard</a>
      <a href="<%= ctx %>/logout">Logout</a>
    </nav>
  </header>

  <main class="page-container">
    <div class="back-row">
      <a href="<%= ctx %>/doctors" class="back-link">&larr; Back to Doctors</a>
    </div>

    <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
      <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
    <% } %>

    <% if (doctor != null) { %>
      <section class="doctor-summary card">
        <div class="doctor-summary-info">
          <div class="doctor-card-top">
            <h1><%= HtmlUtil.escape(doctor.getName()) %></h1>
            <span class="badge"><%= HtmlUtil.escape(doctor.getSpecialty()) %></span>
          </div>
          <p class="subtitle">
            Consultation Fee: <strong><%= String.format(Locale.US, "%.2f", doctor.getConsultationFee()) %> EGP</strong>
            &middot;
            Room: <strong><%= (doctor.getRoom() != null && !doctor.getRoom().isEmpty()) ? HtmlUtil.escape(doctor.getRoom()) : "—" %></strong>
          </p>
        </div>

        <form method="get" action="<%= ctx %>/slots" class="filter-bar">
          <input type="hidden" name="doctor_id" value="<%= doctor.getDoctorId() %>">
          <div class="filter-field">
            <label for="date">Filter by Date</label>
            <input type="date" id="date" name="date" value="<%= HtmlUtil.escape(selectedDate) %>">
          </div>
          <button type="submit" class="btn btn-inline">Filter</button>
          <% if (!selectedDate.isEmpty()) { %>
            <a href="<%= ctx %>/slots?doctor_id=<%= doctor.getDoctorId() %>" class="btn-secondary">All Dates</a>
          <% } %>
        </form>
      </section>

      <% if (slotsByDate != null && !slotsByDate.isEmpty()) { %>
        <section class="date-groups">
          <% for (Map.Entry<String, List<Slot>> entry : slotsByDate.entrySet()) {
               String date = entry.getKey();
               List<Slot> daySlots = entry.getValue();
          %>
            <div class="card date-group-card">
              <div class="date-group-header">
                <h2><%= HtmlUtil.escape(date) %></h2>
                <span class="slot-count"><%= daySlots.size() %> available</span>
              </div>

              <div class="slot-grid">
                <% for (Slot slot : daySlots) { %>
                  <a class="slot-card"
                     href="<%= ctx %>/book?doctor_id=<%= doctor.getDoctorId() %>&slot_id=<%= slot.getSlotId() %>">
                    <span class="slot-time"><%= HtmlUtil.escape(slot.getStartTime()) %></span>
                    <span class="slot-status"><%= HtmlUtil.escape(slot.getStatus()) %></span>
                  </a>
                <% } %>
              </div>
            </div>
          <% } %>
        </section>
      <% } else if (errorMessage == null || errorMessage.isEmpty()) { %>
        <section class="card empty-state">
          <h2>No available slots</h2>
          <p class="subtitle">
            <% if (!selectedDate.isEmpty()) { %>
              No available slots for <%= HtmlUtil.escape(doctor.getName()) %> on <%= HtmlUtil.escape(selectedDate) %>.
            <% } else { %>
              There are currently no available slots for <%= HtmlUtil.escape(doctor.getName()) %>.
            <% } %>
          </p>
          <% if (!selectedDate.isEmpty()) { %>
            <a href="<%= ctx %>/slots?doctor_id=<%= doctor.getDoctorId() %>" class="btn-secondary">Show All Dates</a>
          <% } %>
        </section>
      <% } %>
    <% } %>
  </main>
</body>
</html>
