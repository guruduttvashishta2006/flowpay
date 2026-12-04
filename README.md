# FlowPay — Containerized Payment Application (3-Container Docker Architecture)

**FlowPay** is a 3-container containerized Payment Gateway solution built for the DevOps Project Assignment:

1. **`mongodb` (`mongo:7`)** — Persistent NoSQL database storing payment transactions (`paymentdb.transactions`).
2. **`payment-service` (Spring Boot 3.2.5 + Java 17)** — REST API service exposing payment processing, lookup, refund, analytics, and health endpoints.
3. **`python-gui` (Python 3.12 + Flask + Gunicorn)** — User-friendly web GUI that consumes the Payment REST APIs, displays formatted & raw JSON responses, and handles errors gracefully.

---

## Final 3-Container Architecture

```text
+-------------------+       HTTP :5000       +-------------------------+      mongodb://mongodb:27017      +-------------+
|   User Browser    | -------------------->  |  Container 3:           | --------------------------------> | Container 1 |
| http://localhost  |                        |  python-gui (Flask)     |                                   |  mongodb    |
|      :5000        |  <-- HTML / Alerts --- |  http://payment-service |  <-- Container 2:                 |  (mongo:7)  |
+-------------------+                        |         :8080           |      payment-service (Spring)     +-------------+
                                             +-------------------------+
```

---

## Project Structure

```text
containerized-payment-app/
├── docker-compose.yml          # Orchestrates mongodb, payment-service, and python-gui
├── README.md
├── payment-service/            # Spring Boot REST API + MongoDB
│   ├── Dockerfile
│   ├── pom.xml
│   └── src/
├── python-gui/                 # Python Flask GUI consuming REST APIs
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app.py
│   ├── test_app.py
│   ├── templates/index.html
│   └── static/style.css
└── mlops-fraud-scoring/        # MLOps scikit-learn Fraud Scoring pipeline & serving API
    ├── Dockerfile
    ├── src/train.py            # Training + ROC-AUC >= 0.85 quality gate
    ├── src/app.py              # Flask /predict, /metrics, /retrain, /health (:5001)
    └── tests/test_mlops.py
```

---

## Run the Complete 3-Container Stack with Docker

```bash
docker compose up --build -d
```

Verify all 3 containers are running and healthy:

```bash
docker compose ps
```

Access the services:
- **Python GUI (Main User Interface):** `http://localhost:5000`
- **Payment REST API:** `http://localhost:8080/api/payments/analytics`
- **MongoDB:** `mongodb://localhost:27017/paymentdb`

Stop all containers:

```bash
docker compose down
```

---

## Payment Service REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/payments/health` | Service & MongoDB health check |
| `POST` | `/api/payments/process` | Process a payment (`CREDIT_CARD`, `DEBIT_CARD`, `UPI`, `NET_BANKING`, `WALLET`) |
| `GET` | `/api/payments` | List transactions (supports `?status=` and `?query=`) |
| `GET` | `/api/payments/{transactionId}` | Lookup a transaction by ID |
| `POST` | `/api/payments/{transactionId}/refund` | Issue a full or partial refund |
| `GET` | `/api/payments/analytics` | Live volume, success rate, average amount, and distribution |

---

## Simulated Authorization & Error-Handling Test Cases

- **Card ending in `0000`** -> Returns `402 Payment Required` (`Insufficient Funds`)
- **UPI ID containing `invalid`** -> Returns `402 Payment Required` (`UPI VPA verification failed`)
- **Amount > `$50,000`** -> Returns `402 Payment Required` (`Authorization limit exceeded`)
- **Payment Service offline** -> Python GUI catches `ConnectionError` / `Timeout` and renders an inline status banner without crashing.

---

## Permanent Cloud Deployment (Option B: AWS EC2 via GitHub Actions)

The CI/CD pipeline in `.github/workflows/deploy.yml` runs Maven & Pytest tests, verifies `docker compose build`, and deploys all 3 containers to AWS EC2.

1. **Prepare EC2 Instance (One-time):**
   - Launch an Ubuntu or Amazon Linux EC2 instance and open inbound TCP port `5000` (Python GUI) and `8080` (Payment API, optional) in the Security Group.
   - SSH into EC2 and run `ec2-setup.sh` to install Docker and Docker Compose.
2. **Add GitHub Repository Secrets:**
   - `EC2_HOST`: Public IP or DNS of your EC2 instance
   - `EC2_USERNAME`: `ubuntu` (Ubuntu) or `ec2-user` (Amazon Linux)
   - `EC2_SSH_KEY`: Contents of your `.pem` private key
3. **Push to GitHub `main` Branch:**
   ```bash
   git remote add origin https://github.com/guruduttvashishta2006/flowpay.git
   git push -u origin main
   ```
   Once the workflow finishes, your permanent public URL is `http://<EC2_HOST>:5000`.
