export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export interface Department {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  status: 'active' | 'inactive';
  created_at: string;
  updated_at: string;
}

export interface AcademicYear {
  id: number;
  name: string;
  start_date?: string | null;
  end_date?: string | null;
  is_current: boolean;
  status: 'active' | 'archived';
}

export interface Semester {
  id: number;
  academic_year_id: number;
  name: string;
  semester_number: number;
  start_date?: string | null;
  end_date?: string | null;
  is_current: boolean;
  status: 'active' | 'archived';
}

export interface Batch {
  id: number;
  name: string;
  department_id: number;
  academic_year_id: number;
  semester_id: number;
  section: string;
  student_count: number;
  status: 'active' | 'inactive';
  department_name?: string | null;
  department_code?: string | null;
  academic_year_name?: string | null;
  semester_name?: string | null;
  semester_number?: number | null;
  created_at: string;
}

export interface Subject {
  id: number;
  code: string;
  name: string;
  department_id: number;
  semester_id?: number | null;
  semester_number: number;
  subject_type: 'theory' | 'lab' | 'theory_and_lab';
  weekly_lecture_hours: number;
  weekly_laboratory_hours: number;
  lecture_duration: number;
  laboratory_duration: number;
  required_room_type: string;
  required_lab_room_type?: string | null;
  equipment_requirements: string[];
  is_demanding: boolean;
  department_name?: string | null;
  semester_name?: string | null;
  qualified_faculty_ids: number[];
  qualified_faculty: { id: number; name: string; email: string }[];
}

export interface AvailabilityWindow {
  day_of_week: string;
  start_time: string;
  end_time: string;
  is_available: boolean;
  preference_weight?: number;
}

export interface Faculty {
  id: number;
  name: string;
  email: string;
  department_id: number;
  designation: string;
  max_weekly_workload: number;
  unavailable_days: string[];
  unavailable_time_slots: Array<{ day_of_week: string; start_time: string; end_time: string }>;
  preferred_time_window?: string | null;
  status: 'active' | 'inactive';
  department_name?: string | null;
  qualified_subject_ids: number[];
  qualified_subjects: { id: number; code: string; name: string }[];
  availability_windows: AvailabilityWindow[];
  has_account?: boolean;
  can_delete?: boolean;
  delete_block_reason?: string | null;
}

export interface Room {
  id: number;
  name: string;
  building: string;
  room_type: 'Classroom' | 'Computer Laboratory' | 'Science Laboratory' | 'Seminar Hall';
  capacity: number;
  equipment: string[];
  operational_status: 'active' | 'maintenance' | 'inactive';
  availability_windows: AvailabilityWindow[];
}

export interface InstitutionalConfiguration {
  id: number;
  institution_name: string;
  working_days: string[];
  start_time: string;
  end_time: string;
  slot_duration_minutes: number;
  lunch_break_start?: string | null;
  lunch_break_end?: string | null;
  other_breaks: Array<{ name: string; start_time: string; end_time: string }>;
  holidays: Array<{ date?: string; day_of_week?: string; name: string }>;
  academic_year_id?: number | null;
  semester_id?: number | null;
  timezone: string;
  solver_weights: Record<string, number>;
  disruption_weights: Record<string, number>;
  is_active: boolean;
}

export interface TimetableSession {
  id: number;
  timetable_id: number;
  batch_id: number;
  batch_name?: string | null;
  subject_id: number;
  subject_code?: string | null;
  subject_name?: string | null;
  faculty_id: number;
  faculty_name?: string | null;
  room_id: number;
  room_name?: string | null;
  room_building?: string | null;
  room_type?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  day_of_week: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  session_type: 'lecture' | 'laboratory';
  slot_index: number;
  slot_span: number;
  is_locked: boolean;
  status: string;
  notes?: string | null;
}

export interface ValidationSummary {
  is_valid: boolean;
  hard_constraint_violations: number;
  faculty_conflicts: number;
  room_conflicts: number;
  batch_conflicts: number;
  capacity_violations: number;
  qualification_violations: number;
  availability_violations: number;
  workload_violations: number;
  requirement_violations: number;
  lab_continuity_violations: number;
  institutional_hour_violations: number;
  inactive_room_violations: number;
  violations: Array<{ type: string; message: string; session_ids?: number[] }>;
  quality_score?: number;
  soft_penalty?: number;
  student_gap_score?: number;
  faculty_workload_score?: number;
  room_utilization_score?: number;
  schedule_distribution_score?: number;
}

export interface Timetable {
  id: number;
  name: string;
  version: number;
  academic_year_id?: number | null;
  semester_id?: number | null;
  department_id?: number | null;
  academic_year_name?: string | null;
  semester_name?: string | null;
  semester_number?: number | null;
  department_name?: string | null;
  department_code?: string | null;
  batch_names?: string[];
  status: 'draft' | 'validated' | 'published' | 'archived';
  solver_status: 'OPTIMAL' | 'FEASIBLE' | 'INFEASIBLE' | 'UNKNOWN' | 'MODEL_INVALID';
  generation_time_ms: number;
  quality_score: number;
  soft_penalty: number;
  required_sessions_count: number;
  scheduled_sessions_count: number;
  unscheduled_sessions_count: number;
  validation_summary: ValidationSummary;
  diagnostics: string[];
  created_by: string;
  published_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TimetableDetail extends Timetable {
  sessions: TimetableSession[];
}

export interface SchedulingJob {
  id: number;
  timetable_id?: number | null;
  job_type: string;
  status: string;
  solver_status?: string | null;
  progress_percent: number;
  message: string;
  result_summary: Record<string, unknown>;
  created_at: string;
}

export interface SessionAlternative {
  day_of_week: string;
  start_time: string;
  end_time: string;
  room_id: number;
  room_name: string;
  faculty_id: number;
  faculty_name: string;
}

export interface EntityTimetableResponse {
  timetable_id: number;
  timetable_name: string;
  timetable_status: string;
  timetable_version: number;
  working_days: string[];
  time_slots: Array<{
    slot_id: number;
    day_of_week: string;
    slot_index: number;
    start_time: string;
    end_time: string;
    period_block: number;
  }>;
  sessions: TimetableSession[];
}

export interface ProposedChange {
  session_id: number;
  original: {
    session_id: number;
    batch_name: string;
    subject_code: string;
    subject_name: string;
    faculty_id: number;
    faculty_name: string;
    room_id: number;
    room_name: string;
    day_of_week: string;
    start_time: string;
    end_time: string;
    session_type: string;
  };
  proposed: {
    session_id: number;
    batch_name: string;
    subject_code: string;
    subject_name: string;
    faculty_id: number;
    faculty_name: string;
    room_id: number;
    room_name: string;
    day_of_week: string;
    start_time: string;
    end_time: string;
    session_type: string;
  };
  change_type: string;
}

export interface ReschedulingRecommendation {
  id: number;
  conflict_report_id: number;
  timetable_id: number;
  rank: number;
  disruption_score: number;
  explanation: string;
  proposed_changes: ProposedChange[];
  ripple_metrics: {
    moved_sessions: number;
    faculty_changes: number;
    affected_faculty: number;
    affected_batches: number;
    room_changes: number;
    unaffected_sessions_moved: number;
    unchanged_sessions: number;
    idle_gap_delta: number;
    workload_imbalance_delta: number;
    time_deviation_minutes: number;
    before_quality_score: number;
    after_quality_score: number;
  };
  validation_passed: boolean;
  status: 'pending' | 'approved' | 'rejected';
  applied_at?: string | null;
  created_at: string;
}

export interface ConflictReport {
  id: number;
  timetable_id: number;
  conflict_type: string;
  severity: string;
  title: string;
  description: string;
  affected_session_ids: number[];
  affected_sessions: Array<{
    session_id: number;
    batch_name: string;
    subject_code: string;
    subject_name: string;
    faculty_name: string;
    room_name: string;
    day_of_week: string;
    start_time: string;
    end_time: string;
    session_type: string;
  }>;
  status: 'open' | 'resolved' | 'dismissed';
  resolution_notes?: string | null;
  recommendations: ReschedulingRecommendation[];
  created_at: string;
}

export interface CsvImportPreview {
  preview_id: string;
  entity_type: string;
  total_rows: number;
  valid_count: number;
  invalid_count: number;
  valid_rows: Array<{ row_number: number; raw: Record<string, string>; parsed: Record<string, unknown> }>;
  invalid_rows: Array<{ row_number: number; raw: Record<string, string>; errors: string[] }>;
  error_csv: string;
  can_confirm: boolean;
}

export interface AnalyticsOverview {
  counts: {
    departments: number;
    batches: number;
    subjects: number;
    faculty: number;
    rooms: number;
    required_sessions: number;
    scheduled_sessions: number;
    unscheduled_sessions: number;
    published_timetables: number;
    active_conflicts: number;
    faculty_utilization_pct: number;
    room_utilization_pct: number;
  };
  active_timetable: {
    id: number;
    name: string;
    version: number;
    status: string;
    solver_status: string;
    quality_score: number;
  } | null;
  charts: {
    department_distribution: Array<{
      department_code: string;
      department_name: string;
      batches: number;
      subjects: number;
      faculty: number;
      scheduled_sessions: number;
    }>;
    daily_distribution: Array<{
      day: string;
      lectures: number;
      laboratories: number;
      total: number;
    }>;
    session_type_distribution: Array<{ name: string; value: number }>;
    idle_gap_analysis: Array<{ batch: string; idle_gaps: number; scheduled_hours: number }>;
  };
  recent_activity: Array<{
    id: number;
    entity_type: string;
    action: string;
    summary: string;
    actor: string;
    created_at: string;
  }>;
}

export type UserRole = 'admin' | 'faculty';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  faculty_id?: number | null;
  faculty_name?: string | null;
  department_name?: string | null;
  is_active: boolean;
  last_login_at?: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface FacultyAccountStatus {
  faculty_id: number;
  has_account: boolean;
  email: string;
  is_active?: boolean | null;
  last_login_at?: string | null;
}

export interface StudentDepartmentOption {
  id: number;
  code: string;
  name: string;
}

export interface StudentSemesterOption {
  id: number;
  name: string;
  semester_number: number;
  academic_year_id: number;
  academic_year_name?: string | null;
}

export interface StudentBatchOption {
  id: number;
  name: string;
  department_id: number;
  department_code: string;
  department_name: string;
  semester_id: number;
  semester_number: number;
  semester_name: string;
  academic_year_name?: string | null;
  section: string;
}

export interface StudentSelectionOptions {
  departments: StudentDepartmentOption[];
  semesters: StudentSemesterOption[];
  batches: StudentBatchOption[];
}

export interface StudentSessionItem {
  id: number;
  day_of_week: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  session_type: 'lecture' | 'laboratory';
  subject_code?: string | null;
  subject_name?: string | null;
  faculty_name?: string | null;
  room_name?: string | null;
  room_building?: string | null;
  room_type?: string | null;
  slot_index: number;
  slot_span: number;
}

export interface StudentTimetableResponse {
  has_published_timetable: boolean;
  message?: string | null;
  timetable_id?: number | null;
  timetable_name?: string | null;
  timetable_version?: number | null;
  published_at?: string | null;
  batch: StudentBatchOption;
  working_days: string[];
  time_slots: Array<{
    slot_id: number;
    day_of_week: string;
    slot_index: number;
    start_time: string;
    end_time: string;
    period_block: number;
  }>;
  sessions: StudentSessionItem[];
}

export interface FacultyRequestItem {
  id: number;
  faculty_id: number;
  faculty_name: string;
  faculty_email: string;
  department_name?: string | null;
  request_type: 'leave_unavailability' | 'timetable_change';
  requested_date?: string | null;
  day_of_week?: string | null;
  timetable_id?: number | null;
  timetable_name?: string | null;
  timetable_status?: string | null;
  session_id?: number | null;
  session_snapshot: Record<string, unknown>;
  requested_change?: string | null;
  reason: string;
  preferred_day?: string | null;
  preferred_start_time?: string | null;
  preferred_room_id?: number | null;
  preferred_room_name?: string | null;
  preferred_alternative?: string | null;
  faculty_remarks?: string | null;
  status: 'pending' | 'approved' | 'rejected' | 'resolved';
  admin_remarks?: string | null;
  decided_at?: string | null;
  applied_changes: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface FacultyDashboardData {
  faculty: {
    id: number;
    name: string;
    email: string;
    designation: string;
    department_name?: string | null;
    max_weekly_workload: number;
    status: string;
  };
  timetable_id?: number | null;
  timetable_name?: string | null;
  timetable_status?: string | null;
  timetable_version?: number | null;
  working_days: string[];
  time_slots: Array<{
    slot_id: number;
    day_of_week: string;
    slot_index: number;
    start_time: string;
    end_time: string;
    period_block: number;
  }>;
  today_day: string;
  todays_classes: TimetableSession[];
  upcoming_classes: TimetableSession[];
  weekly_sessions: TimetableSession[];
  weekly_teaching_hours: number;
  request_summary: {
    total: number;
    pending: number;
    approved: number;
    rejected: number;
    resolved: number;
  };
}

export interface FacultyRoomOption {
  id: number;
  name: string;
  building: string;
  room_type: string;
  capacity: number;
}

export interface FacultyRequestDetail {
  request: FacultyRequestItem;
  current_session?: TimetableSession | null;
  feasible_alternatives: SessionAlternative[];
  evaluation_notes: string[];
}
