
package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import org.json.JSONObject;

@WebServlet("/book")
public class BookServlet extends HttpServlet {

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

        Object patientId = session.getAttribute("patient_id");
        String plan = "";
        try {
            ApiResponse patientRes = ApiClient.get(
                    AppConfig.PATIENT_SERVICE_URL + "/api/patients/" + patientId
            );
            if (patientRes.getStatusCode() >= 200 && patientRes.getStatusCode() < 300
                    && patientRes.getJson() != null) {
                JSONObject pJson = patientRes.getJson();
                plan = pJson.optString("insurance_plan_code", pJson.optString("insurance_plan", ""));
                if (plan.isEmpty() && pJson.has("patient") && !pJson.isNull("patient")) {
                    JSONObject nested = pJson.getJSONObject("patient");
                    plan = nested.optString("insurance_plan_code", nested.optString("insurance_plan", ""));
                }
                request.setAttribute("insurancePlan", plan);
            }
        } catch (IOException | InterruptedException ignored) {
            // Fall back to empty if Patient Service is unreachable
        }

        String doctorId = request.getParameter("doctor_id");
        if (doctorId != null && !doctorId.isBlank()) {
            try {
                JSONObject quotePayload = new JSONObject();
                quotePayload.put("patient_id", parseIntOrZero(patientId.toString()));
                quotePayload.put("doctor_id", parseIntOrZero(doctorId));
                if (!plan.isEmpty()) {
                    quotePayload.put("insurance_plan", plan);
                }
                ApiResponse quoteRes = ApiClient.postJson(
                        AppConfig.BILLING_SERVICE_URL + "/api/billing/quote",
                        quotePayload
                );
                if (quoteRes.getStatusCode() >= 200 && quoteRes.getStatusCode() < 300
                        && quoteRes.getJson() != null) {
                    request.setAttribute("quoteJson", quoteRes.getJson());
                }
            } catch (IOException | InterruptedException ignored) {
                // Quote preview is optional if Billing Service is unreachable
            }
        }

        request.getRequestDispatcher("/book.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        HttpSession session = request.getSession(false);

        if (session == null || session.getAttribute("patient_id") == null) {
            response.sendRedirect(request.getContextPath() + "/login.jsp");
            return;
        }

        String doctorId = request.getParameter("doctor_id");
        String slotId = request.getParameter("slot_id");
        String insurancePlan = request.getParameter("insurance_plan");
        String reason = request.getParameter("reason");
        if (reason == null || reason.isBlank()) {
            reason = request.getParameter("notes");
        }
        if (reason == null || reason.isBlank()) {
            reason = "General consultation";
        } else {
            reason = reason.trim();
            if (reason.length() > 255) {
                reason = reason.substring(0, 255);
            }
        }

        Object patientId = session.getAttribute("patient_id");

        JSONObject payload = new JSONObject();
        payload.put("patient_id", parseIntOrZero(patientId != null ? patientId.toString() : null));
        payload.put("doctor_id", parseIntOrZero(doctorId));
        payload.put("slot_id", parseIntOrZero(slotId));
        payload.put("reason", reason);

        if (insurancePlan != null && !insurancePlan.isBlank()) {
            payload.put("insurance_plan", insurancePlan.trim());
        }

        try {
            ApiResponse apiRes = ApiClient.postJson(
                    AppConfig.APPOINTMENT_SERVICE_URL + "/api/appointments/book",
                    payload
            );

            if (apiRes.getStatusCode() >= 200 &&
                    apiRes.getStatusCode() < 300) {

                request.setAttribute("bookingResult", apiRes.getRawBody());
                if (apiRes.getJson() != null) {
                    request.setAttribute("bookingJson", apiRes.getJson());
                }
                request.getRequestDispatcher("/confirmation.jsp")
                        .forward(request, response);
                return;
            }

            request.setAttribute(
                    "errorMessage",
                    ApiClient.extractErrorMessage(
                            apiRes,
                            "Booking failed (" + apiRes.getStatusCode() + "): "
                                    + apiRes.getRawBody()
                    )
            );

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);

        } catch (IOException e) {
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
        }

        request.getRequestDispatcher("/book.jsp").forward(request, response);
    }

    private int parseIntOrZero(String value) {
        if (value == null || value.isBlank()) {
            return 0;
        }

        try {
            return Integer.parseInt(value.trim());
        } catch (NumberFormatException e) {
            return 0;
        }
    }
}
