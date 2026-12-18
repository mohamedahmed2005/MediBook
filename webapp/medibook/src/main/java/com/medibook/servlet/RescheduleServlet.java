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
import org.json.JSONObject;

/**
 * Reschedules a CONFIRMED appointment to a new slot with the same doctor (F2).
 */
@WebServlet("/reschedule")
public class RescheduleServlet extends HttpServlet {

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (ServletUtil.requirePatientId(request, response) == null) {
            return;
        }

        Integer appointmentId = ServletUtil.parsePositiveInt(request.getParameter("appointment_id"));
        Integer newSlotId = ServletUtil.parsePositiveInt(request.getParameter("new_slot_id"));
        if (appointmentId == null || newSlotId == null) {
            ServletUtil.redirectWithFlash(
                    request,
                    response,
                    "flashError",
                    "Please select a valid new slot to reschedule.",
                    "/my-appointments");
            return;
        }

        JSONObject payload = new JSONObject();
        payload.put("new_slot_id", newSlotId);

        try {
            ApiResponse apiRes = ApiClient.putJson(
                    AppConfig.APPOINTMENT_SERVICE_URL
                            + "/api/appointments/" + appointmentId + "/reschedule",
                    payload);

            if (apiRes.getStatusCode() >= 200 && apiRes.getStatusCode() < 300) {
                ServletUtil.redirectWithFlash(
                        request,
                        response,
                        "flashSuccess",
                        "Appointment #" + appointmentId + " has been rescheduled.",
                        "/my-appointments");
                return;
            }

            String fallback = apiRes.getStatusCode() >= 500
                    ? ServletUtil.SERVICE_UNAVAILABLE_MSG
                    : "Could not reschedule appointment #" + appointmentId + ".";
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
