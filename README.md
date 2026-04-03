# LearnHub - Learning Management System

A modern, full-featured Learning Management System (LMS) built with Flask and Python. LearnHub provides a comprehensive platform for educational institutions to manage courses, assignments, grades, and student engagement.

---

## ✨ Core Features

### 👨‍🎓 Student Features
- **Dashboard** - Personalized overview with upcoming assignments, XP points, and streaks
- **Assignment Management** - View, submit, and track assignments with due dates
- **Grade Tracking** - View grades by subject with overall averages and letter grades
- **Class Enrollment** - Browse and access enrolled classes with assignments and announcements
- **Messaging** - Communicate with teachers and classmates

### 👩‍🏫 Teacher Features
- **Assignment Creation** - Create, publish, and manage assignments with rich descriptions
- **Gradebook** - Track and grade student submissions with feedback
- **Class Management** - Manage classes, view rosters, and post announcements
- **Student Analytics** - View submission stats and grading progress
- **Dashboard** - Overview of classes, pending grades, and recent submissions

### 👨‍👩‍👧 Parent Features
- **Child Monitoring** - View linked children's grades and progress
- **Assignment Oversight** - Track upcoming assignments and deadlines
- **Grade Reports** - Access comprehensive grade reports by subject

### 🛠 Admin Features
- **User Management** - Create and manage users (students, teachers, parents)
- **Class Administration** - Create and manage classes, enrollments
- **System Settings** - Configure badges, system-wide settings
- **Reports** - Generate and view system reports

### 🎮 Gamification
- **XP Points** - Earn points for completing assignments
- **Badges** - Unlock achievement badges for milestones
- **Streaks** - Maintain daily activity streaks
- **Leaderboards** - Compete with classmates

---

## 🏗️ Tech Stack

| Component | Technology |
|-----------|------------|
| **Backend** | Python 3.12, Flask 3.x |
| **Database** | SQLite (SQLAlchemy) |
| **Authentication** | Flask-Login, Flask-Bcrypt |
| **Forms** | WTForms, Flask-WTF |
| **Frontend** | HTML5, CSS3, JavaScript |
| **Migration** | Flask-Migrate (Alembic) |

---

## 📋 Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

---

## 🚀 Installation

### 1. Clone the Repository
```bash
git clone https://github.com/umairbabur/Learning-Management-System.git
cd Learning-Management-System/lms
```

### 2. Create Virtual Environment
```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Initialize Database
```bash
# Create database tables
flask init-db

# Or run the app and tables will be created automatically
python run.py
```

### 5. Run the Application
```bash
python run.py
```

The application will start at `http://localhost:5000`

---

## 🔐 Demo Accounts

After running `flask init-db`, you can login with:

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@demo.com | admin123 |
| Teacher | teacher@demo.com | teacher123 |
| Student | student@demo.com | student123 |

---

## 📁 Project Structure

```
lms/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── config.py            # Configuration settings
│   ├── models/              # Database models
│   │   ├── user.py          # User, Student, Teacher, Parent
│   │   ├── academic.py      # Class, Enrollment, Subject, Term
│   │   ├── grades.py        # Assignment, Submission, Grade
│   │   ├── communication.py # Messages, Announcements
│   │   └── gamification.py  # Badges, Streaks, Points
│   ├── routes/              # Flask blueprints/routes
│   │   ├── auth.py          # Authentication routes
│   │   ├── dashboard.py     # Dashboard routes
│   │   ├── assignments.py   # Assignment management
│   │   ├── grades.py        # Grade tracking
│   │   ├── classes.py       # Class management
│   │   ├── messages.py      # Messaging system
│   │   ├── admin.py         # Admin functions
│   │   └── main.py          # Public pages
│   ├── static/              # CSS and JavaScript
│   │   ├── css/base.css     # Main stylesheet
│   │   └── js/base.js       # Frontend scripts
│   └── templates/           # Jinja2 templates
│       ├── base.html        # Base template
│       ├── auth/            # Login, register templates
│       ├── dashboard/       # Dashboard templates
│       ├── assignments/     # Assignment pages
│       ├── grades/          # Grade pages
│       ├── classes/         # Class pages
│       ├── messages/        # Message pages
│       ├── admin/           # Admin pages
│       └── main/            # Public pages
├── migrations/              # Database migrations
├── run.py                   # Application entry point
├── config.py                # Config module
└── requirements.txt         # Python dependencies
```

---

## 🔧 Configuration

### Environment Variables
Create a `.env` file in the `lms` directory:

```env
FLASK_CONFIG=development
SECRET_KEY=your-secret-key
DATABASE_URL=sqlite:///learnhub.db
```

### Configuration Options
- **Development** - `development` (default, uses SQLite)
- **Production** - `production` (set DATABASE_URL)
- **Testing** - `testing` (in-memory database)

---

## 📝 API Endpoints

The application includes a RESTful API at `/api/v1`:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/health` | GET | Health check |
| `/api/v1/auth/me` | GET | Current user info |
| `/api/v1/assignments` | GET | List assignments |
| `/api/v1/grades/me` | GET | User grades |
| `/api/v1/classes` | GET | List classes |
| `/api/v1/notifications` | GET | User notifications |

---

## 🎨 UI Features

- **Modern Design** - Clean, responsive interface using CSS variables
- **Role-based Navigation** - Different menu items based on user role
- **Flash Messages** - User feedback for actions
- **Form Validation** - Client and server-side validation
- **Responsive Layout** - Works on desktop and mobile

---

## 🔒 Security Features

- Password hashing with Bcrypt
- CSRF protection with Flask-WTF
- Session management with Flask-Login
- Role-based access control
- SQL injection prevention via SQLAlchemy

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

## 📄 License

This project is licensed under the MIT License.

---

## 📞 Support

For issues or questions, please open an issue on GitHub.

---

<p align="center">Built with ❤️ using Flask</p>