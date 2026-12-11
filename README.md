**English** | [Tiếng Việt](README.vi.md)

# Student Academic Results Analysis

A desktop app that helps course lecturers manage gradebooks and analyze the academic results
of each course: enter scores, calculate final grades, view statistics, draw charts and
compare with previous semesters. Each lecturer has their own account and sees only their own
data.

The full project specification is in [doc/PROJECT_SPEC_EN.md](doc/PROJECT_SPEC_EN.md)
(Vietnamese original: [doc/PROJECT_SPEC.md](doc/PROJECT_SPEC.md)). The app's interface is in
Vietnamese.

<p align="center">
  <img src="image_demo/course_gradebook_tab.png" alt="Gradebook tab" width="900">
</p>

## Features

- **Accounts**: register, sign in, edit personal information, change password.
- **Academic years, semesters, courses**: each academic year automatically has Semester 1
  and Semester 2; add, edit and delete courses in each semester.
- **Gradebook**: enter scores directly in the table or import them from Excel/CSV. Set
  weights for Attendance, Homework, Midterm and Final. The final score, letter grade,
  4-point grade and Pass/Fail result are calculated automatically. Students are sorted
  A → Z by Vietnamese name rules.
- **Data analysis**: mean, median, standard deviation, score distribution, pass rate,
  top 10, ranking, students with unusual scores, comparison with the previous time the
  course was taught.
- **Charts**: 12 charts, including 4 for the current semester and 8 comparing up to 5
  semesters.
- **Search**: find students by student ID or name across all courses, with or without
  Vietnamese accents.
- **Export**: gradebook to Excel, analysis report with charts to PDF.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="image_demo/login_screen.png" alt="Sign in" width="100%"></td>
    <td width="50%"><img src="image_demo/register_screen.png" alt="Register" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Sign in</sub></td>
    <td align="center"><sub>Lecturer registration</sub></td>
  </tr>
  <tr>
    <td><img src="image_demo/import_gradebook.png" alt="Import from file" width="100%"></td>
    <td><img src="image_demo/course_analytics_tab.png" alt="Data analysis" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Preview before importing students from an Excel file</sub></td>
    <td align="center"><sub>Data analysis tab</sub></td>
  </tr>
  <tr>
    <td><img src="image_demo/search_feature.png" alt="Search" width="100%"></td>
    <td><img src="image_demo/user_profile_screen.png" alt="Account" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Searching students across all courses</sub></td>
    <td align="center"><sub>Personal information and password change</sub></td>
  </tr>
</table>

### Charts

<p align="center">
  <img src="image_demo/course_charts_tab_1.png" alt="Statistics charts for the current semester" width="900">
  <br><sub>4 statistics charts for the current semester</sub>
</p>

<details>
<summary>Show the 8 charts comparing semesters</summary>
<br>
<p align="center">
  <img src="image_demo/course_charts_tab_2.png" alt="Comparison charts across semesters" width="900">
  <br><br>
  <img src="image_demo/course_charts_tab_3.png" alt="Trend charts across semesters" width="900">
</p>
</details>

### Export

<table>
  <tr>
    <td width="58%"><img src="image_demo/export_gradebook_excel.png" alt="Gradebook exported to Excel" width="100%"></td>
    <td width="42%"><img src="image_demo/export_analytics_charts_pdf.png" alt="PDF report" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Gradebook exported to Excel, failed students highlighted</sub></td>
    <td align="center"><sub>Analysis report with charts exported to PDF</sub></td>
  </tr>
</table>

## Tech stack

| Area | Libraries |
|---|---|
| User interface | PyQt6, PyQt6-Fluent-Widgets |
| Data processing, statistics | NumPy, Pandas |
| Charts | Matplotlib |
| Database | PostgreSQL on Supabase, via psycopg |
| Reading and writing Excel | openpyxl |
| Password hashing | argon2-cffi |
| Testing | pytest |

Exact versions are listed in [requirements.txt](requirements.txt).

## Installation

Requires **Python 3.12** on Windows. Open PowerShell in the project folder and run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The first command creates a separate Python environment in the `.venv` folder; the second
installs the libraries into it.

## Database connection

1. In Supabase, open the project, click **Connect**, choose **Session pooler** and copy the
   connection string.
2. Create a `.env` file in the project folder with one line like this, putting the real
   password in place of `PASSWORD`:

   ```text
   DATABASE_URL=postgresql://postgres.PROJECT_REF:PASSWORD@HOST:5432/postgres
   ```

   Special characters in the password must be URL-encoded: `@` becomes `%40`, `:` becomes
   `%3A`, `/` becomes `%2F`, `#` becomes `%23`, `?` becomes `%3F`.
3. Create the database tables. This command only creates missing tables, never deletes
   existing data, and prints the row count of each table:

   ```powershell
   .\.venv\Scripts\python.exe -m app.common.database_setup
   ```

The `.env` file contains your password, so do not share it. `.gitignore` already keeps it out
of GitHub.

## Running the app

```powershell
.\.venv\Scripts\python.exe main.py
```

When an error occurs, details are written to
`%LOCALAPPDATA%\Phân tích kết quả học tập\app.log`.

## How to use

1. Register an account and sign in.
2. In the left sidebar, add an academic year, choose a semester, then add a course. Click the
   course name to open it.
3. **Gradebook** tab (Bảng điểm): set the weights, add students manually or click
   **Import from file** (Nhập từ file), enter scores, then click **Save** (Lưu). Nothing is
   written to the database until you click Save.
4. The **Data analysis** (Phân tích số liệu) and **Charts** (Biểu đồ) tabs use saved data.
   They only show results when every student has all scores. To get comparisons, create the
   same course code in other semesters.
5. **Export Excel** needs a saved gradebook. **Export PDF** also needs every student to have
   all scores.
6. The **Search** page (Tìm kiếm) lists students across all courses; click a row to open that
   course.

### Grading rules

Final score = sum of (each component score × its weight), rounded to 1 decimal place. The
weights of the components in use must total 100%; components set to 0% are hidden. Weights
are locked once the course has saved scores.

| Final score | Letter grade | 4-point grade | Result |
|---|:---:|:---:|---|
| 8.5 – 10.0 | A | 4 | Pass |
| 7.0 – 8.4 | B | 3 | Pass |
| 5.5 – 6.9 | C | 2 | Pass |
| 4.0 – 5.4 | D | 1 | Pass |
| 0.0 – 3.9 | F | 0 | Fail |

### Import file format

- Accepts `.xlsx` or `.csv` files (UTF-8 encoded).
- Columns **MSSV** (student ID) and **Họ tên** (full name) are required. The columns
  **Chuyên cần** (attendance), **Bài tập** (homework), **Giữa kỳ** (midterm) and
  **Cuối kỳ** (final) are optional. Other spellings such as "Mã SV", "Họ và tên" or
  "Điểm giữa kỳ" are also recognized. If a column is detected wrongly, choose it again in the
  preview window.
- A student ID has 2 digits, 2 letters and 3 digits, for example `23NS083`.
- Scores range from 0 to 10, with either a decimal point or a decimal comma. An empty cell
  means no score yet, not 0.
- A file with errors cannot be imported; invalid cells are highlighted in red with the reason.

The [samples](samples) folder has 5 sample files of the same course across 5 semesters, for
trying out the import feature and the comparison charts.

## Project structure

Source code in `app/` is organized by feature: to change a part of the screen, open the
folder with the same name. Inside each folder, files follow one naming convention:

- `rules.py`: rules and calculations, with no user interface and no database access.
- `queries.py`: reading and writing the database.
- The other files are user interface: `*_page.py`, `*_tab.py`, `*_dialog.py`, `*_form.py`…

```text
main.py              entry point
requirements.txt     libraries to install
app/
  controller.py      opens the sign-in window, then switches to the main window
  main_window.py     main window
  sidebar.py         left sidebar
  common/            shared: reading .env, logging, database connection, table setup
  shared_ui/         shared interface parts: colors, input fields, tables, confirm dialogs
  accounts/          sign in, registration, Account page
  courses/           academic years, semesters, courses, the course page
  gradebook/         Gradebook tab: score calculation, letter grades, A → Z sorting
  importing/         importing students from Excel/CSV
  analysis/          Data analysis tab (NumPy, Pandas)
  charts/            Charts tab (Matplotlib)
  export/            Excel and PDF export
  search/            Search page
doc/                 project specification (Vietnamese and English)
image_demo/          screenshots used in this README
samples/             sample files for trying the import feature
tests/               automated tests
```

## Testing

```powershell
.\.venv\Scripts\python.exe -B -m pytest
```

`-B` stops Python from creating `__pycache__` folders in the project.

The database tests in `tests/test_database.py` only run when the `TEST_DATABASE_URL`
environment variable is set. It must point to a database used only for testing, never the
one holding real data.

## Common errors

The app shows messages in Vietnamese; the original text is given in parentheses.

| Message | What to do |
|---|---|
| No database connection string (Chưa có chuỗi kết nối cơ sở dữ liệu) | Create the `.env` file as in Database connection |
| The .env file has no password (File .env chưa có mật khẩu) | Open `.env` and replace `CHUA_DIEN` with the real password |
| The database has no tables (Cơ sở dữ liệu chưa có bảng) | Run the table setup command in step 3 of Database connection |
| Cannot open or write the file, it may be open in another program (Không mở được file / Không ghi được file) | Close the file in Excel and try again |
