# SPECIFICATION: STUDENT ACADEMIC RESULTS ANALYSIS APPLICATION (DESKTOP APP)

English translation of [PROJECT_SPEC.md](PROJECT_SPEC.md). The app's interface is in
Vietnamese, so on-screen texts are given with the original Vietnamese in parentheses.

## PART A. GENERAL REQUIREMENTS

### A.1. Role and way of working

- You are an expert holding three roles at once: Senior UX Designer,
  Senior UI Designer and Senior Developer.
- Build the application in stages:
  - (1) Initialize the project and create the folder structure
  - (2) Build the database, test it, connect the Python app to PostgreSQL on Supabase, accounts.
  - (3) Academic year / semester / course
  - (4) Tab 1: manual entry + score calculation + Save button
  - (5) Import
  - (6) Tab 2: analysis
  - (7) Tab 3: charts
  - (8) Search + export to Excel/PDF
- After finishing each stage, stop so I can review it before continuing.

### A.2. Topic

- A student academic results analysis application (desktop app).

### A.3. End users

- Course lecturers. Each lecturer can access only their own data.

### A.4. Direction

- Not just grade management software: it must emphasize data analysis and
  visualization of academic results, because this is where the use of Pandas,
  NumPy and Matplotlib shows most clearly.

### A.5. Required technologies

- My machine has Python 3.12.10.
- Python, with a desktop interface built in PyQt6 integrated with the
  PyQt6-Fluent-Widgets library for the application's graphical user interface (GUI).
- NumPy and Pandas for data processing, statistics and analysis.
- Matplotlib for charts.
- Connection to a PostgreSQL database on Supabase.
- Direct PostgreSQL connection: the app checks the username/password itself
  against a self-created `users` table, and the code itself filters which data
  belongs to which lecturer.

### A.6. Input data sources

1. Import of CSV/Excel files (the main source), with data validation (missing
   columns, scores out of range, duplicate student IDs, ...) and detailed error
   messages explaining why each error occurred.
   Example: "Row 14, column Midterm: value 11.5 exceeds the 10-point scale".
2. Manual entry.

### A.7. Overall flow

Academic year → Semester → Courses in each semester → Students and scores in each course
  → Analysis and Charts in each course (based on that course's student and
  score data)

## PART B. ACCOUNTS AND PERMISSIONS

### 1. Lecturer account registration

- Create a new account.
- Information: full name, email, username, password.
- Check that the username is not already taken.
- The password must be hashed before being stored in the database.

### 2. Sign in

- Sign in with username and password.
- Check the credentials against the users table in PostgreSQL.
- Check whether the account is valid.

### 3. Sign out

- End the current session.
- Remove the sign-in session information from the application.

### 4. Personal information management

- View and edit full name, email and lecturer information.
- Change password.

### 5. Permissions and lecturer data isolation

- Each lecturer may only view, add, edit and delete the data they manage.
- They may not access other lecturers' data.

## PART C. ACADEMIC YEARS, SEMESTERS, COURSES

### 6. Academic year management

- Add, edit and delete academic years. Examples: 2025–2026, 2026–2027, 2027–2028.
- Format YYYY–YYYY, where end year = start year + 1.
- No duplicate academic years for the same lecturer.
- View the list of created academic years.
- Deleting an academic year requires confirmation and cascades to all
  semesters, courses, students and scores of that year.

### 7. Semester management

- Each academic year automatically gets 2 semesters: Semester 1 and Semester 2.
- Update the list according to the selected semester: when a semester is
  clicked, the course list automatically loads the courses of the matching
  academic year and semester.

### 8. Course management

- Add courses to each semester.
- Course information:
    - Course name.
    - Course code (unique within a semester, per lecturer).
    - Number of credits.
    - Academic year.
    - Semester.
- Edit and delete courses.
- Deleting requires confirmation and cascades: deleting a course also deletes
  its student list and scores.

## PART D. COURSE PAGE STRUCTURE AND THE SAVE BUTTON

### D.1. After a course is added, each course has 3 tabs:

- Tab 1: Student list, Gradebook, Data entry
- Tab 2: Detailed data analysis
- Tab 3: Visual charts (Matplotlib)

### D.2. The Save button (in tab 1) writes data to the database

- The Save button is disabled when: the weights do not total 100%, or a score
  cell is invalid (outside 0–10, not a number).
- Students with missing scores can still be saved normally, so the lecturer
  does not lose entered data (for example, the midterm score is entered but
  not the final score yet).
- If there are unsaved changes when the lecturer leaves the course, closes the
  app or signs out, ask: Save / Don't save / Cancel.

### D.3. Tabs 2 and 3 only read data saved in the database

- If nothing has been saved yet, show "No data yet, please save the gradebook"
  ("Chưa có dữ liệu, hãy lưu bảng điểm").
- If data has been saved but some students still lack scores, show
  "3 students do not have all scores yet, analysis is not possible"
  ("Còn 3 sinh viên chưa đủ điểm, chưa thể phân tích"), with the list of those
  students and their missing columns.
- Tabs 2 and 3 analyze and draw charts only when all students have all scores.

## PART E. TAB 1 – STUDENT LIST, GRADEBOOK, DATA ENTRY

### 9. Manually add, edit and delete students in each course

- Student information: student ID, full name.
- A student ID consists of 2 digits + 2 uppercase letters + 3 digits, for
  example 23NS083 (regex: ^\d{2}[A-Z]{2}\d{3}$).
- On entry, lowercase is converted to uppercase and extra spaces are removed
  (23ns083 → 23NS083).
- Within a course, student IDs must be unique.
- Each lecturer has their own student list: the same student ID appearing in
  different courses of the same lecturer is the same student.
- Full name must not be empty.
- When adding a student whose ID already exists in another course of the
  lecturer, fill in the saved full name automatically and do not allow a
  different name.

### 10. Configuring score columns per course

- Let the lecturer set a weight for each column: Attendance, Homework,
  Midterm, Final; accepts integers from 0 to 100%.
- Check that the total = 100% while typing (for example, show
  "Total: 90%, 10% missing" / "Tổng: 90%, còn thiếu 10%").
  If the total is wrong, disable the Save button.
- Example: Attendance 10%, Homework 20%, Midterm 20%, Final 50%.
- Once the course has at least 1 score saved in the database, lock the weight
  fields so they can no longer be changed.

### 11. Turning score components on and off

- Allow a weight of 0% for components that are not used.
- A column with 0% weight is automatically hidden or disabled in the score
  entry interface.
- That column is not included in the score formula.
- The weights of the active columns must total exactly 100%.

### 12. Rules for entering component scores (Attendance, Homework, Midterm, Final)

- 0–10 scale.
- Both decimal point and decimal comma are accepted (8.5 and 8,5 are the same).
  The interface displays a decimal comma (8,5).
- If more than 1 decimal place is entered, round half-up to 1 decimal place
  automatically (7,25 → 7,3)
- When importing, this case is not an error, only a warning (yellow cell).
- An empty score cell = NULL, never interpreted as 0. If a student missed the
  exam, the lecturer enters 0.
- Scores are stored in the database as NUMERIC(3,1), not float.

### 13. Calculating the final score

**Formula:**

```text
Final score = Half-up rounding to 1 decimal place of
(Att × %Att + Hw × %Hw + Mid × %Mid + Fin × %Fin)
```

- Only columns with a weight > 0% are counted.
- Convert to the letter grade, 4-point scale and status only after rounding.
- Do not store the final score in the database; always recalculate it from the
  component scores and the current weights.

**Conversion table (based on the rounded final score):**

| Final score | Letter grade | 4-point scale | Result |
|---|:---:|---:|---|
| 8,5 – 10,0 | A | 4 | Pass |
| 7,0 – 8,4 | B | 3 | Pass |
| 5,5 – 6,9 | C | 2 | Pass |
| 4,0 – 5,4 | D | 1 | Pass |
| 0,0 – 3,9 | F | 0 | Fail |

- The result columns are read-only and calculated automatically in sequence:
  Final score (10-point scale) → Letter grade → 4-point scale → Pass/Fail.
- If a score is still missing in an active column, show "Missing scores"
  ("Chưa đủ điểm") and do not calculate.
- Each letter grade A, B, C, D, F has its own color.

| Color | Letter grade |
|---|:---:|
| Green | A |
| Dark blue | B |
| Gray | C |
| Yellow | D |
| Red | F |
**Coding requirements:**
- Use decimal.Decimal with ROUND_HALF_UP to calculate and round.
- Do not use Python's round() function, because it rounds incorrectly:
  round(8.45, 1) gives 8.4 instead of 8.5.
- Create Decimals from strings, for example Decimal("8.45"), not from floats
  Decimal(8.45).

**Examples (weights Attendance 10%, Homework 20%, Midterm 20%, Final 50%):**

| Att, Hw, Mid, Fin | Result |
|---|---|
| Att=8, Hw=7, Mid=6,5, Fin=7,2 | 7,10 → 7,1 → B → 3 → Pass |
| Att=9, Hw=8, Mid=7,5, Fin=8,7 | 8,35 → 8,4 → B → 3 → Pass |
| Att=10, Hw=9, Mid=8, Fin=8,1 | 8,45 → 8,5 → A → 4 → Pass |
| Att=5, Hw=4, Mid=3, Fin=3,8 | 3,80 → 3,8 → F → 0 → Fail |
| Att=8, Hw=7, Mid=6,5, Fin=(empty) | Missing scores |

### 14. Manual score entry

- Enter each student's score for each component.

### 15. Automatic import of students and scores

#### 15.1. Scope

- Choose a .csv/.xlsx file.
- Import is only used to add new students to the course, together with their
  component scores.
- Required columns: student ID, full name. Score columns may or may not be
  present; an empty score cell means no score yet (NULL).
- Scores still missing after import (for example the final score) are entered
  manually by the lecturer.

#### 15.2. Column mapping

- Headers are recognized automatically and can be adjusted manually.

#### 15.3. Data validation

- Missing required column.
- Student ID empty or in the wrong format.
- Duplicate student ID within the file, or a duplicate of a student already in
  the course.
- Score is not a number, or is outside 0–10.
- A score in a column whose weight is set to 0%.
- Completely empty rows are skipped (not counted as errors).
- File cannot be read because of an encoding error (only UTF-8 is supported).
- The student ID already exists in another course of the lecturer, but the
  full name in the file differs from the saved name.

#### 15.4. Error reporting

- Detailed error report as a table: Row | Column | Value | Reason.
  Example: "Row 14, column Midterm: value 11.5 exceeds the 10-point scale".
- Error cells are highlighted in red in the preview.

#### 15.5. Preview

- After a file is chosen, show a preview window with 2 parts: the data table
  (error cells in red) and the error list table.
- If the file has any error, disable the Import button; the lecturer must fix
  the file and choose it again (the whole file is rejected).
- If there are no errors, clicking Import puts the data into the table in tab 1
  (not yet written to the database). The lecturer reviews it, then clicks Save
  to write it to the database.

## PART F. SEARCH AND DATA EXPORT

### 16. Searching and filtering data

- A separate page in the left navigation bar.
- Filter by academic year.
- Filter by semester.
- Filter by course.
- Search by student ID and student name.
- Results are shown as a table: Student ID, Full name, Course, Semester,
  Final score, Status.
- Clicking a row opens that course.

### 17. Data export

#### 17.1. Export a course's gradebook to Excel

- The header section shows: academic year, semester, course code, course name,
  credits, lecturer, weights.
- The full gradebook with all columns.
- Formatting: bold headers, borders, failed students highlighted.
- The gradebook can still be exported when some students lack scores.
- Students without all scores show "Missing scores" ("Chưa đủ điểm") in the
  Final score column and are not highlighted like failed students.

#### 17.2. Export a PDF report

- Export the detailed data analysis report and all charts of each course to
  PDF. This data comes from Tab 2 and Tab 3.
- Only possible when all students have all scores and the Save button has been
  clicked, because only then do Tab 2 and Tab 3 have data.


## PART G. TAB 2 – DETAILED DATA ANALYSIS

### G.0. Calculation conventions

- Variance and standard deviation are population values (ddof = 0).
- Score ranges: [a, b), except the last range, which is [9, 10].
- Concentration: show the coefficient of variation CV = σ / mean,
  IQR = Q3 − Q1, and the % of students within [mean − σ, mean + σ].
  Conclusion: CV < 15% is highly concentrated, 15–30% is moderate, > 30% is dispersed.
- Ranking: equal scores share a rank, as in 1, 2, 2, 4. If there is a tie at
  10th place, include all tied students.
- Outliers: use the z-score of the final score; z ≤ −2 is unusually low,
  z ≥ 2 is unusually high. Only analyze when the class has ≥ 10 students with
  all scores.
- Large gap: the gap between the highest and lowest component (among the
  active columns) is ≥ 4 points.

### G.1. Final score analysis

- Number of students.
- Mean score.
- Median score.
- Highest score.
- Lowest score.
- Variance.
- Standard deviation.

### G.2. Score distribution analysis

- Distribution of students by score range (count and %).
- Number of students with high scores, ≥ 8,5 (count and %).
- Number of students with low scores, below 5,5 (count and %).
- Determine how concentrated the scores are.

### G.3. Results by letter grade

- Number of students with A, B, C, D, F.
- Percentage of each grade.

### G.4. Pass and fail rates

- Number of students who passed.
- Number of students who failed.
- Pass rate.
- Fail rate.

### G.5. Results by score component

- Mean attendance score.
- Mean homework score.
- Mean midterm score.
- Mean final exam score.
- Identify the component with the lowest results.
- Identify the component with the highest results.

### G.6. Student analysis and ranking

- Rank students by final score.
- Identify the Top 10 students with the highest scores.
- Identify the Top 10 students with the lowest scores.

### G.7. Students with unusual scores

- Detect students with unusually low scores.
- Detect students with unusually high scores.
- Detect cases with a large gap between components.

### G.8. Comparing results of the same course across semesters

- Let the lecturer choose a course in the current semester and build a table
  comparing its results with the previous time this course was taught.
- The system automatically finds the most recent semester before the current
  one in which the course was taught.
- "The same course" means a course with the same course code by the same lecturer.
- Only use semesters in which all students of the course have all scores;
  semesters with students still missing scores are skipped.
- If there is none, show a message that there is no data to compare.
- Comparison criteria: Total number of students, Mean score, Median score,
  Highest score, Lowest score, Pass rate, Fail rate,
  Number of A grades, Number of F grades.
- Also show the increase or decrease of each indicator:
  Increase/decrease = current semester value − previous semester value; for
  rates, use percentage points (for example 80% → 85% is an increase of 5 %).

## PART H. TAB 3 – VISUAL CHARTS (MATPLOTLIB)

### H.0. Layout

- The Charts area is designed as a 2-column grid with smooth vertical scrolling.
- Each row holds 2 independent chart frames side by side, wide enough to show
  every number and axis label clearly without clutter or wasted screen space.
- The lecturer only needs to scroll from top to bottom to follow and compare
  all charts of the course in one unified space.
- In the top-right corner of each chart frame there is a small magnifier
  button. Clicking it opens that chart in a large window covering almost the
  whole screen, to see every number, label and closely spaced data point clearly.

### H.1. Group 1 – Academic result statistics charts

#### 1. Final score distribution chart (Histogram)

- Title: Final score distribution chart (Biểu đồ phân bố điểm tổng kết)
- X axis: score ranges from 0 to 10, split into 0–1, 1–2, 2–3, 3–4, 4–5, 5–6,
  6–7, 7–8, 8–9, 9–10.
- Y axis: number of students.

#### 2. Number of students by letter grade chart (bar chart)

- Title: Number of students by letter grade chart (Biểu đồ số lượng sinh viên theo điểm chữ)
- X axis: A, B, C, D, F.
- Y axis: number of students.

#### 3. Pass and fail rate chart (Pie Chart)

- Title: Pass and fail rate chart (Biểu đồ tỷ lệ đạt và không đạt)

#### 4. Midterm vs final score correlation chart (Scatter Plot)

- Title: Midterm vs final score correlation chart (Biểu đồ tương quan giữa điểm giữa kì và điểm cuối kì)
- X axis: midterm score.
- Y axis: final exam score.

### H.2. Group 2 – Analysis and comparison charts

**Common rules for all 8 charts in this group:**
- Compare the same course between the current semester and the most recent
  semesters that had this course, up to 5.
- "Up to 5" means 5 semesters including the current one.
- "The same course" means a course with the same course code by the same
  lecturer; only use semesters in which all students have all scores.
- If no semester other than the current one has this course, show only the
  current semester.
- If there is only 1 semester, the chart shows the note
  "At least 2 semesters are needed to see a trend"
  ("Cần ít nhất 2 kỳ để thấy xu hướng").

#### 1. Comparison of mean and median final scores (Grouped Bar Chart)

- Title: Comparison of mean and median final scores across semesters
  (Biểu đồ so sánh điểm tổng kết trung bình và điểm trung vị qua các kỳ)
- X axis: semesters.
- Y axis: score 0–10.

#### 2. Comparison of pass and fail rates (100% Stacked Column Chart)

- Title: Comparison of pass and fail rates across semesters
  (Biểu đồ so sánh tỷ lệ đạt và không đạt qua các kỳ)
- X axis: semesters.
- Y axis: rate 0–100%.

#### 3. Comparison of letter grade structure (100% Stacked Column Chart)

- Title: Comparison of letter grade structure across semesters
  (Biểu đồ So sánh cơ cấu điểm chữ qua các kỳ)
- X axis: semesters.
- Y axis: rate 0–100%.

#### 4. Comparison of mean component scores (Grouped Bar Chart)

- Title: Comparison of mean component scores across semesters
  (Biểu đồ so sánh điểm trung bình các cột điểm thành phần qua các kỳ)
- X axis: semesters.
- Y axis: score 0–10.

#### 5. Pass rate (%) trend (line chart)

- Title: Pass rate (%) trend across semesters
  (Biểu đồ Xu hướng tỷ lệ đạt (%) qua các kỳ)
- X axis: semesters.
- Y axis: 0–100%.
- Add a dashed horizontal line showing the average pass rate across semesters
  as a reference.

#### 6. Mean score trend of each component (line chart)

- Title: Mean score trend of each component across semesters
  (Biểu đồ Xu hướng điểm Trung Bình từng cột thành phần qua các kỳ)
- X axis: semesters.
- Y axis: score.
- Each component (Attendance, Homework, Midterm, Final) is one line.

#### 7. Mean final score trend (line chart)

- Title: Mean final score trend across semesters
  (Biểu đồ Xu hướng điểm Trung Bình tổng kết qua các kỳ)
- X axis: semesters.
- Y axis: score 0–10.
- Draw 2 lines: mean score and median score.

#### 8. Class size and pass rate trend (combined column and line chart)

- Title: Class size and pass rate trend across semesters
  (Biểu đồ Xu hướng sĩ số và tỷ lệ đạt qua các kỳ)
- Class size: columns. Pass rate: line.
- X axis: semesters.
- Left Y axis: number of students (columns).
- Right Y axis: pass rate 0–100% (line).
