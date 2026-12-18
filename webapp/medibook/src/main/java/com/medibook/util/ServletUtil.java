package com.medibook.util;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

/**
 * Shared helpers for session auth, parameter parsing, and flash redirects in servlets.
 */
public final class ServletUtil {
    public static final String SERVICE_UNAVAILABLE_MSG =
            "This service is temporarily unavailable, please try again";

    private ServletUtil() {
    }

    /**
     * Returns the logged-in patient_id or redirects to login.jsp and returns null.
     */
    public static Integer requirePatientId(HttpServletRequest request, HttpServletResponse response)
            throws IOException {
        HttpSession session = request.getSession(false);
        if (session == null || session.getAttribute("patient_id") == null) {
            response.sendRedirect(request.getContextPath() + "/login.jsp");
            return null;
        }
        Integer patientId = parsePositiveInt(session.getAttribute("patient_id"));
        if (patientId == null) {
            response.sendRedirect(request.getContextPath() + "/login.jsp");
            return null;
        }
        return patientId;
    }

    /**
     * Parses a positive integer from a String or Number; returns null if invalid.
     */
    public static Integer parsePositiveInt(Object raw) {
        if (raw == null) {
            return null;
        }
        if (raw instanceof Number) {
            int val = ((Number) raw).intValue();
            return val > 0 ? val : null;
        }
        String trimmed = raw.toString().trim();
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

    /**
     * Stores a one-time flash message in session (if active) and redirects to a context-relative path.
     */
    public static void redirectWithFlash(
            HttpServletRequest request,
            HttpServletResponse response,
            String flashAttribute,
            String message,
            String contextRelativePath) throws IOException {
        HttpSession session = request.getSession(false);
        if (session != null && message != null && !message.isBlank()) {
            session.setAttribute(flashAttribute, message);
        }
        response.sendRedirect(request.getContextPath() + contextRelativePath);
    }
}
