package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.model.Appointment;
import com.medibook.model.Doctor;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import com.medibook.util.ServletUtil;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Doctor Dashboard controller (F1): loads a doctor's appointments for a chosen date
 * and marks CONFIRMED visits as COMPLETED via the Appointment Service.
 */
@WebServlet({"/doctor-dashboard", "/doctor"})
public class DoctorDashboardServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (ServletUtil.requirePatientId(request, response) == null) {
            return;
        }

        request.setAttribute("dashboardLoaded", Boolean.TRUE);
        consumeFlashMessages(request);

        String rawDoctorId = request.getParameter("doctor_id");
        String rawDate = request.getParameter("date");
        String selectedDate = rawDate == null ? "" : rawDate.trim();

        Integer selectedDoctorId = ServletUtil.parsePositiveInt(rawDoctorId);
        boolean hasQuery = (rawDoctorId != null && !rawDoctorId.isBlank()) || !selectedDate.isEmpty();
        boolean validDate = isValidIsoDate(selectedDate);

        List<Doctor> doctors = fetchAllDoctors(request);
        Doctor selectedDoctor = findDoctorById(doctors, selectedDoctorId);

        List<Appointment> appointments = new ArrayList<>();
        boolean hasSelection = false;

        if (hasQuery) {
            if (selectedDoctorId == null || !validDate) {
                if (request.getAttribute("errorMessage") == null) {
                    request.setAttribute(
                            "errorMessage",
                            "Please select a doctor and a valid date (YYYY-MM-DD).");
                }
            } else {
                hasSelection = true;
                loadDoctorAppointments(request, selectedDoctorId, selectedDate, appointments);
                if (selectedDoctor == null) {
                    selectedDoctor = fetchSingleDoctor(selectedDoctorId);
                }
            }
        }

        request.setAttribute("doctors", doctors);
        request.setAttribute("selectedDoctor", selectedDoctor);
        request.setAttribute("selectedDoctorId", selectedDoctorId);
        request.setAttribute("selectedDate", selectedDate);
        request.setAttribute("hasSelection", hasSelection);
        request.setAttribute("appointments", appointments);
        request.getRequestDispatcher("/doctor.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (ServletUtil.requirePatientId(request, response) == null) {
            return;
        }

        Integer appointmentId = ServletUtil.parsePositiveInt(request.getParameter("appointment_id"));
        Integer doctorId = ServletUtil.parsePositiveInt(request.getParameter("doctor_id"));
        String rawDate = request.getParameter("date");
        String date = rawDate == null ? "" : rawDate.trim();
        String redirectPath = buildDashboardRedirect(doctorId, isValidIsoDate(date) ? date : "");

        if (appointmentId == null) {
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    "Invalid appointment selected.",
                    redirectPath);
            return;
        }

        try {
            ApiResponse apiRes = ApiClient.put(
                    AppConfig.APPOINTMENT_SERVICE_URL
                            + "/api/appointments/" + appointmentId + "/complete");

            if (apiRes.getStatusCode() >= 200 && apiRes.getStatusCode() < 300) {
                ServletUtil.redirectWithFlash(
                        request,
                        response,
                        "flashSuccess",
                        "Appointment #" + appointmentId + " marked as completed.",
                        redirectPath);
                return;
            }

            String fallback = apiRes.getStatusCode() >= 500
                    ? ServletUtil.SERVICE_UNAVAILABLE_MSG
                    : "Could not complete appointment #" + appointmentId + ".";
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    ApiClient.extractErrorMessage(apiRes, fallback),
                    redirectPath);
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    ServletUtil.SERVICE_UNAVAILABLE_MSG,
                    redirectPath);
        }
    }

    private static List<Doctor> fetchAllDoctors(HttpServletRequest request) {
        List<Doctor> doctors = new ArrayList<>();
        try {
            ApiResponse res = ApiClient.get(AppConfig.DOCTOR_SERVICE_URL + "/api/doctors");
            if (res.getStatusCode() == 200 && res.getJsonArray() != null) {
                JSONArray array = res.getJsonArray();
                for (int i = 0; i < array.length(); i++) {
                    doctors.add(Doctor.fromJson(array.getJSONObject(i)));
                }
            } else if (res.getStatusCode() >= 500) {
                setErrorIfAbsent(request, ServletUtil.SERVICE_UNAVAILABLE_MSG);
            } else {
                setErrorIfAbsent(
                        request,
                        ApiClient.extractErrorMessage(res, "Could not load doctors."));
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            setErrorIfAbsent(request, ServletUtil.SERVICE_UNAVAILABLE_MSG);
        }
        return doctors;
    }

    private static Doctor fetchSingleDoctor(int doctorId) {
        try {
            ApiResponse res = ApiClient.get(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
            if (res.getStatusCode() == 200 && res.getJson() != null) {
                return Doctor.fromJson(res.getJson());
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
        return null;
    }

    private static void loadDoctorAppointments(
            HttpServletRequest request,
            int doctorId,
            String date,
            List<Appointment> appointments) {
        try {
            String url = AppConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments?doctor_id=" + doctorId
                    + "&date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);

            ApiResponse apptsRes = ApiClient.get(url);
            if (apptsRes.getStatusCode() == 200 && apptsRes.getJsonArray() != null) {
                JSONArray array = apptsRes.getJsonArray();
                for (int i = 0; i < array.length(); i++) {
                    appointments.add(Appointment.fromJson(array.getJSONObject(i)));
                }
                enrichPatientNames(request, appointments);
                appointments.sort(Comparator
                        .comparing(Appointment::getStartTime)
                        .thenComparingInt(Appointment::getAppointmentId));
            } else if (apptsRes.getStatusCode() >= 500) {
                setErrorIfAbsent(request, ServletUtil.SERVICE_UNAVAILABLE_MSG);
            } else {
                setErrorIfAbsent(
                        request,
                        ApiClient.extractErrorMessage(
                                apptsRes,
                                "Could not load appointments for the selected doctor and date."));
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            setErrorIfAbsent(request, ServletUtil.SERVICE_UNAVAILABLE_MSG);
        }
    }

    private static void enrichPatientNames(
            HttpServletRequest request, List<Appointment> appointments) {
        if (appointments.isEmpty()) {
            return;
        }
        Map<Integer, String> patientNames = new HashMap<>();
        boolean patientLookupFailed = false;

        for (Appointment appt : appointments) {
            int patientId = appt.getPatientId();
            if (patientId <= 0) {
                continue;
            }
            if (!patientNames.containsKey(patientId)) {
                String resolvedName = fetchPatientName(patientId);
                if (resolvedName == null) {
                    patientLookupFailed = true;
                }
                patientNames.put(patientId, resolvedName);
            }
            String cachedName = patientNames.get(patientId);
            if (cachedName != null && !cachedName.isBlank()) {
                appt.setPatientName(cachedName);
            }
        }

        if (patientLookupFailed) {
            request.setAttribute(
                    "warningMessage",
                    "Some patient names are temporarily unavailable.");
        }
    }

    private static String fetchPatientName(int patientId) {
        try {
            ApiResponse res = ApiClient.get(
                    AppConfig.PATIENT_SERVICE_URL + "/api/patients/" + patientId);
            if (res.getStatusCode() == 200 && res.getJson() != null) {
                JSONObject json = res.getJson();
                String name = json.optString("name", "").trim();
                return name.isEmpty() ? null : name;
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
        return null;
    }

    private static Doctor findDoctorById(List<Doctor> doctors, Integer doctorId) {
        if (doctorId == null || doctors == null) {
            return null;
        }
        for (Doctor doctor : doctors) {
            if (doctor.getDoctorId() == doctorId) {
                return doctor;
            }
        }
        return null;
    }

    private static boolean isValidIsoDate(String value) {
        if (value == null || value.isBlank()) {
            return false;
        }
        try {
            LocalDate.parse(value);
            return true;
        } catch (DateTimeParseException e) {
            return false;
        }
    }

    private static String buildDashboardRedirect(Integer doctorId, String date) {
        if (doctorId == null || date.isEmpty()) {
            return "/doctor-dashboard";
        }
        return "/doctor-dashboard?doctor_id=" + doctorId
                + "&date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
    }

    private static void setErrorIfAbsent(HttpServletRequest request, String message) {
        if (request.getAttribute("errorMessage") == null && message != null && !message.isBlank()) {
            request.setAttribute("errorMessage", message);
        }
    }

    private static void consumeFlashMessages(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }
        Object flashSuccess = session.getAttribute("flashSuccess");
        if (flashSuccess != null) {
            request.setAttribute("successMessage", flashSuccess.toString());
            session.removeAttribute("flashSuccess");
        }
        Object flashError = session.getAttribute("flashError");
        if (flashError != null) {
            request.setAttribute("errorMessage", flashError.toString());
            session.removeAttribute("flashError");
        }
    }
}
