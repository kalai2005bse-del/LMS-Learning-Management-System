🎓 Learning Management System (LMS)

A web-based **Learning Management System** developed using Python Django. This application helps students learn courses, access learning materials, complete daily assessments, track their learning progress, and receive course completion certificates.

📌 Project Overview

The LMS provides a centralized platform for managing online learning activities. It supports three main user roles: **Admin, Staff, and Student**.

Each role has specific functionalities to manage courses, students, learning materials, assessments, and course completion.

🚀 Key Features

👨‍💼 Admin Module
- Admin dashboard with overall statistics.
- Manage students, staff, and courses.
- Manage course enrollments.
- Monitor staff and student activities.
- Review staff-verified course completion requests.
- Generate and issue course completion certificates.
- Manage internship-related activities.

👨‍🏫 Staff Module
- Staff dashboard.
- View assigned students.
- Manage assigned student learning activities.
- Upload, edit, and delete course materials.
- Upload PDF documents and video learning materials.
- Monitor student video progress.
- Create and manage daily assessments.
- Track student assessment performance.
- Verify course completion and send requests to Admin.
- Manage internship training and project submissions.

👨‍🎓 Student Module
- Student registration and login.
- View and search available courses.
- Enroll in courses.
- Access enrolled courses and learning materials.
- Watch course videos and track learning progress.
- Complete daily assessments.
- View assessment scores and progress.
- Receive notifications.
- Manage profile details.
- View and download course completion certificates.

🎯 Course Completion Workflow

1. Student enrolls in a course.
2. Student accesses learning materials and completes videos.
3. Student completes daily assessments.
4. Staff monitors the student's learning progress.
5. Staff verifies video completion and assessment results.
6. Staff sends the verified completion request to Admin.
7. Admin reviews the request and generates the certificate.
8. Student can download the certificate from the My Certificates page.

Eligibility: Students must complete all required videos and achieve 100% in daily assessments before staff verification.

🛠️ Technologies Used

| Category | Technologies |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, Django |
| Database | SQLite / MySQL (depending on project configuration) |
| API | JSON, REST API |
| Tools | VS Code, Git, GitHub, Postman |
| Styling | Custom CSS |

📂 Project Modules

- User Authentication
- Admin Dashboard
- Staff Dashboard
- Student Dashboard
- Course Management
- Course Enrollment
- Staff Assignment
- Learning Materials
- Video Progress Tracking
- Daily Assessments
- Notifications
- Internship Management
- Course Completion Verification
- Certificate Generation

⚙️ Installation and Setup

1. Clone the Repository

```bash
git clone https://github.com/kalai2005bse-del/LMS-Learning-Management-System.git
```

2. Navigate to the Project Folder

```bash
cd LMS-Learning-Management-System
```

3. Create a Virtual Environment

```bash
python -m venv venv
```

4. Activate Virtual Environment

Windows:

```bash
venv\Scripts\activate
```

5. Install Dependencies

```bash
pip install -r requirements.txt
```

6. Apply Migrations

```bash
python manage.py migrate
```

7. Run the Development Server

```bash
python manage.py runserver
```

Open your browser and visit:

```text
http://127.0.0.1:8000/
```

📈 Project Objective

The main objective of this project is to simplify online learning management by providing a platform for course management, student progress monitoring, daily assessments, staff coordination, internship management, and automated certificate generation.

👨‍💻 Developer

Kalaiselvan S.

B.Sc. Computer Science

GitHub: [kalai2005bse-del](https://github.com/kalai2005bse-del)

---

⭐ If you find this project useful, feel free to explore the repository!
