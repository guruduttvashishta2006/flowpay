package com.example.payment.model;

import java.math.BigDecimal;
import java.util.Map;

public class AnalyticsSummary {

    private BigDecimal totalVolume;
    private long totalTransactions;
    private long successCount;
    private long failedCount;
    private long refundedCount;
    private double successRatePercentage;
    private BigDecimal averageTransactionAmount;
    private Map<PaymentMethod, Long> methodDistribution;

    public AnalyticsSummary() {
    }

    public AnalyticsSummary(BigDecimal totalVolume, long totalTransactions, long successCount,
                            long failedCount, long refundedCount, double successRatePercentage,
                            BigDecimal averageTransactionAmount, Map<PaymentMethod, Long> methodDistribution) {
        this.totalVolume = totalVolume;
        this.totalTransactions = totalTransactions;
        this.successCount = successCount;
        this.failedCount = failedCount;
        this.refundedCount = refundedCount;
        this.successRatePercentage = successRatePercentage;
        this.averageTransactionAmount = averageTransactionAmount;
        this.methodDistribution = methodDistribution;
    }

    public BigDecimal getTotalVolume() {
        return totalVolume;
    }

    public void setTotalVolume(BigDecimal totalVolume) {
        this.totalVolume = totalVolume;
    }

    public long getTotalTransactions() {
        return totalTransactions;
    }

    public void setTotalTransactions(long totalTransactions) {
        this.totalTransactions = totalTransactions;
    }

    public long getSuccessCount() {
        return successCount;
    }

    public void setSuccessCount(long successCount) {
        this.successCount = successCount;
    }

    public long getFailedCount() {
        return failedCount;
    }

    public void setFailedCount(long failedCount) {
        this.failedCount = failedCount;
    }

    public long getRefundedCount() {
        return refundedCount;
    }

    public void setRefundedCount(long refundedCount) {
        this.refundedCount = refundedCount;
    }

    public double getSuccessRatePercentage() {
        return successRatePercentage;
    }

    public void setSuccessRatePercentage(double successRatePercentage) {
        this.successRatePercentage = successRatePercentage;
    }

    public BigDecimal getAverageTransactionAmount() {
        return averageTransactionAmount;
    }

    public void setAverageTransactionAmount(BigDecimal averageTransactionAmount) {
        this.averageTransactionAmount = averageTransactionAmount;
    }

    public Map<PaymentMethod, Long> getMethodDistribution() {
        return methodDistribution;
    }

    public void setMethodDistribution(Map<PaymentMethod, Long> methodDistribution) {
        this.methodDistribution = methodDistribution;
    }
}
