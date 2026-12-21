# Student Management System

A desktop-based Student Management System developed using Python, Tkinter, and SQLite to simplify student information management, academic tracking, attendance monitoring, and report generation.

## Project Overview

The Student Management System is designed to help educational institutions manage student-related information through a simple graphical user interface. It provides organized modules for maintaining student records, managing attendance, recording marks, and generating reports.

## Features

- **Dashboard:** Overview of student management activities.
- **Student Management:** Add, view, update, and manage student records.
- **Attendance Management:** Record and monitor student attendance.
- **Marks Management:** Maintain subject-wise academic marks.
- **Reports:** Generate student and academic reports.
- **Analytics:** Analyze academic and attendance information.
- **Data Validation:** Validate user inputs to maintain data accuracy.
- **Database Integration:** Store application data using SQLite.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Tkinter | Graphical user interface |
| SQLite | Database management |
| Git | Version control |
| GitHub | Source code hosting |
| unittest | Application testing |

## Project Structure

```text
Student-Management-System/
│
├── data/
├── logs/
├── src/
│   ├── database/
│   ├── models/
│   ├── repositories/
│   ├── services/
│   ├── ui/
│   │   ├── views/
│   │   └── widgets/
│   └── utils/
│
├── tests/
├── main.py
├── requirements.txt
└── .gitignore
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/maniiii-8500/Student-Management-System.git
```

### 2. Navigate to the project directory

```bash
cd Student-Management-System
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the virtual environment

Windows:

```bash
venv\Scripts\activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the application

```bash
python main.py
```

## Running Tests

Execute the following command to run the test suite:

```bash
python -m unittest discover -s tests -v
```

## Database

The application uses SQLite for local data storage. Database initialization and schema management are handled within the database module.

## Future Enhancements

- Role-based authentication for administrators and faculty.
- Enhanced academic performance analytics.
- PDF report generation.
- Student profile management.
- Improved dashboard visualizations.

## Repository

GitHub: https://github.com/maniiii-8500/Student-Management-System

## Author

**Nagamani Dasari**

B.Tech – Artificial Intelligence and Data Science

GitHub: [maniiii-8500](https://github.com/maniiii-8500)