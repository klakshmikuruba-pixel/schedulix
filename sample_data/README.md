# Schedulix Sample Dataset

This directory contains an internally consistent, realistic institutional dataset designed to demonstrate automatic CP-SAT scheduling, conflict detection, and minimal-disruption rescheduling.

> **Disclaimer:** The subjects, course codes, and faculty profiles in this dataset are fictional demonstration data created for testing and showcasing Schedulix. They do not represent an official university syllabus or institutional directory.

## Core Semester 3 Quick-Import Files

Used by `scripts/import_sample_data.py` and the automated pytest suite for baseline verification:

- `departments.csv` — 3 academic departments (`CSE`, `ECE`, `ME`)
- `rooms.csv` — 9 rooms (4 classrooms, 2 computer laboratories, 2 science laboratories, 1 seminar hall)
- `batches.csv` — 6 Semester-3 student batches (`CSE-3A`, `CSE-3B`, `ECE-3A`, `ECE-3B`, `ME-3A`, `ME-3B`)
- `subjects.csv` — 12 Semester-3 subjects across CSE, ECE, and ME (lectures + 2-hour consecutive labs)
- `faculty.csv` — 12 Semester-3 faculty members with multi-subject qualifications (2 qualified faculty per subject)
- `faculty_availability.csv` — Weekly availability and preference weights per faculty member

## Full 8-Semester Curriculum Expansion (`curriculum/`)

For complete **Semesters 1–8** coverage across **CSE, ECE, and ME** (48 batches, 96 subjects, 36 faculty, 192 qualifications):

- `curriculum/batches_all_semesters.csv` — 48 active A/B batches across Semesters 1–8
- `curriculum/cse/subjects.csv`, `faculty.csv`, `faculty_availability.csv` — 32 CSE subjects (`CS101–CS804`) and 12 CSE faculty
- `curriculum/ece/subjects.csv`, `faculty.csv`, `faculty_availability.csv` — 32 ECE subjects (`EC101–EC804`) and 12 ECE faculty
- `curriculum/me/subjects.csv`, `faculty.csv`, `faculty_availability.csv` — 32 ME subjects (`ME101–ME804`) and 12 ME faculty
- `curriculum/faculty_subject_qualifications.csv` — Complete normalized mapping (2 eligible faculty per subject across all 96 subjects)

To seed the full 8-semester demo curriculum idempotently into `backend/data/schedulix.db` (preserving all existing Semester 3 records and IDs):

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\seed_full_curriculum_demo.py
```

## Recommended CSV Import Order

Because entities reference earlier records via foreign keys, import in this order:
1. `departments.csv`
2. `rooms.csv`
3. `batches.csv` (or `curriculum/batches_all_semesters.csv`)
4. `subjects.csv` (or `curriculum/<dept>/subjects.csv`)
5. `faculty.csv` (or `curriculum/<dept>/faculty.csv`)
6. `faculty_availability.csv` (or `curriculum/<dept>/faculty_availability.csv`)

You can also run the one-command initialization script from `Schedulix/`:
```powershell
.\backend\.venv\Scripts\python.exe scripts\seed_database.py
```
