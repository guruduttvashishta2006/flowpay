package com.example.payment.service;

import com.example.payment.model.*;
import com.example.payment.repository.TransactionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {

    @Mock
    private TransactionRepository transactionRepository;

    private PaymentService paymentService;

    @BeforeEach
    void setUp() {
        paymentService = new PaymentService(transactionRepository);
    }

    @Test
    void testProcessSuccessfulPayment() {
        when(transactionRepository.save(any(Transaction.class))).thenAnswer(inv -> inv.getArgument(0));

        PaymentRequest request = new PaymentRequest();
        request.setAmount(new BigDecimal("250.00"));
        request.setCurrency("USD");
        request.setPaymentMethod(PaymentMethod.CREDIT_CARD);
        request.setCustomerEmail("unit.test@example.com");
        request.setRecipientName("Stripe Merchant");
        request.setCardNumber("4111111111111111");

        PaymentResponse response = paymentService.processPayment(request);

        assertNotNull(response.getTransactionId());
        assertEquals(PaymentStatus.SUCCESS, response.getStatus());
        assertNotNull(response.getAuthorizationCode());
        assertEquals(new BigDecimal("250.00"), response.getAmount());
    }

    @Test
    void testProcessDeclinedCardPayment() {
        when(transactionRepository.save(any(Transaction.class))).thenAnswer(inv -> inv.getArgument(0));

        PaymentRequest request = new PaymentRequest();
        request.setAmount(new BigDecimal("100.00"));
        request.setCurrency("USD");
        request.setPaymentMethod(PaymentMethod.CREDIT_CARD);
        request.setCustomerEmail("decline.test@example.com");
        request.setRecipientName("Test Store");
        request.setCardNumber("4000000000000000");

        PaymentResponse response = paymentService.processPayment(request);

        assertEquals(PaymentStatus.FAILED, response.getStatus());
        assertNotNull(response.getFailureReason());
        assertTrue(response.getFailureReason().toLowerCase().contains("declined"));
    }

    @Test
    void testRefundPayment() {
        Transaction existing = new Transaction(
                "TXN-12345678", new BigDecimal("50.00"), "USD",
                PaymentMethod.UPI, PaymentStatus.SUCCESS,
                "user@example.com", "Local Store", "Coffee",
                LocalDateTime.now(), null, null
        );
        when(transactionRepository.findByTransactionId("TXN-12345678")).thenReturn(Optional.of(existing));
        when(transactionRepository.save(any(Transaction.class))).thenAnswer(inv -> inv.getArgument(0));

        Transaction refunded = paymentService.refundPayment("TXN-12345678", null);

        assertEquals(PaymentStatus.REFUNDED, refunded.getStatus());
        assertEquals(new BigDecimal("50.00"), refunded.getRefundedAmount());
    }

    @Test
    void testAnalyticsSummary() {
        Transaction t1 = new Transaction("TXN-1", new BigDecimal("100.00"), "USD", PaymentMethod.CREDIT_CARD, PaymentStatus.SUCCESS, "a@b.com", "Vendor A", "D1", LocalDateTime.now(), null, null);
        Transaction t2 = new Transaction("TXN-2", new BigDecimal("200.00"), "USD", PaymentMethod.UPI, PaymentStatus.SUCCESS, "c@d.com", "Vendor B", "D2", LocalDateTime.now(), null, null);
        when(transactionRepository.findAll()).thenReturn(List.of(t1, t2));

        AnalyticsSummary summary = paymentService.getAnalyticsSummary();

        assertEquals(2, summary.getTotalTransactions());
        assertEquals(2, summary.getSuccessCount());
        assertEquals(new BigDecimal("300.00"), summary.getTotalVolume());
        assertEquals(100.0, summary.getSuccessRatePercentage());
    }
}
