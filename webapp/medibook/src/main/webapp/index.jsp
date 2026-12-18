<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List" %>
<%@ page import="java.util.Locale" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.Doctor" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    if (request.getAttribute("doctorsLoaded") == null) {
        request.getRequestDispatcher("/doctors").forward(request, response);
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");
    String errorMessage = (String) request.getAttribute("errorMessage");
    String selectedSpecialty = (String) request.getAttribute("selectedSpecialty");
    if (selectedSpecialty == null) {
        selectedSpecialty = "";
    }

    @SuppressWarnings("unchecked")
    List<Doctor> doctors = (List<Doctor>) request.getAttribute("doctors");
    @SuppressWarnings("unchecked")
    List<String> specialties = (List<String>) request.getAttribute("specialties");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Doctors - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=2">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/doctors"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <span class="nav-user">Welcome, <%= HtmlUtil.escape(patientName) %></span>
      <a href="<%= ctx %>/doctors" class="nav-active">Doctors</a>
      <a href="<%= ctx %>/my-appointments">My Appointments</a>
      <a href="<%= ctx %>/doctor-dashboard">Doctor Dashboard</a>
      <a href="<%= ctx %>/logout">Logout</a>
    </nav>
  </header>

  <main class="page-container">
    <section class="page-header">
      <div>
        <h1>Browse Doctors</h1>
        <p class="subtitle">Select a specialist and view their available appointment slots.</p>
      </div>

      <form method="get" action="<%= ctx %>/doctors" class="filter-bar">
        <div class="filter-field">
          <label for="specialty">Specialty</label>
          <select id="specialty" name="specialty">
            <option value="">All Specialties</option>
            <% if (specialties != null) {
                 for (String spec : specialties) {
                   boolean isSelected = spec.equalsIgnoreCase(selectedSpecialty);
            %>
              <option value="<%= HtmlUtil.escape(spec) %>" <%= isSelected ? "selected" : "" %>>
                <%= HtmlUtil.escape(spec) %>
              </option>
            <%   }
               } %>
          </select>
        </div>
        <button type="submit" class="btn btn-inline">Filter</button>
        <% if (!selectedSpecialty.isEmpty()) { %>
          <a href="<%= ctx %>/doctors" class="btn-secondary">Clear</a>
        <% } %>
      </form>
    </section>

    <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
      <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
    <% } %>

    <% if (doctors != null && !doctors.isEmpty()) { %>
      <p class="results-summary">
        Showing <strong><%= doctors.size() %></strong> doctor<%= doctors.size() == 1 ? "" : "s" %><%= selectedSpecialty.isEmpty() ? "" : " in " + HtmlUtil.escape(selectedSpecialty) %>
      </p>
      <section class="doctor-grid">
        <% for (Doctor doctor : doctors) { %>
          <article class="doctor-card">
            <div class="doctor-card-top">
              <h2><%= HtmlUtil.escape(doctor.getName()) %></h2>
              <span class="badge"><%= HtmlUtil.escape(doctor.getSpecialty()) %></span>
            </div>

            <dl class="meta-list">
              <div>
                <dt>Consultation Fee</dt>
                <dd><%= String.format(Locale.US, "%.2f", doctor.getConsultationFee()) %> EGP</dd>
              </div>
              <div>
                <dt>Room</dt>
                <dd><%= (doctor.getRoom() != null && !doctor.getRoom().isEmpty()) ? HtmlUtil.escape(doctor.getRoom()) : "—" %></dd>
              </div>
            </dl>

            <a class="btn btn-link" href="<%= ctx %>/slots?doctor_id=<%= doctor.getDoctorId() %>">
              View Available Slots
            </a>
          </article>
        <% } %>
      </section>
    <% } else if (errorMessage == null || errorMessage.isEmpty()) { %>
      <section class="card empty-state">
        <h2>No doctors found</h2>
        <p class="subtitle">
          <% if (!selectedSpecialty.isEmpty()) { %>
            No doctors match specialty "<%= HtmlUtil.escape(selectedSpecialty) %>".
          <% } else { %>
            No doctors are currently available in the clinic directory.
          <% } %>
        </p>
        <% if (!selectedSpecialty.isEmpty()) { %>
          <a href="<%= ctx %>/doctors" class="btn-secondary">Show All Doctors</a>
        <% } %>
      </section>
    <% } %>
  </main>
</body>
</html>
