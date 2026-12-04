package com.medibook.model;

public class InsurancePlan {
    private final String planCode;
    private final String planName;
    private final double coveragePercent;
    private final double maxCoverage;

    public InsurancePlan(String planCode, String planName, double coveragePercent, double maxCoverage) {
        this.planCode = planCode;
        this.planName = planName;
        this.coveragePercent = coveragePercent;
        this.maxCoverage = maxCoverage;
    }

    public String getPlanCode() {
        return planCode;
    }

    public String getPlanName() {
        return planName;
    }

    public double getCoveragePercent() {
        return coveragePercent;
    }

    public double getMaxCoverage() {
        return maxCoverage;
    }
}
