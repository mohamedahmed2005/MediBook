<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List" %>
<%@ page import="java.util.Locale" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.Appointment" %>
<%@ page import="com.medibook.model.Slot" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    if (request.getAttribute("appointmentsLoaded") == null) {
        request.getRequestDispatcher("/my-appointments").forward(request, response);
        return;
    }

    String ctx = request.getContextPath();
    Object patientName = session.getAttribute("patient_name");
    String successMessage = (String) request.getAttribute("successMessage");
    String warningMessage = (String) request.getAttribute("warningMessage");
    String errorMessage = (String) request.getAttribute("errorMessage");
    Integer rescheduleAppointmentId = (Integer) request.getAttribute("rescheduleAppointmentId");
    Integer completedVisits = (Integer) request.getAttribute("completedVisits");
    String insurancePlanCode = (String) request.getAttribute("insurancePlanCode");

    @SuppressWarnings("unchecked")
    List<Appointment> appointments = (List<Appointment>) request.getAttribute("appointments");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>My Appointments - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=5">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/doctors"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <span class="nav-user">Welcome, <%= HtmlUtil.escape(patientName) %></span>
      <a href="<%= ctx %>/doctors">Doctors</a>
      <a href="<%= ctx %>/my-appointments" class="nav-active">My Appointments</a>
      <a href="<%= ctx %>/doctor-dashboard">Doctor Dashboard</a>
      <a href="<%= ctx %>/logout">Logout</a>
    </nav>
  </header>

  <main class="page-container">
    <section class="page-header">
      <div>
        <h1>My Appointments</h1>
        <p class="subtitle">
          View your bookings, reschedule confirmed slots, or cancel upcoming visits.
          <% if (completedVisits != null) { %>
            &middot; Completed visits: <strong><%= completedVisits %></strong>
          <% } %>
          <% if (insurancePlanCode != null && !insurancePlanCode.isBlank()) { %>
            &middot; Plan: <strong><%= HtmlUtil.escape(insurancePlanCode) %></strong>
          <% } %>
        </p>
      </div>
      <a href="<%= ctx %>/doctors" class="btn btn-inline">Book New Appointment</a>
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

    <% if (appointments != null && !appointments.isEmpty()) { %>
      <p class="results-summary">
        Showing <strong><%= appointments.size() %></strong> appointment<%= appointments.size() == 1 ? "" : "s" %>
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

             String doctorDisplay = !appt.getDoctorName().isEmpty()
                     ? appt.getDoctorName()
                     : "Doctor #" + appt.getDoctorId();
             String dateDisplay = !appt.getSlotDate().isEmpty()
                     ? appt.getSlotDate()
                     : "Slot #" + appt.getSlotId();
             String timeDisplay = !appt.getStartTime().isEmpty() ? appt.getStartTime() : "—";
             String roomDisplay = !appt.getDoctorRoom().isEmpty() ? appt.getDoctorRoom() : "—";
             String reasonDisplay = !appt.getReason().isEmpty() ? appt.getReason() : "—";
             boolean isConfirmed = appt.isConfirmed();
             List<Slot> availableSlots = appt.getAvailableSlots();
             String rescheduleTriggerId = "reschedule-btn-" + appt.getAppointmentId();
             String cancelTriggerId = "cancel-btn-" + appt.getAppointmentId();
        %>
          <article class="card appointment-card appointment-card-<%= HtmlUtil.escape(statusUpper.toLowerCase(Locale.US)) %>">
            <div class="appointment-card-top">
              <div>
                <div class="appointment-title-row">
                  <h2><%= HtmlUtil.escape(doctorDisplay) %></h2>
                  <% if (!appt.getDoctorSpecialty().isEmpty()) { %>
                    <span class="badge"><%= HtmlUtil.escape(appt.getDoctorSpecialty()) %></span>
                  <% } %>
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

            <% if (isConfirmed) { %>
              <div class="appointment-actions">
                <button type="button"
                        id="<%= rescheduleTriggerId %>"
                        class="btn-secondary btn-action"
                        data-appointment-id="<%= appt.getAppointmentId() %>"
                        data-doctor="<%= HtmlUtil.escape(doctorDisplay) %>"
                        data-date="<%= HtmlUtil.escape(dateDisplay) %>"
                        data-time="<%= HtmlUtil.escape(timeDisplay) %>"
                        onclick="openRescheduleModal(this)">
                  Reschedule
                </button>

                <button type="button"
                        id="<%= cancelTriggerId %>"
                        class="btn btn-danger btn-inline btn-action"
                        data-appointment-id="<%= appt.getAppointmentId() %>"
                        data-doctor="<%= HtmlUtil.escape(doctorDisplay) %>"
                        data-date="<%= HtmlUtil.escape(dateDisplay) %>"
                        data-time="<%= HtmlUtil.escape(timeDisplay) %>"
                        onclick="openCancelModal(this)">
                  Cancel
                </button>
              </div>

              <template id="reschedule-slots-<%= appt.getAppointmentId() %>">
                <% if (availableSlots != null && !availableSlots.isEmpty()) { %>
                  <option value="">-- Select available date &amp; time --</option>
                  <% for (Slot slot : availableSlots) { %>
                    <option value="<%= slot.getSlotId() %>">
                      <%= HtmlUtil.escape(slot.getSlotDate()) %> at <%= HtmlUtil.escape(slot.getStartTime()) %>
                    </option>
                  <% } %>
                <% } %>
              </template>
            <% } %>
          </article>
        <% } %>
      </section>
    <% } else if (errorMessage == null || errorMessage.isEmpty()) { %>
      <section class="card empty-state">
        <h2>No appointments yet</h2>
        <p class="subtitle">You have not booked any clinic appointments yet.</p>
        <a href="<%= ctx %>/doctors" class="btn btn-inline">Browse Doctors</a>
      </section>
    <% } %>
  </main>

  <div id="reschedule-modal-backdrop"
       class="modal-toaster-backdrop"
       role="dialog"
       aria-modal="true"
       aria-labelledby="reschedule-modal-title"
       hidden>
    <div class="modal-toaster">
      <div class="modal-toaster-header">
        <h2 id="reschedule-modal-title">Reschedule Appointment</h2>
        <button type="button"
                id="reschedule-modal-close"
                class="modal-toaster-close"
                aria-label="Close reschedule dialog"
                onclick="closeModal('reschedule-modal-backdrop')">&times;</button>
      </div>
      <p id="reschedule-modal-meta" class="modal-toaster-meta"></p>
      <form method="post" action="<%= ctx %>/reschedule" class="modal-toaster-form">
        <input type="hidden" id="reschedule-modal-appointment-id" name="appointment_id" value="">
        <div id="reschedule-modal-field" class="form-group">
          <label for="reschedule-modal-slot">Choose a new available slot</label>
          <select id="reschedule-modal-slot" name="new_slot_id" required></select>
        </div>
        <p id="reschedule-modal-empty" class="modal-toaster-body reschedule-empty" hidden></p>
        <div class="modal-toaster-actions">
          <button type="button" class="btn-secondary" onclick="closeModal('reschedule-modal-backdrop')">Close</button>
          <button type="submit" id="reschedule-modal-submit" class="btn btn-inline">Confirm Reschedule</button>
        </div>
      </form>
    </div>
  </div>

  <div id="cancel-modal-backdrop"
       class="modal-toaster-backdrop"
       role="dialog"
       aria-modal="true"
       aria-labelledby="cancel-modal-title"
       hidden>
    <div class="modal-toaster modal-toaster-danger">
      <div class="modal-toaster-header">
        <h2 id="cancel-modal-title">Cancel Appointment</h2>
        <button type="button"
                class="modal-toaster-close"
                aria-label="Close cancel dialog"
                onclick="closeModal('cancel-modal-backdrop')">&times;</button>
      </div>
      <p id="cancel-modal-meta" class="modal-toaster-meta"></p>
      <p class="modal-toaster-body">
        Are you sure you want to cancel this appointment? This action cannot be undone.
      </p>
      <form method="post" action="<%= ctx %>/cancel" class="modal-toaster-form">
        <input type="hidden" id="cancel-modal-appointment-id" name="appointment_id" value="">
        <div class="modal-toaster-actions">
          <button type="button" id="cancel-modal-keep" class="btn-secondary" onclick="closeModal('cancel-modal-backdrop')">Keep Appointment</button>
          <button type="submit" class="btn btn-danger btn-inline">Yes, Cancel Appointment</button>
        </div>
      </form>
    </div>
  </div>

  <script>
    var activeModalId = null;
    var lastModalTrigger = null;
    var closeTimer = null;

    function formatAppointmentMeta(metaEl, doctor, id, date, time) {
      metaEl.textContent = '';
      var strongTitle = document.createElement('strong');
      strongTitle.textContent = doctor + ' (#' + id + ')';
      metaEl.appendChild(strongTitle);
      metaEl.appendChild(document.createTextNode(' \u00b7 ' + date + ' at ' + time));
    }

    function openModal(backdropId, triggerEl, focusEl) {
      if (activeModalId && activeModalId !== backdropId) {
        closeModal(activeModalId, true);
      }
      if (closeTimer) {
        clearTimeout(closeTimer);
        closeTimer = null;
      }
      var backdrop = document.getElementById(backdropId);
      if (!backdrop) {
        return;
      }
      lastModalTrigger = triggerEl || null;
      activeModalId = backdropId;
      backdrop.removeAttribute('hidden');
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          backdrop.classList.add('is-open');
          if (focusEl && !focusEl.hidden) {
            focusEl.focus();
          }
        });
      });
    }

    function closeModal(backdropId, immediate) {
      var backdrop = document.getElementById(backdropId);
      if (!backdrop) {
        return;
      }
      backdrop.classList.remove('is-open');
      if (activeModalId === backdropId) {
        activeModalId = null;
      }
      var finishClose = function () {
        backdrop.setAttribute('hidden', '');
        if (lastModalTrigger && typeof lastModalTrigger.focus === 'function') {
          lastModalTrigger.focus();
          lastModalTrigger = null;
        }
      };
      if (immediate) {
        finishClose();
      } else {
        closeTimer = setTimeout(finishClose, 240);
      }
    }

    function openCancelModal(triggerEl) {
      var id = triggerEl.getAttribute('data-appointment-id') || '';
      var doctor = triggerEl.getAttribute('data-doctor') || '';
      var date = triggerEl.getAttribute('data-date') || '';
      var time = triggerEl.getAttribute('data-time') || '';

      document.getElementById('cancel-modal-appointment-id').value = id;
      formatAppointmentMeta(document.getElementById('cancel-modal-meta'), doctor, id, date, time);

      openModal('cancel-modal-backdrop', triggerEl, document.getElementById('cancel-modal-keep'));
    }

    function openRescheduleModal(triggerEl) {
      var id = triggerEl.getAttribute('data-appointment-id') || '';
      var doctor = triggerEl.getAttribute('data-doctor') || '';
      var date = triggerEl.getAttribute('data-date') || '';
      var time = triggerEl.getAttribute('data-time') || '';

      document.getElementById('reschedule-modal-appointment-id').value = id;
      formatAppointmentMeta(document.getElementById('reschedule-modal-meta'), doctor, id, date, time);

      var slotTemplate = document.getElementById('reschedule-slots-' + id);
      var slotSelect = document.getElementById('reschedule-modal-slot');
      var fieldWrap = document.getElementById('reschedule-modal-field');
      var emptyMsg = document.getElementById('reschedule-modal-empty');
      var submitBtn = document.getElementById('reschedule-modal-submit');

      slotSelect.innerHTML = '';
      var hasSlots = slotTemplate && slotTemplate.content.children.length > 0;

      if (hasSlots) {
        slotSelect.appendChild(slotTemplate.content.cloneNode(true));
        slotSelect.disabled = false;
        fieldWrap.hidden = false;
        emptyMsg.hidden = true;
        submitBtn.hidden = false;
        openModal('reschedule-modal-backdrop', triggerEl, slotSelect);
      } else {
        slotSelect.disabled = true;
        fieldWrap.hidden = true;
        emptyMsg.textContent = 'No other available slots are currently open for ' + doctor + '.';
        emptyMsg.hidden = false;
        submitBtn.hidden = true;
        openModal('reschedule-modal-backdrop', triggerEl, document.getElementById('reschedule-modal-close'));
      }
    }

    document.querySelectorAll('.modal-toaster-backdrop').forEach(function (backdrop) {
      backdrop.addEventListener('click', function (event) {
        if (event.target === backdrop) {
          closeModal(backdrop.id);
        }
      });
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && activeModalId) {
        closeModal(activeModalId);
      }
    });

    <% if (rescheduleAppointmentId != null) { %>
      document.addEventListener('DOMContentLoaded', function () {
        var autoTrigger = document.getElementById('reschedule-btn-<%= rescheduleAppointmentId %>');
        if (autoTrigger) {
          openRescheduleModal(autoTrigger);
        }
      });
    <% } %>
  </script>
</body>
</html>
