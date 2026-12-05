package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.model.Doctor;
import com.medibook.model.Slot;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;

@WebServlet("/slots")
public class SlotServlet extends HttpServlet {
    private static final String SERVICE_UNAVAILABLE_MSG =
            "This service is temporarily unavailable, please try again";

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        HttpSession session = request.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            response.sendRedirect(request.getContextPath() + "/login.jsp");
            return;
        }

        request.setAttribute("slotsLoaded", Boolean.TRUE);

        String rawDoctorId = request.getParameter("doctor_id");
        if (rawDoctorId == null || rawDoctorId.isBlank()) {
            rawDoctorId = request.getParameter("doctorId");
        }

        Integer doctorId = parsePositiveInt(rawDoctorId);
        if (doctorId == null) {
            request.setAttribute("errorMessage", "Please select a valid doctor.");
            request.getRequestDispatcher("/slots.jsp").forward(request, response);
            return;
        }

        String rawDate = request.getParameter("date");
        String selectedDate = rawDate == null ? "" : rawDate.trim();
        request.setAttribute("selectedDate", selectedDate);

        Doctor doctor = null;
        Map<String, List<Slot>> slotsByDate = new LinkedHashMap<>();

        try {
            ApiResponse doctorRes = ApiClient.get(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
            if (doctorRes.getStatusCode() == 200 && doctorRes.getJson() != null) {
                doctor = Doctor.fromJson(doctorRes.getJson());
            } else if (doctorRes.getStatusCode() >= 500) {
                request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
            } else {
                request.setAttribute(
                        "errorMessage",
                        ApiClient.extractErrorMessage(doctorRes, "Doctor not found."));
            }

            if (doctor != null) {
                String slotsUrl = AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId + "/slots";
                if (!selectedDate.isEmpty()) {
                    slotsUrl += "?date=" + URLEncoder.encode(selectedDate, StandardCharsets.UTF_8);
                }

                ApiResponse slotsRes = ApiClient.get(slotsUrl);
                if (slotsRes.getStatusCode() == 200 && slotsRes.getJsonArray() != null) {
                    slotsByDate = groupSlotsByDate(slotsRes.getJsonArray());
                } else if (slotsRes.getStatusCode() >= 500) {
                    request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
                } else {
                    request.setAttribute(
                            "errorMessage",
                            ApiClient.extractErrorMessage(slotsRes, "Could not load available slots."));
                }
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
        }

        request.setAttribute("doctor", doctor);
        request.setAttribute("slotsByDate", slotsByDate);
        request.getRequestDispatcher("/slots.jsp").forward(request, response);
    }

    private static Integer parsePositiveInt(String raw) {
        if (raw == null) {
            return null;
        }
        String trimmed = raw.trim();
        if (trimmed.isEmpty()) {
            return null;
        }
        try {
            int val = Integer.parseInt(trimmed);
            return val > 0 ? val : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static Map<String, List<Slot>> groupSlotsByDate(JSONArray array) {
        Map<String, List<Slot>> grouped = new LinkedHashMap<>();
        for (int i = 0; i < array.length(); i++) {
            Slot slot = Slot.fromJson(array.getJSONObject(i));
            grouped.computeIfAbsent(slot.getSlotDate(), k -> new ArrayList<>()).add(slot);
        }
        return grouped;
    }
}
