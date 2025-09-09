# Full Stack Developer Internship Demo Assignment - Payroll Management System

This project is a full-stack payroll management system built as a demo assignment for a Full Stack Developer Internship. It demonstrates skills across frontend (React + TailwindCSS), backend (FastAPI), database (Redis), and deployment (Docker & Docker Compose).

## Project Topic: Payroll Management System

### Features Implemented:

**MVP (Must-Have):**
*   ✅   **Secure Login/Signup:** User authentication with email and password.
*   ✅   **Role-Based Access Control:** Distinct Admin and Employee roles with appropriate access permissions.
*   ✅   **Admin Functionality:**
    *   Create and Update Salary Slips for employees.
    *   View all employee salary slips.
*   ✅   **Employee Functionality:**
    *   Submit monthly expenses.
    *   View own salary slips.
    *   View own expense history.
*   ✅   **Dashboard:** Intuitive dashboards for both Admin and Employee roles to view relevant information (salary slips, expense history).

**Optional (Good-to-Have - All Implemented):**
*   ✅   **Charts for Salary & Expense History:** Visualizations for better insights into financial data.
*   ✅   **Expense Approval/Rejection Workflow:** Admin users can review, approve, or reject submitted employee expenses.
*   ✅   **Notifications (In-App):** Real-time in-app notifications for expense status changes and new salary slip creations using Redis Pub/Sub and WebSockets.
*   ✅   **Export Salary Slips as PDF:** Employees can download their salary slips as a basic PDF document.

### Technical Stack Justification:

*   **Frontend: React (with Vite) + TailwindCSS**
    *   **React:** A leading JavaScript library for building user interfaces, chosen for its component-based architecture, efficiency, and vibrant ecosystem. Vite provides a fast development experience.
    *   **TailwindCSS:** A utility-first CSS framework that allows for rapid UI development directly in HTML/JSX. It ensures a consistent design system, minimizes custom CSS files, and simplifies responsive design, perfectly aligning with the "minimal files" requirement for the frontend.
*   **Backend: FastAPI (Python)**
    *   FastAPI is a modern, high-performance web framework for building APIs with Python. Its asynchronous capabilities, automatic data validation/serialization using Pydantic, and clear documentation make it ideal for quickly developing robust and efficient backend services for the payroll system.
*   **Database: Redis**
    *   While Redis is traditionally a key-value store primarily used for caching or real-time data, it was specifically chosen for this assignment to demonstrate adaptability and a deep understanding of data structures. For this project, Redis Hashes are used to store structured objects (users, salary slips, expenses), and Redis Sets manage relationships (e.g., linking salary slips to employees). This approach showcases the ability to creatively leverage Redis beyond its typical use cases, implementing custom indexing and retrieval mechanisms. Furthermore, Redis's Pub/Sub feature is directly utilized for real-time notifications, fulfilling a key bonus requirement.
*   **Deployment: Docker & Docker Compose**
    *   Docker containerizes the application components (FastAPI, React, Redis), ensuring a consistent and isolated environment. Docker Compose orchestrates these containers, simplifying setup, development, and deployment for both the developer and the reviewer. This demonstrates best practices in creating reproducible and portable development environments.

### Project Structure:

```
.
├── frontend/             # React application (UI)
│   ├── src/              # Source code for React app
│   │   ├── components/   # Reusable UI components
│   │   ├── context/      # React context for global state (e.g., Auth)
│   │   ├── pages/        # Page-level components (Login, Dashboard)
│   │   ├── services/     # API integration logic
│   │   ├── utils/        # Utility functions
│   │   ├── App.jsx
│   │   └── index.css
│   └── ... (other React config files)
├── backend/              # FastAPI application (API)
│   ├── main.py           # All FastAPI logic, Redis interaction, Auth, Routes, Schemas
│   ├── requirements.txt  # Python dependencies
│   └── .env.example      # Environment variables
├── Dockerfile.frontend   # Dockerfile for building the React frontend
├── Dockerfile.backend    # Dockerfile for building the FastAPI backend
├── docker-compose.yml    # Orchestrates frontend, backend, and Redis services
└── README.md             # This documentation
```

### Setup Instructions:

To get the application up and running, follow these steps:

1.  **Prerequisites:**
    *   Docker and Docker Compose installed on your system.
    *   `git` installed.

2.  **Clone the repository:**
    ```bash
    git clone <your-repo-link>
    cd <your-repo-name>
    ```

3.  **Configure Environment Variables:**
    *   **Backend:** Create a `.env` file in the `backend/` directory based on `backend/.env.example`.
        ```
        # backend/.env
        SECRET_KEY="your-super-secret-jwt-key" # IMPORTANT: Change this to a strong, random key
        REDIS_HOST="redis"
        REDIS_PORT="6379"
        ```
    *   **Frontend:** Create a `.env` file in the `frontend/` directory based on `frontend/.env.example`.
        ```
        # frontend/.env
        VITE_API_URL=http://localhost:8000 # This will be used in the browser context
        VITE_WS_URL=ws://localhost:8000/ws # WebSocket URL
        ```

4.  **Build and Run with Docker Compose:**
    Navigate to the root directory of the project (where `docker-compose.yml` is located) and run:
    ```bash
    docker-compose up --build
    ```
    This command will:
    *   Build the frontend and backend Docker images.
    *   Start a Redis container.
    *   Start the FastAPI backend container (accessible on `http://localhost:8000`).
    *   Start the React frontend container (accessible on `http://localhost:3000`).

5.  **Access the Application:**
    Open your web browser and navigate to `http://localhost:3000`.

### Demo Login:

A default admin user is automatically created on backend startup if it doesn't already exist in Redis.
You can log in with the following credentials to explore the application:

*   **Email:** `hire-me@anshumat.org`
*   **Password:** `HireMe@2025!`

This user has **Admin** privileges, allowing you to create/update salary slips and manage expenses. You can also sign up new "Employee" users to test the employee dashboard.

### How to use:

1.  **Login/Signup:** Use the demo admin credentials or register a new employee account.
2.  **Admin User:**
    *   On the dashboard, navigate to "Manage Salary Slips" to create or update salary records for any employee (using their email as identifier).
    *   Go to "Manage Expenses" to view pending expenses from employees and approve or reject them.
    *   Charts will display overall salary distribution and expense trends.
3.  **Employee User:**
    *   On the dashboard, you can submit new expenses via the "Submit Expense" form.
    *   View your "My Salary Slips" and "My Expenses" history.
    *   Download your salary slips as a PDF by clicking the "Download PDF" button next to each slip.
    *   Charts will show your personal salary and expense history.
    *   Watch for in-app notifications regarding expense status changes or new salary slips.

### Future Enhancements:

*   More robust error handling and user feedback.
*   Advanced search and filtering for salary slips and expenses.
*   User management features for admin (e.g., viewing/editing employee details).
*   Pagination for large lists of data.
*   Email notifications in addition to in-app ones.
*   Improved UI/UX for PDF templates.

---
