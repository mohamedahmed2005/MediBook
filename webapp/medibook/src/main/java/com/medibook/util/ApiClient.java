package com.medibook.util;

import com.medibook.config.AppConfig;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

public final class ApiClient {
    private static final Duration TIMEOUT = Duration.ofSeconds(AppConfig.REQUEST_TIMEOUT_SECONDS);
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(TIMEOUT)
            .build();

    private ApiClient() {
    }

    public static final class ApiResponse {
        private final int statusCode;
        private final String rawBody;
        private final JSONObject json;
        private final JSONArray jsonArray;

        public ApiResponse(int statusCode, String rawBody) {
            this.statusCode = statusCode;
            this.rawBody = rawBody;
            JSONObject parsedObject = null;
            JSONArray parsedArray = null;
            if (rawBody != null && !rawBody.isBlank()) {
                String trimmed = rawBody.trim();
                try {
                    if (trimmed.startsWith("[")) {
                        parsedArray = new JSONArray(trimmed);
                    } else {
                        parsedObject = new JSONObject(trimmed);
                    }
                } catch (JSONException ignored) {
                    parsedObject = null;
                    parsedArray = null;
                }
            }
            this.json = parsedObject;
            this.jsonArray = parsedArray;
        }

        public int getStatusCode() {
            return statusCode;
        }

        public String getRawBody() {
            return rawBody;
        }

        public JSONObject getJson() {
            return json;
        }

        public JSONArray getJsonArray() {
            return jsonArray;
        }
    }

    public static ApiResponse get(String url) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(TIMEOUT)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
        return new ApiResponse(response.statusCode(), response.body());
    }

    public static ApiResponse postJson(String url, JSONObject payload) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(TIMEOUT)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(payload.toString()))
                .build();
        HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
        return new ApiResponse(response.statusCode(), response.body());
    }

    public static ApiResponse put(String url) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(TIMEOUT)
                .header("Accept", "application/json")
                .PUT(HttpRequest.BodyPublishers.noBody())
                .build();
        HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
        return new ApiResponse(response.statusCode(), response.body());
    }

    public static ApiResponse putJson(String url, JSONObject payload) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(TIMEOUT)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(payload.toString()))
                .build();
        HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
        return new ApiResponse(response.statusCode(), response.body());
    }

    public static String extractErrorMessage(ApiResponse response, String fallback) {
        if (response == null || response.getJson() == null) {
            return fallback;
        }
        JSONObject errorObj = response.getJson().optJSONObject("error");
        if (errorObj != null) {
            String message = errorObj.optString("message", "");
            if (!message.isBlank()) {
                return message;
            }
        }
        return fallback;
    }
}
