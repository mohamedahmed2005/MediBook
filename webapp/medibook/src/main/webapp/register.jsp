<%@ page contentType="text/html; charset=UTF-8" pageEncoding="UTF-8" %>
<%@ page import="java.util.List" %>
<%@ page import="com.medibook.config.AppConfig" %>
<%@ page import="com.medibook.model.InsurancePlan" %>
<%@ page import="com.medibook.util.HtmlUtil" %>
<%
    if (request.getAttribute("plansLoaded") == null) {
        request.getRequestDispatcher("/register").forward(request, response);
        return;
    }

    String ctx = request.getContextPath();
    String errorMessage = (String) request.getAttribute("errorMessage");
    String plansWarning = (String) request.getAttribute("plansWarning");
    String nameVal = HtmlUtil.escape(request.getAttribute("name"));
    String emailVal = HtmlUtil.escape(request.getAttribute("email"));
    String phoneVal = HtmlUtil.escape(request.getAttribute("phone"));
    Object selectedPlanObj = request.getAttribute("insurance_plan_code");
    String selectedPlan = selectedPlanObj == null ? "" : selectedPlanObj.toString();

    @SuppressWarnings("unchecked")
    List<InsurancePlan> plans = (List<InsurancePlan>) request.getAttribute("plans");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Register - <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></title>
  <link rel="stylesheet" href="<%= ctx %>/css/style.css?v=2">
</head>
<body>
  <header class="topbar">
    <a class="brand" href="<%= ctx %>/index.jsp"><%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %></a>
    <nav>
      <a href="<%= ctx %>/login.jsp">Login</a>
    </nav>
  </header>

  <main class="auth-wrapper">
    <section class="card">
      <h1>Create Patient Account</h1>
      <p class="subtitle">Register to book appointments at <%= HtmlUtil.escape(AppConfig.CLINIC_NAME) %>.</p>

      <% if (errorMessage != null && !errorMessage.isEmpty()) { %>
        <div class="alert alert-error"><%= HtmlUtil.escape(errorMessage) %></div>
      <% } %>

      <% if (plansWarning != null && !plansWarning.isEmpty()) { %>
        <div class="alert alert-warn"><%= HtmlUtil.escape(plansWarning) %></div>
      <% } %>

      <form method="post" action="<%= ctx %>/register">
        <div class="form-group">
          <label for="name">Full Name</label>
          <input type="text" id="name" name="name" value="<%= nameVal %>" placeholder="Sara Ali" required>
        </div>

        <div class="form-group">
          <label for="email">Email</label>
          <input type="email" id="email" name="email" value="<%= emailVal %>" placeholder="sara@example.com" required>
        </div>

        <div class="form-group">
          <label for="phone">Phone (11 digits starting with 01)</label>
          <input type="text" id="phone" name="phone" value="<%= phoneVal %>"
                 pattern="01[0-9]{9}" maxlength="11" placeholder="01012345678" required>
        </div>

        <div class="form-group">
          <label for="password">Password (min 6 characters)</label>
          <input type="password" id="password" name="password" minlength="6" required>
        </div>

        <div class="form-group">
          <label for="insurance_plan_code">Insurance Plan (Optional)</label>
          <select id="insurance_plan_code" name="insurance_plan_code">
            <option value="">No Insurance</option>
            <% if (plans != null) {
                 for (InsurancePlan plan : plans) {
                   String code = plan.getPlanCode();
                   boolean isSelected = code.equalsIgnoreCase(selectedPlan);
            %>
              <option value="<%= HtmlUtil.escape(code) %>" <%= isSelected ? "selected" : "" %>>
                <%= HtmlUtil.escape(plan.getPlanName()) %> (<%= HtmlUtil.escape(code) %> - <%= (int) plan.getCoveragePercent() %>% up to <%= String.format("%.2f", plan.getMaxCoverage()) %> EGP)
              </option>
            <%   }
               } %>
          </select>
        </div>

        <button type="submit" class="btn">Register</button>
      </form>

      <p class="footer-link">
        Already have an account? <a href="<%= ctx %>/login.jsp">Sign in</a>
      </p>
    </section>
  </main>
</body>
</html>
