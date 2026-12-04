package com.example.payment.service;

import com.example.payment.model.*;
import com.example.payment.repository.TransactionRepository;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.*;

@Service
public class PaymentService {

    private final TransactionRepository transactionRepository;
    private final Random random = new Random();

    public PaymentService(TransactionRepository transactionRepository) {
        this.transactionRepository = transactionRepository;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void seedInitialData() {
        if (transactionRepository.count() == 0) {
            List<Transaction> sampleTxns = Arrays.asList(
                new Transaction("TXN-20260723-9081", new BigDecimal("149.99"), "USD", PaymentMethod.CREDIT_CARD, PaymentStatus.SUCCESS, "alex.morgan@techcorp.com", "AWS Cloud Services", "Monthly Infrastructure Billing", LocalDateTime.now().minusHours(2), null, null),
                new Transaction("TXN-20260723-8872", new BigDecimal("89.00"), "USD", PaymentMethod.UPI, PaymentStatus.SUCCESS, "sarah.connor@cyber.io", "GitHub Enterprise", "Annual Developer License", LocalDateTime.now().minusHours(5), null, null),
                new Transaction("TXN-20260722-7714", new BigDecimal("1250.00"), "USD", PaymentMethod.NET_BANKING, PaymentStatus.SUCCESS, "david.miller@fintech.org", "Stripe Connect Payout", "Vendor Settlement Payout", LocalDateTime.now().minusDays(1), null, null),
                new Transaction("TXN-20260722-6543", new BigDecimal("9999.00"), "USD", PaymentMethod.CREDIT_CARD, PaymentStatus.FAILED, "hacker.attempt@unknown.net", "Global Tech Inc", "Flagged High Risk Transaction", LocalDateTime.now().minusDays(1).minusHours(3), "Card declined: Exceeded velocity limit", null),
                new Transaction("TXN-20260721-5412", new BigDecimal("45.50"), "USD", PaymentMethod.WALLET, PaymentStatus.REFUNDED, "emily.watson@design.co", "Adobe Creative Cloud", "Pro Plan Monthly", LocalDateTime.now().minusDays(2), null, new BigDecimal("45.50")),
                new Transaction("TXN-20260720-4109", new BigDecimal("320.00"), "USD", PaymentMethod.DEBIT_CARD, PaymentStatus.SUCCESS, "robert.chen@robotics.ai", "OpenAI Platform", "API Credits Purchase", LocalDateTime.now().minusDays(3), null, null)
            );
            transactionRepository.saveAll(sampleTxns);
        }
    }

    public PaymentResponse processPayment(PaymentRequest request) {
        String txnId = "TXN-" + (10000000 + random.nextInt(89999999));
        LocalDateTime now = LocalDateTime.now();

        boolean isSuccess = true;
        String failureReason = null;

        if (request.getAmount().compareTo(new BigDecimal("50000")) > 0) {
            isSuccess = false;
            failureReason = "Transaction amount exceeds single transfer authorization limit ($50,000)";
        } else if (request.getCardNumber() != null && request.getCardNumber().trim().endsWith("0000")) {
            isSuccess = false;
            failureReason = "Card issuer declined transaction: Insufficient Funds";
        } else if (request.getUpiId() != null && request.getUpiId().toLowerCase().contains("invalid")) {
            isSuccess = false;
            failureReason = "UPI VPA handle verification failed: Address not found";
        }

        PaymentStatus status = isSuccess ? PaymentStatus.SUCCESS : PaymentStatus.FAILED;
        String authCode = isSuccess ? "AUTH-" + (100000 + random.nextInt(899999)) : null;
        String receiptUrl = isSuccess ? "/api/payments/" + txnId : null;

        Transaction txn = new Transaction(
                txnId,
                request.getAmount(),
                request.getCurrency() != null ? request.getCurrency().toUpperCase() : "USD",
                request.getPaymentMethod(),
                status,
                request.getCustomerEmail(),
                request.getRecipientName(),
                request.getDescription() != null && !request.getDescription().isBlank()
                        ? request.getDescription()
                        : "Payment to " + request.getRecipientName(),
                now,
                failureReason,
                null
        );

        transactionRepository.save(txn);

        return new PaymentResponse(
                txnId,
                txn.getAmount(),
                txn.getCurrency(),
                txn.getPaymentMethod(),
                txn.getStatus(),
                txn.getRecipientName(),
                txn.getCustomerEmail(),
                authCode,
                receiptUrl,
                failureReason,
                now
        );
    }

    public List<Transaction> getTransactions(PaymentStatus status, String query) {
        List<Transaction> base = (status != null)
                ? transactionRepository.findByStatusOrderByTimestampDesc(status)
                : transactionRepository.findAllByOrderByTimestampDesc();

        if (query == null || query.trim().isEmpty()) {
            return base;
        }
        String needle = query.trim().toLowerCase();
        return base.stream()
                .filter(t -> containsIgnoreCase(t.getTransactionId(), needle)
                        || containsIgnoreCase(t.getRecipientName(), needle)
                        || containsIgnoreCase(t.getCustomerEmail(), needle)
                        || containsIgnoreCase(t.getDescription(), needle))
                .toList();
    }

    private boolean containsIgnoreCase(String value, String needle) {
        return value != null && value.toLowerCase().contains(needle);
    }

    public Optional<Transaction> getTransactionByTxnId(String transactionId) {
        return transactionRepository.findByTransactionId(transactionId);
    }

    public Transaction refundPayment(String transactionId, BigDecimal refundAmount) {
        Transaction txn = transactionRepository.findByTransactionId(transactionId)
                .orElseThrow(() -> new IllegalArgumentException("Transaction not found: " + transactionId));

        if (txn.getStatus() != PaymentStatus.SUCCESS) {
            throw new IllegalStateException("Only SUCCESSFUL transactions can be refunded. Current status: " + txn.getStatus());
        }

        BigDecimal amountToRefund = (refundAmount != null && refundAmount.compareTo(BigDecimal.ZERO) > 0)
                ? refundAmount : txn.getAmount();

        if (amountToRefund.compareTo(txn.getAmount()) > 0) {
            throw new IllegalArgumentException("Refund amount cannot exceed original transaction amount of $" + txn.getAmount());
        }

        txn.setStatus(PaymentStatus.REFUNDED);
        txn.setRefundedAmount(amountToRefund);
        return transactionRepository.save(txn);
    }

    public AnalyticsSummary getAnalyticsSummary() {
        List<Transaction> all = transactionRepository.findAll();

        long totalTxns = all.size();
        long successCount = all.stream().filter(t -> t.getStatus() == PaymentStatus.SUCCESS).count();
        long failedCount = all.stream().filter(t -> t.getStatus() == PaymentStatus.FAILED).count();
        long refundedCount = all.stream().filter(t -> t.getStatus() == PaymentStatus.REFUNDED).count();

        BigDecimal totalVolume = all.stream()
                .filter(t -> t.getStatus() == PaymentStatus.SUCCESS || t.getStatus() == PaymentStatus.REFUNDED)
                .map(Transaction::getAmount)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        double successRate = totalTxns > 0 ? ((double) successCount / totalTxns) * 100.0 : 0.0;

        BigDecimal avgAmount = (successCount + refundedCount) > 0
                ? totalVolume.divide(BigDecimal.valueOf(successCount + refundedCount), 2, RoundingMode.HALF_UP)
                : BigDecimal.ZERO;

        Map<PaymentMethod, Long> distribution = new HashMap<>();
        for (PaymentMethod method : PaymentMethod.values()) {
            long count = all.stream().filter(t -> t.getPaymentMethod() == method).count();
            distribution.put(method, count);
        }

        return new AnalyticsSummary(
                totalVolume,
                totalTxns,
                successCount,
                failedCount,
                refundedCount,
                Math.round(successRate * 10.0) / 10.0,
                avgAmount,
                distribution
        );
    }
}
