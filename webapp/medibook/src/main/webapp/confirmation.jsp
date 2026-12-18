<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.Locale" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%@ page import="org.json.JSONException" %>
<%@ page import="org.json.JSONObject" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");

    JSONObject booking = null;
    Object bookingJsonAttr = request.getAttribute("bookingJson");
    if (bookingJsonAttr instanceof JSONObject) {
        booking = (JSONObject) bookingJsonAttr;
    } else {
        Object bookingResultAttr = request.getAttribute("bookingResult");
        if (bookingResultAttr instanceof JSONObject) {
            booking = (JSONObject) bookingResultAttr;
        } else if (bookingResultAttr instanceof String) {
            String raw = ((String) bookingResultAttr).trim();
            if (!raw.isEmpty()) {
                try {
                    booking = new JSONObject(raw);
                } catch (JSONException ignored) {
                    booking = null;
                }
            }
        }
    }

    int appointmentId = 0;
    String appointmentStatus = "CONFIRMED";
    String doctorName = "";
    String room = "";
    String slotDate = "";
    String startTime = "";
    double totalToPay = 0.0;
    boolean hasBookingFee = false;
    double bookingFee = 0.0;
    boolean hasInsuranceCovered = false;
    double insuranceCovered = 0.0;
    String notificationStatus = "UNKNOWN";

    if (booking != null) {
        appointmentId = booking.optInt("appointment_id", 0);
        appointmentStatus = booking.optString("status", "CONFIRMED");

        JSONObject doctorObj = booking.optJSONObject("doctor");
        if (doctorObj != null) {
            doctorName = doctorObj.isNull("name") ? "" : doctorObj.optString("name", "");
            room = doctorObj.isNull("room") ? "" : doctorObj.optString("room", "");
        }
        if (doctorName.isBlank()) {
            doctorName = booking.optString("doctor_name", "");
        }
        if (room.isBlank()) {
            room = booking.optString("room", "");
        }

        JSONObject slotObj = booking.optJSONObject("slot");
        if (slotObj != null) {
            slotDate = slotObj.isNull("slot_date") ? "" : slotObj.optString("slot_date", "");
            startTime = slotObj.isNull("start_time") ? "" : slotObj.optString("start_time", "");
        }
        if (slotDate.isBlank()) {
            slotDate = booking.optString("slot_date", "");
        }
        if (startTime.isBlank()) {
            startTime = booking.optString("start_time", "");
        }

        JSONObject invoiceObj = booking.optJSONObject("invoice");
        if (invoiceObj != null) {
            totalToPay = invoiceObj.optDouble("total", 0.0);
            if (invoiceObj.has("booking_fee") && !invoiceObj.isNull("booking_fee")) {
                hasBookingFee = true;
                bookingFee = invoiceObj.optDouble("booking_fee", 0.0);
            }
            if (invoiceObj.has("insurance_covered") && !invoiceObj.isNull("insurance_covered")) {
                hasInsuranceCovered = true;
                insuranceCovered = invoiceObj.optDouble("insurance_covered", 0.0);
            }
        } else {
            totalToPay = booking.optDouble("total", 0.0);
        }

        notificationStatus = booking.optString("notification", booking.optString("notification_status", "UNKNOWN"));
    }

    String appointmentNumberText = appointmentId > 0 ? "#" + appointmentId : "—";
    String doctorDisplay = doctorName.isBlank() ? "—" : doctorName;
    String roomDisplay = room.isBlank() ? "—" : room;
    String dateDisplay = slotDate.isBlank() ? "—" : slotDate;
    String timeDisplay = startTime.isBlank() ? "—" : startTime;
    String totalDisplay = String.format(Locale.US, "%.2f EGP", totalToPay);

    String notifClass = "status-pill-neutral";
    if ("SENT".equalsIgnoreCase(notificationStatus)) {
        notifClass = "status-pill-success";
    } else if ("FAILED".equalsIgnoreCase(notificationStatus)) {
        notifClass = "status-pill-warn";
    }
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Booking Confirmation - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=3">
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

    <% if (booking != null) { %>
      <section class="card confirmation-card">
        <div class="confirmation-header">
          <div class="confirmation-title-group">
            <span class="confirmation-icon" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="20 6 9 17 4 12"></polyline>
              </svg>
            </span>
            <div>
              <h1>Appointment Confirmed</h1>
              <p class="subtitle">Your appointment has been booked and an invoice has been issued.</p>
            </div>
          </div>
          <span class="status-pill status-pill-success"><%= HtmlUtil.escape(appointmentStatus) %></span>
        </div>

        <% if ("FAILED".equalsIgnoreCase(notificationStatus)) { %>
          <div class="alert alert-warn">
            Your appointment is confirmed, but the confirmation notification could not be sent right now.
          </div>
        <% } %>

        <dl class="meta-list confirmation-details">
          <div>
            <dt>Appointment Number</dt>
            <dd><%= HtmlUtil.escape(appointmentNumberText) %></dd>
          </div>
          <div>
            <dt>Notification Status</dt>
            <dd>
              <span class="status-pill <%= notifClass %>"><%= HtmlUtil.escape(notificationStatus) %></span>
            </dd>
          </div>
          <div>
            <dt>Doctor</dt>
            <dd><%= HtmlUtil.escape(doctorDisplay) %></dd>
          </div>
          <div>
            <dt>Room</dt>
            <dd><%= HtmlUtil.escape(roomDisplay) %></dd>
          </div>
          <div>
            <dt>Date</dt>
            <dd><%= HtmlUtil.escape(dateDisplay) %></dd>
          </div>
          <div>
            <dt>Time</dt>
            <dd><%= HtmlUtil.escape(timeDisplay) %></dd>
          </div>
        </dl>

        <div class="total-box">
          <div>
            <span class="total-label">Total to Pay</span>
            <% if (hasBookingFee || hasInsuranceCovered) { %>
              <span class="total-sub">
                <% if (hasBookingFee) { %>Includes <%= String.format(Locale.US, "%.2f", bookingFee) %> EGP booking fee<% } %>
                <% if (hasBookingFee && hasInsuranceCovered) { %> &middot; <% } %>
                <% if (hasInsuranceCovered) { %>Insurance covered: <%= String.format(Locale.US, "%.2f", insuranceCovered) %> EGP<% } %>
              </span>
            <% } %>
          </div>
          <span class="total-amount"><%= HtmlUtil.escape(totalDisplay) %></span>
        </div>

        <div class="confirmation-actions">
          <a href="<%= ctx %>/my-appointments" class="btn btn-link">View My Appointments</a>
          <a href="<%= ctx %>/doctors" class="btn-secondary">Browse Doctors</a>
        </div>
      </section>
    <% } else { %>
      <section class="card confirmation-card empty-state">
        <h1>No Booking Found</h1>
        <p class="subtitle">Please select a doctor and available time slot to book an appointment.</p>
        <a href="<%= ctx %>/doctors" class="btn btn-inline">Browse Doctors</a>
      </section>
    <% } %>
  </main>
</body>
</html>
