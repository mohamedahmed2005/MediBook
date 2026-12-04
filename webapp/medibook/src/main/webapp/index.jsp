<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session == null || session.getAttribute("patient_id") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    String ctx = request.getContextPath();
    Object patientId = session.getAttribute("patient_id");
    Object patientName = session.getAttribute("patient_name");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Home - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/index.jsp"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <span>Welcome, <%= HtmlUtil.escape(patientName) %></span>
      <a href="<%= ctx %>/logout">Logout</a>
    </nav>
  </header>

  <main>
    <section class="card card-wide">
      <h1>Welcome to <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></h1>
      <p class="subtitle">
        Signed in as <strong><%= HtmlUtil.escape(patientName) %></strong>
        (Patient ID: <strong><%= HtmlUtil.escape(patientId) %></strong>).
      </p>
      <p>
        Authentication and session management are active. Doctors browsing (`DoctorServlet`) will appear here once the Doctor Service is connected.
      </p>
    </section>
  </main>
</body>
</html>
