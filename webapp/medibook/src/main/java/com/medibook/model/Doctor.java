package com.medibook.model;

import org.json.JSONObject;

public class Doctor {
    private final int doctorId;
    private final String name;
    private final String specialty;
    private final double consultationFee;
    private final String room;

    public Doctor(int doctorId, String name, String specialty, double consultationFee, String room) {
        this.doctorId = doctorId;
        this.name = name;
        this.specialty = specialty;
        this.consultationFee = consultationFee;
        this.room = room;
    }

    public static Doctor fromJson(JSONObject json) {
        String room = json.isNull("room") ? "" : json.optString("room", "");
        return new Doctor(
                json.getInt("doctor_id"),
                json.optString("name", ""),
                json.optString("specialty", ""),
                json.optDouble("consultation_fee", 0.0),
                room);
    }

    public int getDoctorId() {
        return doctorId;
    }

    public String getName() {
        return name;
    }

    public String getSpecialty() {
        return specialty;
    }

    public double getConsultationFee() {
        return consultationFee;
    }

    public String getRoom() {
        return room;
    }
}
