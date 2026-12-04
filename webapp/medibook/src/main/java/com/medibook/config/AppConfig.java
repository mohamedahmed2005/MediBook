package com.medibook.config;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class AppConfig {
    private static final Properties PROPS = new Properties();

    static {
        try (InputStream in = AppConfig.class.getClassLoader().getResourceAsStream("config.properties")) {
            if (in != null) {
                PROPS.load(in);
            }
        } catch (IOException ignored) {
            // Fall back to default values below
        }
    }

    public static final int TEAM_NUMBER = Integer.parseInt(PROPS.getProperty("team.number", "3"));
    public static final String CLINIC_NAME = PROPS.getProperty("clinic.name", "MediBook-" + TEAM_NUMBER);
    public static final String PATIENT_SERVICE_URL = PROPS.getProperty("patient.service.url", "http://localhost:5004");
    public static final String BILLING_SERVICE_URL = PROPS.getProperty("billing.service.url", "http://localhost:5003");
    public static final String DOCTOR_SERVICE_URL = PROPS.getProperty("doctor.service.url", "http://localhost:5002");
    public static final String APPOINTMENT_SERVICE_URL = PROPS.getProperty("appointment.service.url", "http://localhost:5001");
    public static final int REQUEST_TIMEOUT_SECONDS = Integer.parseInt(PROPS.getProperty("request.timeout.seconds", "3"));

    private AppConfig() {
    }
}
