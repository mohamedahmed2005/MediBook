package com.medibook.model;

import org.json.JSONObject;

public class Slot {
    private final int slotId;
    private final int doctorId;
    private final String slotDate;
    private final String startTime;
    private final String status;

    public Slot(int slotId, int doctorId, String slotDate, String startTime, String status) {
        this.slotId = slotId;
        this.doctorId = doctorId;
        this.slotDate = slotDate;
        this.startTime = startTime;
        this.status = status;
    }

    public static Slot fromJson(JSONObject json) {
        return new Slot(
                json.getInt("slot_id"),
                json.getInt("doctor_id"),
                json.optString("slot_date", ""),
                json.optString("start_time", ""),
                json.optString("status", ""));
    }

    public int getSlotId() {
        return slotId;
    }

    public int getDoctorId() {
        return doctorId;
    }

    public String getSlotDate() {
        return slotDate;
    }

    public String getStartTime() {
        return startTime;
    }

    public String getStatus() {
        return status;
    }
}
