<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (session != null && session.getAttribute("patient_id") != null) {
        response.sendRedirect(request.getContextPath() + "/index.jsp");
        return;
    }

    String ctx = request.getContextPath();
    String errorMessage = (String) request.getAttribute("errorMessage");
    String emailVal = HtmlUtil.escape(request.getAttribute("email"));
    boolean justRegistered = "1".equals(request.getParameter("registered"));
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Login - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=2">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/index.jsp"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <a href="<%= ctx %>/register">Register</a>
    </nav>
  </header>

  <main class="auth-wrapper">
    <section class="card">
      <h1>Patient Login</h1>
      <p class="subtitle">Sign in to manage your clinic appointments.</p>

      <% if (justRegistered) { %>
        <div class="alert alert-success">Account created successfully. Please log in.</div>
      <% } %>

      <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
        <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
      <% } %>

      <form method="post" action="<%= ctx %>/login">
        <div class="form-group">
          <label for="email">Email</label>
          <input type="email" id="email" name="email" value="<%= emailVal %>" placeholder="sara@example.com" required>
        </div>

        <div class="form-group">
          <label for="password">Password</label>
          <input type="password" id="password" name="password" required>
        </div>

        <button type="submit" class="btn">Login</button>
      </form>

      <p class="footer-link">
        New patient? <a href="<%= ctx %>/register">Create an account</a>
      </p>
    </section>
  </main>
</body>
</html>
