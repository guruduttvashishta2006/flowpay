package com.example.payment.repository;

import com.example.payment.model.PaymentStatus;
import com.example.payment.model.Transaction;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface TransactionRepository extends MongoRepository<Transaction, String> {

    Optional<Transaction> findByTransactionId(String transactionId);

    List<Transaction> findByStatusOrderByTimestampDesc(PaymentStatus status);

    List<Transaction> findAllByOrderByTimestampDesc();
}
