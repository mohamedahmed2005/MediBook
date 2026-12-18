<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.Doctor" %>
<%@ page import="com.medibook.model.Slot" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%@ page import="org.json.JSONObject" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");
    Object patientId = session.getAttribute("patient_id");
    String errorMessage = (String) request.getAttribute("errorMessage");

    Doctor doctor = (Doctor) request.getAttribute("doctor");
    Slot slot = (Slot) request.getAttribute("slot");

    String doctorId = request.getParameter("doctor_id");
    if (doctorId == null && doctor != null) {
        doctorId = String.valueOf(doctor.getDoctorId());
    }
    String slotId = request.getParameter("slot_id");
    if (slotId == null && slot != null) {
        slotId = String.valueOf(slot.getSlotId());
    }
    String insurancePlan = request.getParameter("insurance_plan");
    if (insurancePlan == null) {
        Object attrPlan = request.getAttribute("insurancePlan");
        insurancePlan = attrPlan != null ? attrPlan.toString() : "";
    }
    String notes = request.getParameter("notes");
    if (notes == null) {
        notes = "";
    }
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Book Appointment - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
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

    <h1>Book Appointment</h1>

    <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
      <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
    <% } %>

    <section class="card" style="max-width: 640px; margin: 0 auto;">
      <div style="display: grid; gap: 1rem; margin-bottom: 1.5rem;">
        <% if (doctor != null) { %>
          <div style="display: flex; justify-content: space-between; border-bottom: 1px solid #e5e7eb; padding-bottom: 0.5rem;">
            <span style="color: #6b7280;">Doctor</span>
            <strong><%= HtmlUtil.escape(doctor.getName()) %> (<%= HtmlUtil.escape(doctor.getSpecialty()) %>)</strong>
          </div>
        <% } %>
        <% if (slot != null) { %>
          <div style="display: flex; justify-content: space-between; border-bottom: 1px solid #e5e7eb; padding-bottom: 0.5rem;">
            <span style="color: #6b7280;">Date &amp; Time</span>
            <strong><%= HtmlUtil.escape(slot.getSlotDate()) %> at <%= HtmlUtil.escape(slot.getStartTime()) %></strong>
          </div>
        <% } %>
        <%
          String planUpper = insurancePlan.trim().toUpperCase(java.util.Locale.US);
          String planBg = "#f3f4f6";
          String planColor = "#4b5563";
          String planBorder = "#d1d5db";
          if ("GOLD".equals(planUpper)) {
              planBg = "#fef3c7"; planColor = "#92400e"; planBorder = "#f59e0b";
          } else if ("SILVER".equals(planUpper)) {
              planBg = "#f1f5f9"; planColor = "#334155"; planBorder = "#94a3b8";
          } else if ("PLATINUM".equals(planUpper)) {
              planBg = "#ede9fe"; planColor = "#5b21b6"; planBorder = "#8b5cf6";
          } else if ("BRONZE".equals(planUpper)) {
              planBg = "#ffedd5"; planColor = "#9a3412"; planBorder = "#f97316";
          } else if (!planUpper.isEmpty()) {
              planBg = "#ecfdf5"; planColor = "#065f46"; planBorder = "#10b981";
          }
        %>
        <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #e5e7eb; padding-bottom: 0.5rem;">
          <span style="color: #6b7280;">Insurance Plan</span>
          <span style="background: <%= planBg %>; color: <%= planColor %>; border: 1px solid <%= planBorder %>; padding: 0.25rem 0.75rem; border-radius: 999px; font-weight: 600; font-size: 0.9rem;">
            <%= HtmlUtil.escape(insurancePlan.isEmpty() ? "No Insurance Plan" : insurancePlan) %>
          </span>
        </div>
      </div>

      <form method="post" action="<%= ctx %>/book">
        <input type="hidden" name="patient_id" value="<%= HtmlUtil.escape(patientId) %>">
        <input type="hidden" name="doctor_id" value="<%= HtmlUtil.escape(doctorId != null ? doctorId : "") %>">
        <input type="hidden" name="slot_id" value="<%= HtmlUtil.escape(slotId != null ? slotId : "") %>">
        <input type="hidden" name="insurance_plan" value="<%= HtmlUtil.escape(insurancePlan) %>">

        <%
          JSONObject quoteJson = (JSONObject) request.getAttribute("quoteJson");
          if (quoteJson != null) {
            double consultationFee = quoteJson.optDouble("consultation_fee", 0.0);
            double bookingFee = quoteJson.optDouble("booking_fee", 0.0);
            double loyaltyDiscount = quoteJson.optDouble("loyalty_discount", 0.0);
            double insuranceCovered = quoteJson.optDouble(
                    "insurance_covered",
                    quoteJson.optDouble("insurance_coverage", 0.0));
            double discountTotal = quoteJson.has("discount_amount")
                    ? quoteJson.optDouble("discount_amount", 0.0)
                    : (loyaltyDiscount + insuranceCovered);
            double totalAmount = quoteJson.has("total")
                    ? quoteJson.optDouble("total", 0.0)
                    : quoteJson.optDouble(
                            "total_amount",
                            quoteJson.optDouble(
                                    "final_amount",
                                    Math.max(0.0, consultationFee + bookingFee - discountTotal)));
        %>
        <div style="background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 8px; padding: 1rem; margin-bottom: 1.25rem;">
          <h3 style="margin-top: 0; margin-bottom: 0.75rem; font-size: 1rem; color: #111827;">Price Breakdown</h3>
          <div style="display: flex; justify-content: space-between; margin-bottom: 0.4rem;">
            <span>Consultation Fee</span>
            <span><%= String.format(java.util.Locale.US, "%.2f", consultationFee) %> EGP</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-bottom: 0.4rem;">
            <span>Booking Fee</span>
            <span><%= String.format(java.util.Locale.US, "%.2f", bookingFee) %> EGP</span>
          </div>
          <div style="display: flex; justify-content: space-between; margin-bottom: 0.6rem; color: #059669;">
            <span>Discount / Coverage</span>
            <span>-<%= String.format(java.util.Locale.US, "%.2f", discountTotal) %> EGP</span>
          </div>
          <div style="display: flex; justify-content: space-between; border-top: 1px solid #d1d5db; padding-top: 0.6rem; font-weight: 700; font-size: 1.05rem;">
            <span>Total Amount</span>
            <span><%= String.format(java.util.Locale.US, "%.2f", totalAmount) %> EGP</span>
          </div>
        </div>
        <% } %>

        <div class="form-group">
          <label for="notes">Notes (optional)</label>
          <textarea id="notes" name="notes" rows="3" style="width: 100%; padding: 0.6rem; border: 1px solid #d1d5db; border-radius: 6px; font-family: inherit;" placeholder="Reason for visit or symptoms"><%= HtmlUtil.escape(notes) %></textarea>
        </div>

        <div class="form-actions" style="margin-top: 1rem;">
          <button type="submit" class="btn btn-primary" style="width: 100%;">Confirm Booking</button>
        </div>
      </form>
    </section>
  </main>
</body>
</html>
