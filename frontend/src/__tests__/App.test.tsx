import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { schedulixApi } from '../services/api';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof import('../services/api')>('../services/api');
  return {
    ...actual,
    schedulixApi: {
      ...actual.schedulixApi,
      getAnalyticsOverview: vi.fn(),
      getDepartments: vi.fn(),
      createDepartment: vi.fn(),
      getAcademicYears: vi.fn(),
      getSemesters: vi.fn(),
      getConfiguration: vi.fn(),
      getBatches: vi.fn(),
      getSubjects: vi.fn(),
      getFaculty: vi.fn(),
      getRooms: vi.fn(),
      getImportTemplates: vi.fn(),
      previewCsvImport: vi.fn(),
      confirmCsvImport: vi.fn(),
      getTimetables: vi.fn(),
      getBatchTimetable: vi.fn(),
      getFacultyTimetable: vi.fn(),
      getRoomTimetable: vi.fn(),
      getSessionAlternatives: vi.fn(),
      updateSession: vi.fn(),
      getConflicts: vi.fn(),
      approveRecommendation: vi.fn(),
      getFacultyUtilization: vi.fn(),
      getRoomUtilization: vi.fn(),
    },
  };
});

const mockOverview = {
  counts: {
    departments: 3,
    batches: 6,
    subjects: 12,
    faculty: 12,
    rooms: 9,
    required_sessions: 68,
    scheduled_sessions: 68,
    unscheduled_sessions: 0,
    published_timetables: 1,
    active_conflicts: 0,
    faculty_utilization_pct: 43.5,
    room_utilization_pct: 31.2,
  },
  active_timetable: {
    id: 1,
    name: 'Master Academic Timetable',
    version: 1,
    status: 'published',
    solver_status: 'OPTIMAL',
    quality_score: 91.5,
  },
  charts: {
    department_distribution: [
      { department_code: 'CSE', department_name: 'CS', batches: 2, subjects: 4, faculty: 4, scheduled_sessions: 24 },
    ],
    daily_distribution: [{ day: 'Monday', lectures: 12, laboratories: 2, total: 14 }],
    session_type_distribution: [
      { name: 'Lectures', value: 56 },
      { name: 'Laboratories', value: 12 },
    ],
    idle_gap_analysis: [{ batch: 'CSE-3A', idle_gaps: 0, scheduled_hours: 16 }],
  },
  recent_activity: [
    {
      id: 1,
      entity_type: 'timetable',
      action: 'publish',
      summary: 'Published Master Academic Timetable v1',
      actor: 'admin',
      created_at: new Date().toISOString(),
    },
  ],
};

const mockGrid = {
  timetable_id: 1,
  timetable_name: 'Master Academic Timetable',
  timetable_status: 'published',
  timetable_version: 1,
  working_days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
  time_slots: [
    { slot_id: 0, day_of_week: 'Monday', slot_index: 0, start_time: '09:00', end_time: '10:00', period_block: 0 },
  ],
  sessions: [
    {
      id: 101,
      timetable_id: 1,
      batch_id: 1,
      batch_name: 'CSE-3A',
      subject_id: 1,
      subject_code: 'CS301',
      subject_name: 'Data Structures & Algorithms',
      faculty_id: 1,
      faculty_name: 'Dr. Anita Sharma',
      room_id: 1,
      room_name: 'LH-101',
      room_building: 'Academic Block A',
      room_type: 'Classroom',
      department_id: 1,
      department_name: 'CSE',
      day_of_week: 'Monday',
      start_time: '09:00',
      end_time: '10:00',
      duration_minutes: 60,
      session_type: 'lecture' as const,
      slot_index: 0,
      slot_span: 1,
      is_locked: false,
      status: 'scheduled',
      notes: null,
    },
  ],
};

describe('Schedulix Frontend Workflows', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(schedulixApi.getAnalyticsOverview).mockResolvedValue(mockOverview);
    vi.mocked(schedulixApi.getDepartments).mockResolvedValue([
      {
        id: 1,
        name: 'Computer Science',
        code: 'CSE',
        description: 'CS Dept',
        status: 'active',
        created_at: '',
        updated_at: '',
      },
    ]);
    vi.mocked(schedulixApi.getBatches).mockResolvedValue([
      {
        id: 1,
        name: 'CSE-3A',
        department_id: 1,
        academic_year_id: 1,
        semester_id: 1,
        section: 'A',
        student_count: 55,
        status: 'active',
        created_at: '',
      },
    ]);
    vi.mocked(schedulixApi.getFaculty).mockResolvedValue([
      {
        id: 1,
        name: 'Dr. Anita Sharma',
        email: 'anita@schedulix.edu',
        department_id: 1,
        designation: 'Professor',
        max_weekly_workload: 18,
        unavailable_days: [],
        unavailable_time_slots: [],
        status: 'active',
        qualified_subject_ids: [1],
        qualified_subjects: [{ id: 1, code: 'CS301', name: 'Data Structures' }],
        availability_windows: [],
      },
    ]);
    vi.mocked(schedulixApi.getRooms).mockResolvedValue([
      {
        id: 1,
        name: 'LH-101',
        building: 'Academic Block A',
        room_type: 'Classroom',
        capacity: 70,
        equipment: ['Projector'],
        operational_status: 'active',
        availability_windows: [],
      },
    ]);
    vi.mocked(schedulixApi.getTimetables).mockResolvedValue([
      {
        id: 1,
        name: 'Master Academic Timetable',
        version: 1,
        status: 'published',
        solver_status: 'OPTIMAL',
        generation_time_ms: 420,
        quality_score: 91.5,
        soft_penalty: 12,
        required_sessions_count: 68,
        scheduled_sessions_count: 68,
        unscheduled_sessions_count: 0,
        validation_summary: {
          is_valid: true,
          hard_constraint_violations: 0,
          faculty_conflicts: 0,
          room_conflicts: 0,
          batch_conflicts: 0,
          capacity_violations: 0,
          qualification_violations: 0,
          availability_violations: 0,
          workload_violations: 0,
          requirement_violations: 0,
          lab_continuity_violations: 0,
          institutional_hour_violations: 0,
          inactive_room_violations: 0,
          violations: [],
        },
        diagnostics: [],
        created_by: 'admin',
        created_at: '',
        updated_at: '',
      },
    ]);
    vi.mocked(schedulixApi.getBatchTimetable).mockResolvedValue(mockGrid);
    vi.mocked(schedulixApi.getFacultyTimetable).mockResolvedValue(mockGrid);
    vi.mocked(schedulixApi.getRoomTimetable).mockResolvedValue(mockGrid);
    vi.mocked(schedulixApi.getSessionAlternatives).mockResolvedValue({ session_id: 101, alternatives: [] });
    vi.mocked(schedulixApi.getImportTemplates).mockResolvedValue({
      templates: [{ entity_type: 'departments', headers: ['code', 'name', 'description', 'status'], download_url: '/api/import/templates/departments' }],
    });
    vi.mocked(schedulixApi.getConflicts).mockResolvedValue([
      {
        id: 10,
        timetable_id: 1,
        conflict_type: 'faculty_unavailability',
        severity: 'high',
        title: 'Faculty Unavailability: Dr. Anita Sharma',
        description: 'Medical leave on Monday 09:00-10:00',
        affected_session_ids: [101],
        affected_sessions: [
          {
            session_id: 101,
            batch_name: 'CSE-3A',
            subject_code: 'CS301',
            subject_name: 'Data Structures',
            faculty_name: 'Dr. Anita Sharma',
            room_name: 'LH-101',
            day_of_week: 'Monday',
            start_time: '09:00',
            end_time: '10:00',
            session_type: 'lecture',
          },
        ],
        status: 'open',
        recommendations: [
          {
            id: 50,
            conflict_report_id: 10,
            timetable_id: 1,
            rank: 1,
            disruption_score: 20,
            explanation: 'In-place replacement by Prof. Vikram Mehta.',
            proposed_changes: [
              {
                session_id: 101,
                original: {
                  session_id: 101,
                  batch_name: 'CSE-3A',
                  subject_code: 'CS301',
                  subject_name: 'Data Structures',
                  faculty_id: 1,
                  faculty_name: 'Dr. Anita Sharma',
                  room_id: 1,
                  room_name: 'LH-101',
                  day_of_week: 'Monday',
                  start_time: '09:00',
                  end_time: '10:00',
                  session_type: 'lecture',
                },
                proposed: {
                  session_id: 101,
                  batch_name: 'CSE-3A',
                  subject_code: 'CS301',
                  subject_name: 'Data Structures',
                  faculty_id: 2,
                  faculty_name: 'Prof. Vikram Mehta',
                  room_id: 1,
                  room_name: 'LH-101',
                  day_of_week: 'Monday',
                  start_time: '09:00',
                  end_time: '10:00',
                  session_type: 'lecture',
                },
                change_type: 'faculty_replacement',
              },
            ],
            ripple_metrics: {
              moved_sessions: 0,
              faculty_changes: 1,
              affected_faculty: 2,
              affected_batches: 0,
              room_changes: 0,
              unaffected_sessions_moved: 0,
              unchanged_sessions: 67,
              idle_gap_delta: 0,
              workload_imbalance_delta: 0,
              time_deviation_minutes: 0,
              before_quality_score: 91.5,
              after_quality_score: 91.5,
            },
            validation_passed: true,
            status: 'pending',
            created_at: '',
          },
        ],
        created_at: '',
      },
    ]);
  });

  it('renders dashboard metrics and navigates across sidebar routes', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('Schedulix Command Center')).toBeInTheDocument();
    expect(screen.getByText('68/68')).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /Departments/i }));
    expect(await screen.findByText('Computer Science')).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /Export Center/i }));
    expect(await screen.findByText('PDF Timetable Export (ReportLab)')).toBeInTheDocument();
  });

  it('supports Batch, Faculty, and Room views plus manual edit rejection', async () => {
    const user = userEvent.setup();
    vi.mocked(schedulixApi.updateSession).mockRejectedValueOnce({
      isAxiosError: true,
      response: {
        data: {
          error: {
            code: 'CONFLICT',
            message: 'Faculty double-booking detected on Monday 09:00-10:00.',
            details: {
              conflicts: ['Faculty double-booking detected on Monday 09:00-10:00.'],
              alternatives: [],
            },
          },
        },
      },
    });

    render(
      <MemoryRouter initialEntries={['/explorer']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('CS301')).toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Faculty Timetable/i }));
    await waitFor(() => expect(schedulixApi.getFacultyTimetable).toHaveBeenCalled());

    await user.click(screen.getByRole('tab', { name: /Room Timetable/i }));
    await waitFor(() => expect(schedulixApi.getRoomTimetable).toHaveBeenCalled());

    // Open session edit modal and verify backend rejection alert
    await user.click(screen.getByText('CS301'));
    expect(await screen.findByText(/Validate & Save Changes/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Validate & Save Changes/i }));
    expect(await screen.findByText(/Backend Validation Rejected Proposed Edit/i)).toBeInTheDocument();
  });

  it('approves conflict resolution recommendation and triggers CSV preview', async () => {
    const user = userEvent.setup();
    vi.mocked(schedulixApi.approveRecommendation).mockResolvedValueOnce({ status: 'approved' });

    render(
      <MemoryRouter initialEntries={['/conflicts']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Disruption Score: 20/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Approve & Apply/i }));
    await waitFor(() => expect(schedulixApi.approveRecommendation).toHaveBeenCalledWith(50));

    // Navigate to CSV import and preview a CSV
    vi.mocked(schedulixApi.previewCsvImport).mockResolvedValueOnce({
      preview_id: 'prev-1',
      entity_type: 'departments',
      total_rows: 1,
      valid_count: 1,
      invalid_count: 0,
      valid_rows: [{ row_number: 2, raw: { code: 'BIO', name: 'Biotech' }, parsed: {} }],
      invalid_rows: [],
      error_csv: '',
      can_confirm: true,
    });

    await user.click(screen.getByRole('link', { name: /Data Import/i }));
    const fileInput = screen.getByLabelText(/Select CSV File/i);
    const file = new File(['code,name,description,status\nBIO,Biotech,,active'], 'depts.csv', {
      type: 'text/csv',
    });
    await user.upload(fileInput, file);
    await user.click(screen.getByRole('button', { name: /Upload & Preview/i }));
    expect(await screen.findByText(/Confirm Import \(1 valid\)/i)).toBeInTheDocument();
  });
});
