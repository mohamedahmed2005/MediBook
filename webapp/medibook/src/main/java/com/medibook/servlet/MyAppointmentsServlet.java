package com.medibook.servlet;

import com.medibook.config.AppConfig;
import com.medibook.model.Appointment;
import com.medibook.model.Doctor;
import com.medibook.model.Slot;
import com.medibook.util.ApiClient;
import com.medibook.util.ApiClient.ApiResponse;
import com.medibook.util.ServletUtil;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Loads the logged-in patient's appointments from the Patient Service and enriches
 * them with doctor, slot, and reschedule slot options from the Doctor Service.
 */
@WebServlet({"/my-appointments", "/appointments"})
public class MyAppointmentsServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        Integer patientId = ServletUtil.requirePatientId(request, response);
        if (patientId == null) {
            return;
        }

        request.setAttribute("appointmentsLoaded", Boolean.TRUE);
        consumeFlashMessages(request);

        Integer rescheduleTarget = ServletUtil.parsePositiveInt(request.getParameter("reschedule"));
        if (rescheduleTarget != null) {
            request.setAttribute("rescheduleAppointmentId", rescheduleTarget);
        }

        List<Appointment> appointments = new ArrayList<>();

        try {
            ApiResponse patientApptsRes = ApiClient.get(
                    AppConfig.PATIENT_SERVICE_URL + "/api/patients/" + patientId + "/appointments");

            if (patientApptsRes.getStatusCode() == 200 && patientApptsRes.getJson() != null) {
                JSONObject payload = patientApptsRes.getJson();
                request.setAttribute("completedVisits", payload.optInt("completed_visits", 0));
                String planCode = payload.isNull("insurance_plan_code")
                        ? ""
                        : payload.optString("insurance_plan_code", "");
                request.setAttribute("insurancePlanCode", planCode);

                JSONArray apptArray = payload.optJSONArray("appointments");
                if (apptArray != null) {
                    for (int i = 0; i < apptArray.length(); i++) {
                        appointments.add(Appointment.fromJson(apptArray.getJSONObject(i)));
                    }
                }

                if (!appointments.isEmpty()) {
                    enrichAppointments(request, appointments);
                }
            } else if (patientApptsRes.getStatusCode() >= 500) {
                request.setAttribute("errorMessage", ServletUtil.SERVICE_UNAVAILABLE_MSG);
            } else {
                request.setAttribute(
                        "errorMessage",
                        ApiClient.extractErrorMessage(
                                patientApptsRes, "Could not load your appointments."));
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            request.setAttribute("errorMessage", ServletUtil.SERVICE_UNAVAILABLE_MSG);
        }

        request.setAttribute("appointments", appointments);
        request.getRequestDispatcher("/my-appointments.jsp").forward(request, response);
    }

    private static void consumeFlashMessages(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return;
        }
        Object flashSuccess = session.getAttribute("flashSuccess");
        if (flashSuccess != null) {
            request.setAttribute("successMessage", flashSuccess.toString());
            session.removeAttribute("flashSuccess");
        }
        Object flashError = session.getAttribute("flashError");
        if (flashError != null) {
            request.setAttribute("errorMessage", flashError.toString());
            session.removeAttribute("flashError");
        }
    }

    private static void enrichAppointments(HttpServletRequest request, List<Appointment> appointments) {
        boolean doctorServicePartialFailure = false;
        Map<Integer, Doctor> doctorsById = fetchDoctorsMap();
        if (doctorsById == null) {
            doctorsById = new HashMap<>();
            doctorServicePartialFailure = true;
        }

        Map<Integer, Slot> slotsById = new HashMap<>();
        Map<Integer, List<Slot>> availableSlotsByDoctor = new HashMap<>();

        for (Appointment appt : appointments) {
            Doctor doctor = doctorsById.get(appt.getDoctorId());
            if (doctor == null && appt.getDoctorId() > 0) {
                doctor = fetchDoctor(appt.getDoctorId());
                if (doctor != null) {
                    doctorsById.put(appt.getDoctorId(), doctor);
                }
            }
            if (doctor != null) {
                appt.setDoctorName(doctor.getName());
                appt.setDoctorSpecialty(doctor.getSpecialty());
                appt.setDoctorRoom(doctor.getRoom());
            }

            if (appt.getSlotId() > 0) {
                Slot slot = slotsById.get(appt.getSlotId());
                if (slot == null && !slotsById.containsKey(appt.getSlotId())) {
                    slot = fetchSlot(appt.getSlotId());
                    slotsById.put(appt.getSlotId(), slot);
                    if (slot == null) {
                        doctorServicePartialFailure = true;
                    }
                }
                if (slot != null) {
                    appt.setSlotDate(slot.getSlotDate());
                    appt.setStartTime(slot.getStartTime());
                }
            }

            if (appt.isConfirmed() && appt.getDoctorId() > 0) {
                List<Slot> doctorSlots = availableSlotsByDoctor.get(appt.getDoctorId());
                if (doctorSlots == null && !availableSlotsByDoctor.containsKey(appt.getDoctorId())) {
                    doctorSlots = fetchAvailableSlots(appt.getDoctorId());
                    if (doctorSlots == null) {
                        doctorServicePartialFailure = true;
                        availableSlotsByDoctor.put(appt.getDoctorId(), Collections.emptyList());
                    } else {
                        availableSlotsByDoctor.put(appt.getDoctorId(), doctorSlots);
                    }
                }
                List<Slot> candidateSlots = availableSlotsByDoctor.getOrDefault(
                        appt.getDoctorId(), Collections.emptyList());
                List<Slot> filtered = new ArrayList<>();
                for (Slot candidate : candidateSlots) {
                    if (candidate.getSlotId() != appt.getSlotId()) {
                        filtered.add(candidate);
                    }
                }
                appt.setAvailableSlots(filtered);
            }
        }

        if (doctorServicePartialFailure) {
            request.setAttribute(
                    "warningMessage",
                    "Some doctor or schedule details are temporarily unavailable.");
        }
    }

    private static Map<Integer, Doctor> fetchDoctorsMap() {
        try {
            ApiResponse res = ApiClient.get(AppConfig.DOCTOR_SERVICE_URL + "/api/doctors");
            if (res.getStatusCode() != 200 || res.getJsonArray() == null) {
                return null;
            }
            Map<Integer, Doctor> map = new HashMap<>();
            JSONArray array = res.getJsonArray();
            for (int i = 0; i < array.length(); i++) {
                Doctor doctor = Doctor.fromJson(array.getJSONObject(i));
                map.put(doctor.getDoctorId(), doctor);
            }
            return map;
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            return null;
        }
    }

    private static Doctor fetchDoctor(int doctorId) {
        try {
            ApiResponse res = ApiClient.get(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
            if (res.getStatusCode() == 200 && res.getJson() != null) {
                return Doctor.fromJson(res.getJson());
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
        return null;
    }

    private static Slot fetchSlot(int slotId) {
        try {
            ApiResponse res = ApiClient.get(AppConfig.DOCTOR_SERVICE_URL + "/api/slots/" + slotId);
            if (res.getStatusCode() == 200 && res.getJson() != null) {
                return Slot.fromJson(res.getJson());
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
        return null;
    }

    private static List<Slot> fetchAvailableSlots(int doctorId) {
        try {
            ApiResponse res = ApiClient.get(
                    AppConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId + "/slots");
            if (res.getStatusCode() == 200 && res.getJsonArray() != null) {
                JSONArray array = res.getJsonArray();
                List<Slot> slots = new ArrayList<>(array.length());
                for (int i = 0; i < array.length(); i++) {
                    slots.add(Slot.fromJson(array.getJSONObject(i)));
                }
                return slots;
            }
        } catch (IOException | InterruptedException e) {
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
        return null;
    }
}
