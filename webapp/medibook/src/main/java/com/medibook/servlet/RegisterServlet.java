package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.model.InsurancePlan;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

@WebServlet("/register")
public class RegisterServlet extends HttpServlet {
    private static final String SERVICE_UNAVAILABLE_MSG =
            "This service is temporarily unavailable, please try again";

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        loadPlans(request);
        request.getRequestDispatcher("/register.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String name = trimParam(request.getParameter("name"));
        String email = trimParam(request.getParameter("email"));
        String phone = trimParam(request.getParameter("phone"));
        String password = request.getParameter("password");
        if (password == null) {
            password = "";
        }
        String planCode = trimParam(request.getParameter("insurance_plan_code"));

        JSONObject payload = new JSONObject();
        payload.put("name", name);
        payload.put("email", email);
        payload.put("phone", phone);
        payload.put("password", password);
        if (!planCode.isEmpty()) {
            payload.put("insurance_plan_code", planCode);
        }

        try {
            ApiResponse apiResponse = ApiClient.postJson(
                    AppConfig.PATIENT_SERVICE_URL + "/api/patients/register", payload);
            if (apiResponse.getStatusCode() == 201) {
                response.sendRedirect(request.getContextPath() + "/login.jsp?registered=1");
                return;
            }
            request.setAttribute(
                    "errorMessage",
                    ApiClient.extractErrorMessage(apiResponse, "Registration failed. Please check your input."));
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
        }

        preserveFormFields(request, name, email, phone, planCode);
        loadPlans(request);
        request.getRequestDispatcher("/register.jsp").forward(request, response);
    }

    private void loadPlans(HttpServletRequest request) {
        request.setAttribute("plansLoaded", Boolean.TRUE);
        List<InsurancePlan> plans = new ArrayList<>();
        try {
            ApiResponse res = ApiClient.get(AppConfig.BILLING_SERVICE_URL + "/api/billing/plans");
            if (res.getStatusCode() == 200 && res.getJson() != null) {
                JSONArray array = res.getJson().optJSONArray("plans");
                if (array != null) {
                    for (int i = 0; i < array.length(); i++) {
                        JSONObject item = array.getJSONObject(i);
                        plans.add(new InsurancePlan(
                                item.optString("plan_code", ""),
                                item.optString("plan_name", ""),
                                item.optDouble("coverage_percent", 0.0),
                                item.optDouble("max_coverage", 0.0)));
                    }
                }
            } else {
                request.setAttribute("plansWarning", "Could not load insurance plans from Billing Service.");
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("plansWarning", "Billing Service is currently unreachable; you can still register without an insurance plan.");
        }
        request.setAttribute("plans", plans);
    }

    private static void preserveFormFields(
            HttpServletRequest request, String name, String email, String phone, String planCode) {
        request.setAttribute("name", name);
        request.setAttribute("email", email);
        request.setAttribute("phone", phone);
        request.setAttribute("insurance_plan_code", planCode);
    }

    private static String trimParam(String value) {
        return value == null ? "" : value.trim();
    }
}
