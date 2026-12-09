# Local Farmer Market and Information System

A complete, full-stack agricultural marketplace connecting local farmers directly with customers. Built with **HTML5, CSS3, JavaScript (Fetch API)**, **Python Flask**, **SQLite**, **SMTP Email**, and **Google Gemini AI**.

---

## Key Features

- **Home Page (`frontend/index.html`)**: Hero banner, About Us, 6 Featured Categories, Featured Products, Why Choose Us, 7-Step How It Works, Farmer & Customer Benefits, Verified Farmers showcase, Contact Us form, and Footer.
- **Three Role-Based Portals**:
  - **Admin Module (12 pages)**: Login, Dashboard (KPIs + Monthly Sales & Category Charts), Farmer Approvals, Manage Farmers, Manage Customers, Manage Products, Manage Categories, Manage Orders, Manage Deliveries, Reports & Analytics, Admin Profile, and System Settings.
  - **Farmer Module (9 pages)**: Registration, Login, Dashboard, Add Product (with image upload + Gemini AI Price & Demand Advisor), My Products, Edit Product, Customer Orders, Sales Information & AI Forecasting, and Farmer Profile.
  - **Customer Module (9 pages)**: Registration, Login, Dashboard, Online Marketplace (search, category filter, price filter, sort, AI recommendations), Product Details, Shopping Cart, My Orders, Live Order Tracking, and Customer Profile.
- **Compulsory Forgot & Reset Password**: Secure SHA-256 hashed single-use reset tokens with expiration, SMTP email delivery, password strength validation, token verification, and automatic role-specific login redirection.
- **Google Gemini AI Integration**:
  1. **AI Price Prediction**: Recommends competitive unit pricing based on product type, quantity, quality, and marketplace benchmarks.
  2. **AI Demand Prediction**: Forecasts market demand using historical SQLite order data and seasonal context.
  3. **AI Product Recommendations**: Personalized and related product picks from customer browsing and purchase history.
- **Security**: Werkzeug password hashing, session-based authentication, strict RBAC decorators, CSRF token protection (`X-CSRF-Token`), parameterized SQLite queries, and `.env` secret management.

---

## Project Structure

```text
local-farmer-market/
├── run.py
├── README.md
├── .gitignore
├── backend/
│   ├── app.py
│   ├── run.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/db.py
│   ├── middleware/authMiddleware.py
│   ├── models/
│   ├── routes/
│   ├── services/
│   ├── ai/
│   └── utils/
├── frontend/
│   ├── index.html
│   ├── pages/{auth,admin,farmer,customer}/
│   ├── css/
│   ├── js/
│   └── images/
├── database/market.db
├── uploads/products/
└── tests/
```

---

## How to Run the Project (Step-by-Step)

### 1. Open the Project in Visual Studio Code
1. Launch **Visual Studio Code**.
2. Click **File → Open Folder...** and select the `local-farmer-market` folder.
3. Open the VS Code Integrated Terminal (**Ctrl + `**).

### 2. Create a Python Virtual Environment (Python 3.12.10 recommended)
On Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
On macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python Dependencies
```bash
pip install -r backend/requirements.txt
```

### 4. Configure Environment Variables
Copy the example environment file:
```powershell
Copy-Item backend\.env.example backend\.env
```
Open `backend/.env` and set a strong `SECRET_KEY`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD`.

### 5. Set Up SMTP Email (for Forgot Password)
In `backend/.env`, configure your SMTP provider (for example, Gmail with an App Password):
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USE_TLS=True
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-16-char-app-password
SMTP_FROM_EMAIL=your-email@gmail.com
SMTP_FROM_NAME=Local Farmer Market
RESET_TOKEN_EXPIRY_MINUTES=30
```
> Note: When using Gmail, enable 2-Step Verification on your Google Account and generate an **App Password** for `SMTP_PASSWORD`.

### 6. Configure Google Gemini API
1. Obtain an API key from Google AI Studio (`https://aistudio.google.com/`).
2. Add it to `backend/.env`:
```env
GEMINI_API_KEY=your-actual-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash
```
*(If `GEMINI_API_KEY` is omitted during offline development, the backend falls back cleanly to SQLite market-analytics estimates.)*

### 7. Initialize the SQLite Database & Initial Admin Account
Run the database initialization script:
```bash
python run.py --init-db
```
This creates `database/market.db` with all 13 core tables (+ `site_settings`), securely hashes the initial admin password from `.env` (`ADMIN_EMAIL` / `ADMIN_PASSWORD`), and seeds sample categories, verified farms, products, and sample orders.

**Default Seeded Accounts (Development):**
- **Admin**: `admin@localfarmermarket.com` / `Admin@12345` *(configured via `.env`)*
- **Approved Farmer**: `rajesh@greenvalleyfarm.com` / `Farmer@123`
- **Pending Farmer** *(for testing Approvals)*: `david@riverbendgrains.com` / `Farmer@123`
- **Customer**: `emily@example.com` / `Customer@123`

### 8. Run the Flask Application
```bash
python run.py
```
The server starts at: **http://127.0.0.1:5000**

### 9. Open in Google Chrome
Open Google Chrome and navigate to:
- **Home Page**: `http://127.0.0.1:5000`

### 10. Test Admin, Farmer, and Customer Functionalities
- **Admin**: Go to `Admin Login`, sign in, review **Farmer Approvals** (approve/reject `Riverbend Grains & Pulses`), view charts on **Dashboard**, manage **Categories**, **Products**, **Orders**, **Deliveries**, **Reports**, and **Settings**.
- **Farmer**: Go to `Farmer Login`, sign in as `rajesh@greenvalleyfarm.com`, visit **Add Product & AI**, click **Predict Optimal Price** and **Predict Market Demand**, publish a product with an image, and update statuses in **Customer Orders**.
- **Customer**: Go to `Customer Login`, sign in as `emily@example.com`, browse the **Marketplace**, filter by category/price, view **Product Details**, **Add to Cart**, place an order in **Shopping Cart**, and track it live in **Order Tracking**.

### 11. Test Forgot Password Through Email
1. On any login page, click **Forgot Password?**.
2. Enter your registered email address and submit.
3. Open the reset link sent to your email (or in local development without SMTP configured, click the development preview link).
4. Verify the token on `verify-reset-token.html`, set a strong new password on `reset-password.html`, and sign in on the redirected login page.

---

## Running Automated Tests
```bash
python -m unittest discover -s tests -v
```
