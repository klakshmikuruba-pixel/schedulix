# Schedulix — End-to-End Walkthrough & Demo Guide

Before starting, ensure migrations are applied (`alembic upgrade head`), an administrator account is created (`scripts/create_admin.py`), and both backend (`http://localhost:8000`) and frontend (`http://localhost:5173`) are running.

## 1. Public Landing & Role Selection
1. Open `/` to view the public Schedulix landing page.
2. Click **Get Started** (`/get-started`) to inspect the Student, Faculty, and Administrator role cards.

## 2. Administrator Setup, Generation & Publication
1. Sign in at `/admin/login` to open `/admin/dashboard`.
2. Manage or CSV-import **Departments**, **Rooms**, **Batches**, **Subjects**, and **Faculty** (provision faculty login credentials via the key icon in **Faculty**).
3. In **Timetable Generator** (`/admin/generator`), click **Generate Timetable**, confirm `0` hard-constraint violations from the independent validator, and click **Publish Schedule**.

## 3. Public Student Portal
1. Open `/student` without logging in.
2. Select Department, Semester, and Batch/Section, then click **Go**.
3. Confirm only the published schedule is shown (unpublished drafts are never visible).

## 4. Faculty Portal & Request Submission
1. Sign in at `/faculty/login` with a faculty account's email and password.
2. Review **My Timetable**, daily/upcoming classes, and weekly teaching hours on `/faculty/dashboard`.
3. Submit a **Request Leave / Unavailability** or **Request Timetable Change** and track it under **My Requests**.

## 5. Administrator Request Review, Conflict Resolution & PDF Export
1. In Administrator Portal -> **Faculty Requests** (`/admin/faculty-requests`), open the pending request.
2. Review backend-verified conflict-free alternatives, select a valid alternative, enter remarks, and click **Approve & Apply Alternative** (or **Reject** with remarks).
3. Verify the timetable updates consistently across **Timetable Explorer** (`/admin/explorer`), **Student Portal**, and **Faculty Portal**.
4. Visit **Export Center** (`/admin/exports`) to download the official **PDF Timetable Export**.
