import json
import os
from typing import Any, Dict, Optional, Tuple

import requests
from flask import Flask, Response, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-payment-gui-secret-key")

PAYMENT_API_BASE_URL = os.environ.get("PAYMENT_API_BASE_URL", "http://localhost:8080").strip().rstrip("/")
MLOPS_API_BASE_URL = os.environ.get("MLOPS_API_BASE_URL", "http://localhost:5001").strip().rstrip("/")
REQUEST_TIMEOUT_SECONDS = float(os.environ.get("API_TIMEOUT_SECONDS", "6"))


def call_payment_api(
    method: str,
    path: str,
    payload: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Any], Optional[str], int, str]:
    """
    Call the Spring Boot Payment Service REST API with graceful error handling.
    Returns: (parsed_json_or_none, friendly_error_or_none, http_status_code, full_url)
    """
    url = f"{PAYMENT_API_BASE_URL}{path}"
    try:
        resp = requests.request(
            method=method,
            url=url,
            json=payload,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        try:
            data = resp.json() if resp.content else None
        except ValueError:
            data = {"raw": resp.text}

        if resp.ok:
            return data, None, resp.status_code, url

        # Extract human-readable backend error message
        if isinstance(data, dict):
            if data.get("failureReason"):
                err_msg = data["failureReason"]
            elif data.get("details") and isinstance(data["details"], dict):
                details_str = "; ".join(f"{k}: {v}" for k, v in data["details"].items())
                err_msg = f"{data.get('error', 'Validation error')} ({details_str})"
            else:
                err_msg = data.get("error") or data.get("message") or f"API returned HTTP {resp.status_code}"
        else:
            err_msg = f"API returned HTTP {resp.status_code}"

        return data, err_msg, resp.status_code, url

    except requests.exceptions.Timeout:
        return None, f"Payment Service timed out after {REQUEST_TIMEOUT_SECONDS}s ({url}).", 504, url
    except requests.exceptions.ConnectionError:
        return (
            None,
            f"Unable to reach Payment Service at {PAYMENT_API_BASE_URL}. Ensure the payment-service container is running.",
            503,
            url,
        )
    except requests.exceptions.RequestException as exc:
        return None, f"Unexpected API communication error: {exc}", 502, url


def _store_api_trace(endpoint: str, method: str, status_code: int, payload: Any) -> None:
    session["last_api_trace"] = {
        "endpoint": endpoint,
        "method": method,
        "status_code": status_code,
        "body": json.dumps(payload, indent=2, default=str) if payload is not None else "No response body",
    }


@app.route("/", methods=["GET"])
def dashboard():
    status_filter = request.args.get("status", "").strip()
    search_query = request.args.get("query", "").strip()
    lookup_id = request.args.get("lookup_id", "").strip()

    query_params: Dict[str, str] = {}
    if status_filter:
        query_params["status"] = status_filter
    if search_query:
        query_params["query"] = search_query

    health_data, health_err, health_code, _ = call_payment_api("GET", "/api/payments/health")
    analytics_data, analytics_err, analytics_code, _ = call_payment_api("GET", "/api/payments/analytics")
    txns_data, txns_err, _, _ = call_payment_api("GET", "/api/payments", params=query_params or None)

    looked_up_txn = None
    lookup_error = None
    if lookup_id:
        looked_up_txn, lookup_err, lookup_code, lookup_url = call_payment_api(
            "GET", f"/api/payments/{lookup_id}"
        )
        _store_api_trace(lookup_url, "GET", lookup_code, looked_up_txn)
        if lookup_err:
            lookup_error = lookup_err
            looked_up_txn = None

    service_online = (health_err is None and health_code == 200) or (
        analytics_err is None and analytics_code == 200
    )
    backend_error = analytics_err or txns_err
    if not service_online and health_err:
        backend_error = health_err

    return render_template(
        "index.html",
        api_base_url=PAYMENT_API_BASE_URL,
        service_online=service_online,
        health=health_data or {},
        backend_error=backend_error,
        analytics=analytics_data or {},
        transactions=txns_data if isinstance(txns_data, list) else [],
        status_filter=status_filter,
        search_query=search_query,
        lookup_id=lookup_id,
        looked_up_txn=looked_up_txn,
        lookup_error=lookup_error,
        last_api_trace=session.get("last_api_trace"),
    )


@app.route("/pay", methods=["POST"])
def process_payment():
    raw_amount = request.form.get("amount", "").strip()
    try:
        amount = float(raw_amount)
    except ValueError:
        flash("Please enter a valid numeric amount.", "danger")
        return redirect(url_for("dashboard"))

    payload: Dict[str, Any] = {
        "amount": amount,
        "currency": request.form.get("currency", "USD").strip() or "USD",
        "paymentMethod": request.form.get("paymentMethod", "CREDIT_CARD").strip(),
        "customerEmail": request.form.get("customerEmail", "").strip(),
        "recipientName": request.form.get("recipientName", "").strip(),
        "description": request.form.get("description", "").strip(),
        "cardNumber": request.form.get("cardNumber", "").strip() or None,
        "cardHolder": request.form.get("cardHolder", "").strip() or None,
        "expiryDate": request.form.get("expiryDate", "").strip() or None,
        "cvv": request.form.get("cvv", "").strip() or None,
        "upiId": request.form.get("upiId", "").strip() or None,
        "bankName": request.form.get("bankName", "").strip() or None,
    }

    data, err, code, url = call_payment_api("POST", "/api/payments/process", payload=payload)
    _store_api_trace(url, "POST", code, data or {"error": err})

    if err:
        txn_tag = f" ({data['transactionId']})" if isinstance(data, dict) and data.get("transactionId") else ""
        flash(f"Payment not completed{txn_tag}: {err}", "warning" if code == 402 else "danger")
    else:
        txn_id = data.get("transactionId", "N/A")
        auth_code = data.get("authorizationCode", "N/A")
        flash(f"Payment SUCCESS! Transaction {txn_id} authorized ({auth_code}).", "success")

    return redirect(url_for("dashboard"))


@app.route("/refund/<transaction_id>", methods=["POST"])
def refund_payment(transaction_id: str):
    raw_refund = request.form.get("refundAmount", "").strip()
    payload: Optional[Dict[str, Any]] = None
    if raw_refund:
        try:
            payload = {"amount": float(raw_refund)}
        except ValueError:
            flash("Refund amount must be a valid number.", "danger")
            return redirect(url_for("dashboard"))

    data, err, code, url = call_payment_api(
        "POST", f"/api/payments/{transaction_id}/refund", payload=payload
    )
    _store_api_trace(url, "POST", code, data or {"error": err})

    if err:
        flash(f"Refund failed for {transaction_id}: {err}", "danger")
    else:
        flash(
            f"Transaction {transaction_id} refunded successfully (${data.get('refundedAmount', '')}).",
            "success",
        )
    return redirect(url_for("dashboard"))


@app.route("/gui-health", methods=["GET"])
def gui_health():
    return {"status": "UP", "app": "FlowPay", "service": "python-gui", "paymentApiBaseUrl": PAYMENT_API_BASE_URL}, 200


@app.route("/fraud-risk", methods=["GET"])
def fraud_risk_redirect():
    return redirect("/fraud-risk/", code=302)


@app.route("/fraud-risk/", defaults={"subpath": ""}, methods=["GET", "POST"])
@app.route("/fraud-risk/<path:subpath>", methods=["GET", "POST"])
def fraud_risk_proxy(subpath: str):
    """Proxy FlowPay MLOps Fraud Risk Scoring service under /fraud-risk/ for single-URL hosting."""
    target_url = f"{MLOPS_API_BASE_URL}/{subpath}" if subpath else f"{MLOPS_API_BASE_URL}/"
    try:
        headers = {k: v for k, v in request.headers if k.lower() not in ("host", "content-length")}
        resp = requests.request(
            method=request.method,
            url=target_url,
            headers=headers,
            data=request.get_data(),
            params=request.args,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        content_type = resp.headers.get("Content-Type", "text/html; charset=utf-8")
        return Response(resp.content, status=resp.status_code, content_type=content_type)
    except requests.exceptions.RequestException:
        return (
            {"error": f"MLOps Fraud Scoring service unreachable at {MLOPS_API_BASE_URL}"},
            503,
        )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
