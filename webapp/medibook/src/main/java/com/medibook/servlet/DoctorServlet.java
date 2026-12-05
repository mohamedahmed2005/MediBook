package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.model.Doctor;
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
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;

@WebServlet("/doctors")
public class DoctorServlet extends HttpServlet {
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

        String rawSpecialty = request.getParameter("specialty");
        String specialty = rawSpecialty == null ? "" : rawSpecialty.trim();

        request.setAttribute("doctorsLoaded", Boolean.TRUE);
        request.setAttribute("selectedSpecialty", specialty);

        List<Doctor> doctors = new ArrayList<>();
        Set<String> specialties = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

        try {
            String doctorsUrl = AppConfig.DOCTOR_SERVICE_URL + "/api/doctors";
            if (!specialty.isEmpty()) {
                doctorsUrl += "?specialty=" + URLEncoder.encode(specialty, StandardCharsets.UTF_8);
            }

            ApiResponse doctorsRes = ApiClient.get(doctorsUrl);
            if (doctorsRes.getStatusCode() == 200 && doctorsRes.getJsonArray() != null) {
                doctors = parseDoctors(doctorsRes.getJsonArray());
            } else if (doctorsRes.getStatusCode() >= 500) {
                request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
            } else {
                request.setAttribute(
                        "errorMessage",
                        ApiClient.extractErrorMessage(doctorsRes, "Could not load doctors."));
            }

            if (specialty.isEmpty()) {
                collectSpecialties(doctors, specialties);
            } else {
                ApiResponse allDoctorsRes = ApiClient.get(AppConfig.DOCTOR_SERVICE_URL + "/api/doctors");
                if (allDoctorsRes.getStatusCode() == 200 && allDoctorsRes.getJsonArray() != null) {
                    collectSpecialties(parseDoctors(allDoctorsRes.getJsonArray()), specialties);
                } else {
                    collectSpecialties(doctors, specialties);
                    specialties.add(specialty);
                }
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
            if (!specialty.isEmpty()) {
                specialties.add(specialty);
            }
        }

        request.setAttribute("doctors", doctors);
        request.setAttribute("specialties", new ArrayList<>(specialties));
        request.getRequestDispatcher("/index.jsp").forward(request, response);
    }

    private static List<Doctor> parseDoctors(JSONArray array) {
        List<Doctor> list = new ArrayList<>(array.length());
        for (int i = 0; i < array.length(); i++) {
            list.add(Doctor.fromJson(array.getJSONObject(i)));
        }
        return list;
    }

    private static void collectSpecialties(List<Doctor> doctors, Set<String> specialties) {
        for (Doctor doctor : doctors) {
            if (doctor.getSpecialty() != null && !doctor.getSpecialty().isBlank()) {
                specialties.add(doctor.getSpecialty().trim());
            }
        }
    }
}
