package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import com.medibook.util.ServletUtil;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

/**
 * Cancels a CONFIRMED appointment through the Appointment Service and redirects back
 * to the patient's appointments list.
 */
@WebServlet("/cancel")
public class CancelServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (ServletUtil.requirePatientId(request, response) == null) {
            return;
        }

        String rawAppointmentId = request.getParameter("appointment_id");
        if (rawAppointmentId == null || rawAppointmentId.isBlank()) {
            rawAppointmentId = request.getParameter("appointmentId");
        }

        Integer appointmentId = ServletUtil.parsePositiveInt(rawAppointmentId);
        if (appointmentId == null) {
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    "Invalid appointment selected for cancellation.",
                    "/my-appointments");
            return;
        }

        try {
            ApiResponse apiRes = ApiClient.put(
                    AppConfig.APPOINTMENT_SERVICE_URL
                            + "/api/appointments/" + appointmentId + "/cancel");

            if (apiRes.getStatusCode() >= 200 && apiRes.getStatusCode() < 300) {
                ServletUtil.redirectWithFlash(
                        request,
                        response,
                        "flashSuccess",
                        "Appointment #" + appointmentId + " has been cancelled.",
                        "/my-appointments");
                return;
            }

            String fallback = apiRes.getStatusCode() >= 500
                    ? ServletUtil.SERVICE_UNAVAILABLE_MSG
                    : "Could not cancel appointment #" + appointmentId + ".";
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    ApiClient.extractErrorMessage(apiRes, fallback),
                    "/my-appointments");
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    ServletUtil.SERVICE_UNAVAILABLE_MSG,
                    "/my-appointments");
        }
    }
}
