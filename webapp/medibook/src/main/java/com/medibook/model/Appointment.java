package com.medibook.model;

import java.util.Collections;
import java.util.List;
import org.json.JSONObject;

/**
 * View model representing a patient appointment enriched with doctor, slot, and reschedule options.
 */
public class Appointment {
    private final int appointmentId;
    private final int patientId;
    private final int doctorId;
    private final int slotId;
    private final String reason;
    private final String status;
    private final String createdAt;

    private String patientName = "";
    private String doctorName = "";
    private String doctorSpecialty = "";
    private String doctorRoom = "";
    private String slotDate = "";
    private String startTime = "";
    private List<Slot> availableSlots = Collections.emptyList();

    public Appointment(
            int appointmentId,
            int patientId,
            int doctorId,
            int slotId,
            String reason,
            String status,
            String createdAt) {
        this.appointmentId = appointmentId;
        this.patientId = patientId;
        this.doctorId = doctorId;
        this.slotId = slotId;
        this.reason = reason;
        this.status = status;
        this.createdAt = createdAt;
    }

    /**
     * Builds an Appointment from the JSON payload returned by Patient / Appointment services.
     */
    public static Appointment fromJson(JSONObject json) {
        String reason = json.isNull("reason") ? "" : json.optString("reason", "");
        String createdAt = json.isNull("created_at") ? "" : json.optString("created_at", "");
        Appointment appointment = new Appointment(
                json.getInt("appointment_id"),
                json.optInt("patient_id", 0),
                json.optInt("doctor_id", 0),
                json.optInt("slot_id", 0),
                reason,
                json.optString("status", ""),
                createdAt);
        if (json.has("slot_date") && !json.isNull("slot_date")) {
            appointment.setSlotDate(json.optString("slot_date", ""));
        }
        if (json.has("start_time") && !json.isNull("start_time")) {
            appointment.setStartTime(json.optString("start_time", ""));
        }
        return appointment;
    }

    public int getAppointmentId() {
        return appointmentId;
    }

    public int getPatientId() {
        return patientId;
    }

    public int getDoctorId() {
        return doctorId;
    }

    public int getSlotId() {
        return slotId;
    }

    public String getReason() {
        return reason;
    }

    public String getStatus() {
        return status;
    }

    public String getCreatedAt() {
        return createdAt;
    }

    public boolean isConfirmed() {
        return "CONFIRMED".equalsIgnoreCase(status);
    }

    public String getPatientName() {
        return patientName;
    }

    public void setPatientName(String patientName) {
        this.patientName = patientName == null ? "" : patientName;
    }

    public String getDoctorName() {
        return doctorName;
    }

    public void setDoctorName(String doctorName) {
        this.doctorName = doctorName == null ? "" : doctorName;
    }

    public String getDoctorSpecialty() {
        return doctorSpecialty;
    }

    public void setDoctorSpecialty(String doctorSpecialty) {
        this.doctorSpecialty = doctorSpecialty == null ? "" : doctorSpecialty;
    }

    public String getDoctorRoom() {
        return doctorRoom;
    }

    public void setDoctorRoom(String doctorRoom) {
        this.doctorRoom = doctorRoom == null ? "" : doctorRoom;
    }

    public String getSlotDate() {
        return slotDate;
    }

    public void setSlotDate(String slotDate) {
        this.slotDate = slotDate == null ? "" : slotDate;
    }

    public String getStartTime() {
        return startTime;
    }

    public void setStartTime(String startTime) {
        this.startTime = startTime == null ? "" : startTime;
    }

    public List<Slot> getAvailableSlots() {
        return availableSlots;
    }

    public void setAvailableSlots(List<Slot> availableSlots) {
        this.availableSlots = availableSlots == null
                ? Collections.emptyList()
                : Collections.unmodifiableList(availableSlots);
    }
}
