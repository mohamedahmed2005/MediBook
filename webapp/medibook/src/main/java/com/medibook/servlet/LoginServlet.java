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

@WebServlet("/login")
public class LoginServlet extends HttpServlet {
    private static final String SERVICE_UNAVAILABLE_MSG =
            "This service is temporarily unavailable, please try again";

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        HttpSession session = request.getSession(false);
        if (session != null && session.getAttribute("patient_id") != null) {
            response.sendRedirect(request.getContextPath() + "/index.jsp");
            return;
        }
        request.getRequestDispatcher("/login.jsp").forward(request, response);
    }

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String email = request.getParameter("email");
        email = email == null ? "" : email.trim();
        String password = request.getParameter("password");
        if (password == null) {
            password = "";
        }

        JSONObject payload = new JSONObject();
        payload.put("email", email);
        payload.put("password", password);

        try {
            ApiResponse apiResponse = ApiClient.postJson(
                    AppConfig.PATIENT_SERVICE_URL + "/api/patients/login", payload);
            if (apiResponse.getStatusCode() == 200 && apiResponse.getJson() != null) {
                JSONObject json = apiResponse.getJson();
                HttpSession session = request.getSession(true);
                session.setAttribute("patient_id", json.getInt("patient_id"));
                session.setAttribute("patient_name", json.optString("name", "Patient"));
                response.sendRedirect(request.getContextPath() + "/index.jsp");
                return;
            }
            request.setAttribute(
                    "errorMessage",
                    ApiClient.extractErrorMessage(apiResponse, "Wrong email or password"));
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("errorMessage", SERVICE_UNAVAILABLE_MSG);
        }

        request.setAttribute("email", email);
        request.getRequestDispatcher("/login.jsp").forward(request, response);
    }
}
