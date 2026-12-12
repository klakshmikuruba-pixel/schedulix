# Schedulix Sample Dataset

This directory contains an internally consistent, realistic institutional dataset designed to demonstrate automatic CP-SAT scheduling, conflict detection, and minimal-disruption rescheduling.

## Contents

- `departments.csv` — 3 academic departments (`CSE`, `ECE`, `ME`)
- `rooms.csv` — 9 rooms (4 classrooms, 2 computer laboratories, 2 science laboratories, 1 seminar hall)
- `batches.csv` — 6 student batches (`CSE-3A`, `CSE-3B`, `ECE-3A`, `ECE-3B`, `ME-3A`, `ME-3B`)
- `subjects.csv` — 12 semester-3 subjects across CSE, ECE, and ME (lectures + 2-hour consecutive labs)
- `faculty.csv` — 12 faculty members with multi-subject qualifications (at least 2 qualified faculty per subject)
- `faculty_availability.csv` — Weekly availability and preference weights per faculty member

## Recommended CSV Import Order

Because entities reference earlier records via foreign keys, import in this order:
1. `departments.csv`
2. `rooms.csv`
3. `batches.csv`
4. `subjects.csv`
5. `faculty.csv`
6. `faculty_availability.csv`

You can also run the one-command seeding script from `Schedulix/`:
```powershell
cd backend
.\.venv\Scripts\python.exe ..\scripts\seed_database.py
```
