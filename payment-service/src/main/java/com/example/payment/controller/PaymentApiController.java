package com.example.payment.controller;

import com.example.payment.model.*;
import com.example.payment.service.PaymentService;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/payments")
@CrossOrigin(origins = "*")
public class PaymentApiController {

    private final PaymentService paymentService;

    public PaymentApiController(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @GetMapping("/health")
    public ResponseEntity<Map<String, Object>> health() {
        AnalyticsSummary summary = paymentService.getAnalyticsSummary();
        return ResponseEntity.ok(Map.of(
                "status", "UP",
                "database", "MongoDB",
                "totalTransactions", summary.getTotalTransactions()
        ));
    }

    @PostMapping("/process")
    public ResponseEntity<PaymentResponse> processPayment(@Valid @RequestBody PaymentRequest request) {
        PaymentResponse response = paymentService.processPayment(request);
        if (response.getStatus() == PaymentStatus.SUCCESS) {
            return ResponseEntity.status(HttpStatus.CREATED).body(response);
        }
        return ResponseEntity.status(HttpStatus.PAYMENT_REQUIRED).body(response);
    }

    @GetMapping
    public ResponseEntity<List<Transaction>> getTransactions(
            @RequestParam(required = false) PaymentStatus status,
            @RequestParam(required = false) String query) {
        return ResponseEntity.ok(paymentService.getTransactions(status, query));
    }

    @GetMapping("/{transactionId}")
    public ResponseEntity<?> getTransaction(@PathVariable String transactionId) {
        return paymentService.getTransactionByTxnId(transactionId)
                .<ResponseEntity<?>>map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.status(HttpStatus.NOT_FOUND)
                        .body(Map.of("error", "Transaction not found", "transactionId", transactionId)));
    }

    @PostMapping("/{transactionId}/refund")
    public ResponseEntity<?> refundPayment(
            @PathVariable String transactionId,
            @RequestBody(required = false) Map<String, BigDecimal> payload) {
        try {
            BigDecimal refundAmount = (payload != null && payload.containsKey("amount"))
                    ? payload.get("amount") : null;
            Transaction refunded = paymentService.refundPayment(transactionId, refundAmount);
            return ResponseEntity.ok(refunded);
        } catch (IllegalArgumentException e) {
            return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of("error", e.getMessage()));
        } catch (IllegalStateException e) {
            return ResponseEntity.status(HttpStatus.CONFLICT).body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/analytics")
    public ResponseEntity<AnalyticsSummary> getAnalytics() {
        return ResponseEntity.ok(paymentService.getAnalyticsSummary());
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, Object>> handleValidationErrors(MethodArgumentNotValidException ex) {
        Map<String, String> fieldErrors = new LinkedHashMap<>();
        ex.getBindingResult().getFieldErrors().forEach(err ->
                fieldErrors.put(err.getField(), err.getDefaultMessage()));
        return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of(
                "error", "Validation failed for payment request",
                "details", fieldErrors
        ));
    }
}
