<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" isErrorPage="true" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    String ctx = request.getContextPath();

    Object statusAttr = request.getAttribute("errorCode");
    if (statusAttr == null) {
        statusAttr = request.getAttribute("jakarta.servlet.error.status_code");
    }
    String errorCode = statusAttr != null ? String.valueOf(statusAttr) : "503";

    String errorTitle = (String) request.getAttribute("errorTitle");
    if (errorTitle == null || errorTitle.trim().isEmpty()) {
        errorTitle = "503".equals(errorCode)
                ? "Service Temporarily Unavailable"
                : "Something Went Wrong";
    }

    String errorMessage = (String) request.getAttribute("errorMessage");
    if (errorMessage == null || errorMessage.trim().isEmpty()) {
        if ("503".equals(errorCode)) {
            errorMessage = "One of the MediBook backend services is currently unavailable. Please try again in a moment.";
        } else if (exception != null && exception.getMessage() != null) {
            errorMessage = exception.getMessage();
        } else {
            errorMessage = "An unexpected error occurred while processing your request.";
        }
    }
%>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MediBook - Error <%= HtmlUtil.escape(errorCode) %></title>
    <link rel="stylesheet" href="<%= ctx %>/css/style.css">
</head>
<body>
    <header class="topbar">
        <a class="brand" href="<%= ctx %>/index.jsp">MediBook</a>
    </header>
    <main class="auth-wrapper">
        <div class="card error-card">
            <div class="error-code">HTTP <%= HtmlUtil.escape(errorCode) %></div>
            <h1 class="error-title"><%= HtmlUtil.escape(errorTitle) %></h1>
            <p class="error-message"><%= HtmlUtil.escape(errorMessage) %></p>
            <div class="error-actions">
                <button type="button" class="btn btn-secondary" onclick="history.back()">Go Back</button>
                <a class="btn btn-primary" href="<%= ctx %>/index.jsp">Back to Home</a>
            </div>
        </div>
    </main>
</body>
</html>
