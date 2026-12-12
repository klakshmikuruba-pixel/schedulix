import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { AUTH_TOKEN_KEY, AUTH_USER_KEY, schedulixApi } from '../services/api';

vi.mock('../services/api', async () => {
  const actual = await vi.importActual<typeof import('../services/api')>('../services/api');
  return {
    ...actual,
    schedulixApi: {
      ...actual.schedulixApi,
      login: vi.fn(),
      getMe: vi.fn(),
      logout: vi.fn(),
      getStudentOptions: vi.fn(),
      getStudentTimetable: vi.fn(),
      getFacultyDashboard: vi.fn(),
      getFacultyPortalRooms: vi.fn(),
      getFacultyRequests: vi.fn(),
      submitFacultyRequest: vi.fn(),
      getAdminFacultyRequests: vi.fn(),
      getAdminFacultyRequestDetail: vi.fn(),
      decideAdminFacultyRequest: vi.fn(),
      getAnalyticsOverview: vi.fn(),
      getDepartments: vi.fn(),
      createDepartment: vi.fn(),
      getAcademicYears: vi.fn(),
      getSemesters: vi.fn(),
      getConfiguration: vi.fn(),
      getBatches: vi.fn(),
      getSubjects: vi.fn(),
      getFaculty: vi.fn(),
      deactivateFaculty: vi.fn(),
      reactivateFaculty: vi.fn(),
      deleteFaculty: vi.fn(),
      getRooms: vi.fn(),
      getImportTemplates: vi.fn(),
      previewCsvImport: vi.fn(),
      confirmCsvImport: vi.fn(),
      getTimetables: vi.fn(),
      publishTimetable: vi.fn(),
      deleteTimetable: vi.fn(),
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

const mockAdminUser = {
  id: 1,
  email: 'admin@schedulix.edu',
  full_name: 'System Administrator',
  role: 'admin' as const,
  faculty_id: null,
  is_active: true,
};

const mockFacultyUser = {
  id: 2,
  email: 'anita@schedulix.edu',
  full_name: 'Dr. Anita Sharma',
  role: 'faculty' as const,
  faculty_id: 1,
  faculty_name: 'Dr. Anita Sharma',
  department_name: 'Computer Science',
  is_active: true,
};

const mockSemesters = [
  { id: 2, academic_year_id: 1, name: '1st Semester – Odd', semester_number: 1, is_current: false, status: 'active' as const },
  { id: 3, academic_year_id: 1, name: '2nd Semester – Even', semester_number: 2, is_current: false, status: 'active' as const },
  { id: 1, academic_year_id: 1, name: '3rd Semester – Odd', semester_number: 3, is_current: false, status: 'active' as const },
  { id: 4, academic_year_id: 1, name: '4th Semester – Even', semester_number: 4, is_current: false, status: 'active' as const },
  { id: 5, academic_year_id: 1, name: '5th Semester – Odd', semester_number: 5, is_current: false, status: 'active' as const },
  { id: 6, academic_year_id: 1, name: '6th Semester – Even', semester_number: 6, is_current: false, status: 'active' as const },
  { id: 7, academic_year_id: 1, name: '7th Semester – Odd', semester_number: 7, is_current: false, status: 'active' as const },
  { id: 8, academic_year_id: 1, name: '8th Semester – Even', semester_number: 8, is_current: false, status: 'active' as const },
];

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

function setSessionUser(user: typeof mockAdminUser | typeof mockFacultyUser) {
  localStorage.setItem(AUTH_TOKEN_KEY, 'test-jwt-token');
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(user));
  vi.mocked(schedulixApi.getMe).mockResolvedValue(user);
}

describe('Schedulix Frontend Portals & Workflows', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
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
    vi.mocked(schedulixApi.getAcademicYears).mockResolvedValue([
      { id: 1, name: '2026-2027', is_current: true, status: 'active' },
    ]);
    vi.mocked(schedulixApi.getSemesters).mockResolvedValue(mockSemesters);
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
        has_account: true,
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
    vi.mocked(schedulixApi.getAdminFacultyRequests).mockResolvedValue([]);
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

  it('renders public landing page, role selection, and student published timetable', async () => {
    const user = userEvent.setup();
    vi.mocked(schedulixApi.getStudentOptions).mockResolvedValue({
      departments: [{ id: 1, code: 'CSE', name: 'Computer Science' }],
      semesters: mockSemesters.map(({ id, name, semester_number, academic_year_id }) => ({
        id,
        name,
        semester_number,
        academic_year_id,
      })),
      batches: [
        {
          id: 1,
          name: 'CSE-3A',
          department_id: 1,
          department_code: 'CSE',
          department_name: 'Computer Science',
          semester_id: 1,
          semester_number: 3,
          semester_name: '3rd Semester – Odd',
          section: 'A',
        },
      ],
    });
    vi.mocked(schedulixApi.getStudentTimetable).mockResolvedValue({
      has_published_timetable: true,
      timetable_id: 1,
      timetable_name: 'Master Academic Timetable',
      timetable_version: 1,
      batch: {
        id: 1,
        name: 'CSE-3A',
        department_id: 1,
        department_code: 'CSE',
        department_name: 'Computer Science',
        semester_id: 1,
        semester_number: 3,
        semester_name: '3rd Semester – Odd',
        section: 'A',
      },
      working_days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
      time_slots: [
        { slot_id: 0, day_of_week: 'Monday', slot_index: 0, start_time: '09:00', end_time: '10:00', period_block: 0 },
      ],
      sessions: [
        {
          id: 101,
          day_of_week: 'Monday',
          start_time: '09:00',
          end_time: '10:00',
          duration_minutes: 60,
          session_type: 'lecture',
          subject_code: 'CS301',
          subject_name: 'Data Structures & Algorithms',
          faculty_name: 'Dr. Anita Sharma',
          room_name: 'LH-101',
          room_building: 'Academic Block A',
          room_type: 'Classroom',
          slot_index: 0,
          slot_span: 1,
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Smarter Timetables\./i)).toBeInTheDocument();
    expect(screen.getByText(/Seamless Campuses\./i)).toBeInTheDocument();
    expect(screen.getByText(/Weekly Schedule Matrix/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Explore Features/i })).toHaveAttribute('href', '#features');
    expect(screen.getByText(/Make Academic Scheduling Effortless\./i)).toBeInTheDocument();

    // Verify all 4 landing nav section links exist & toggle motion button works
    expect(screen.getAllByRole('link', { name: /^Features$/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: /^How It Works$/i }).length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: /^Benefits$/i }).length).toBeGreaterThan(0);

    await user.click(screen.getByRole('button', { name: /Pause 3D Motion/i }));
    expect(screen.getByRole('button', { name: /Resume 3D Motion/i })).toBeInTheDocument();

    await user.click(screen.getAllByRole('link', { name: /Get Started/i })[0]);
    expect(await screen.findByText('Select Your Role')).toBeInTheDocument();
    expect(screen.getByText('Student Portal')).toBeInTheDocument();
    expect(screen.getByText('Faculty Portal')).toBeInTheDocument();
    expect(screen.getByText('Administrator Portal')).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /View Published Timetable/i }));
    expect(await screen.findByText('Find Your Published Weekly Timetable')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^Go$/i }));
    expect((await screen.findAllByText('CS301')).length).toBeGreaterThan(0);
  });

  it('renders authenticated faculty dashboard and submits unavailability request', async () => {
    const user = userEvent.setup();
    setSessionUser(mockFacultyUser);
    vi.mocked(schedulixApi.getFacultyDashboard).mockResolvedValue({
      faculty: {
        id: 1,
        name: 'Dr. Anita Sharma',
        email: 'anita@schedulix.edu',
        designation: 'Professor',
        department_name: 'Computer Science',
        max_weekly_workload: 18,
        status: 'active',
      },
      timetable_id: 1,
      timetable_name: 'Master Academic Timetable',
      timetable_status: 'published',
      timetable_version: 1,
      working_days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
      time_slots: mockGrid.time_slots,
      today_day: 'Monday',
      todays_classes: mockGrid.sessions,
      upcoming_classes: mockGrid.sessions,
      weekly_sessions: mockGrid.sessions,
      weekly_teaching_hours: 1,
      request_summary: { total: 0, pending: 0, approved: 0, rejected: 0, resolved: 0 },
    });
    vi.mocked(schedulixApi.getFacultyRequests).mockResolvedValue([]);
    vi.mocked(schedulixApi.getFacultyPortalRooms).mockResolvedValue([]);
    vi.mocked(schedulixApi.submitFacultyRequest).mockResolvedValue({
      id: 9,
      faculty_id: 1,
      faculty_name: 'Dr. Anita Sharma',
      faculty_email: 'anita@schedulix.edu',
      request_type: 'leave_unavailability',
      reason: 'Medical leave',
      status: 'pending',
      session_snapshot: {},
      applied_changes: {},
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });

    render(
      <MemoryRouter initialEntries={['/faculty/dashboard']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('Schedulix Faculty Portal')).toBeInTheDocument();
    expect(screen.getByText('1h')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Request Leave \/ Unavailability/i }));
    await user.type(screen.getByLabelText(/Unavailable Date/i), '2026-12-21');
    await user.type(screen.getByLabelText(/Reason \*/i), 'Medical leave');
    await user.click(screen.getByRole('button', { name: /Submit Unavailability Request/i }));
    await waitFor(() => expect(schedulixApi.submitFacultyRequest).toHaveBeenCalled());
  });

  it('renders admin dashboard, confirms removal of Optimization & ICS, and navigates routes', async () => {
    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
    render(
      <MemoryRouter initialEntries={['/admin/dashboard']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('Schedulix Command Center')).toBeInTheDocument();
    expect(screen.getByText('68/68')).toBeInTheDocument();

    // Optimization sidebar item must not exist
    expect(screen.queryByRole('link', { name: /Optimization/i })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Faculty Requests/i })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /Departments/i }));
    expect(await screen.findByText('Computer Science')).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: /Export Center/i }));
    expect(await screen.findByText('PDF Timetable Export (ReportLab)')).toBeInTheDocument();
    expect(screen.queryByText(/ICS Calendar/i)).not.toBeInTheDocument();
  });

  it('supports Batch, Faculty, and Room views plus manual edit rejection', async () => {
    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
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
      <MemoryRouter initialEntries={['/admin/explorer']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('CS301')).toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /Faculty Timetable/i }));
    await waitFor(() => expect(schedulixApi.getFacultyTimetable).toHaveBeenCalled());

    await user.click(screen.getByRole('tab', { name: /Room Timetable/i }));
    await waitFor(() => expect(schedulixApi.getRoomTimetable).toHaveBeenCalled());

    await user.click(screen.getByText('CS301'));
    expect(await screen.findByText(/Validate & Save Changes/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Validate & Save Changes/i }));
    expect(await screen.findByText(/Backend Validation Rejected Proposed Edit/i)).toBeInTheDocument();
  });

  it('approves conflict resolution recommendation and triggers CSV preview', async () => {
    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
    vi.mocked(schedulixApi.approveRecommendation).mockResolvedValueOnce({ status: 'approved' });

    render(
      <MemoryRouter initialEntries={['/admin/conflicts']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText(/Disruption Score: 20/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Approve & Apply/i }));
    await waitFor(() => expect(schedulixApi.approveRecommendation).toHaveBeenCalledWith(50));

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

  it('displays all 8 semesters in Student Portal selector', async () => {
    vi.mocked(schedulixApi.getStudentOptions).mockResolvedValue({
      departments: [{ id: 1, code: 'CSE', name: 'Computer Science' }],
      semesters: mockSemesters.map(({ id, name, semester_number, academic_year_id }) => ({
        id,
        name,
        semester_number,
        academic_year_id,
      })),
      batches: [],
    });

    render(
      <MemoryRouter initialEntries={['/student']}>
        <App />
      </MemoryRouter>
    );

    const stuSemSelect = await screen.findByLabelText(/Semester/i);
    expect(stuSemSelect.querySelectorAll('option')).toHaveLength(8);
    expect(screen.getByText(/Sem 1 — 1st Semester – Odd/i)).toBeInTheDocument();
    expect(screen.getByText(/Sem 8 — 8th Semester – Even/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/No active batches are currently registered for the selected department and semester/i)
    ).toBeInTheDocument();
  });

  it('displays all 8 semesters in Admin Subjects modal and Settings page', async () => {
    vi.mocked(schedulixApi.getSubjects).mockResolvedValue([
      {
        id: 1,
        code: 'CS701',
        name: 'Distributed Systems',
        department_id: 1,
        semester_id: 7,
        semester_number: 7,
        semester_name: '7th Semester – Odd',
        subject_type: 'theory',
        weekly_lecture_hours: 3,
        weekly_laboratory_hours: 0,
        lecture_duration: 60,
        laboratory_duration: 120,
        required_room_type: 'Classroom',
        required_lab_room_type: 'Computer Laboratory',
        equipment_requirements: [],
        is_demanding: false,
        qualified_faculty_ids: [],
        qualified_faculty: [],
      },
    ]);
    vi.mocked(schedulixApi.getConfiguration).mockResolvedValue({
      id: 1,
      institution_name: 'Schedulix Institute of Technology',
      working_days: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
      start_time: '09:00',
      end_time: '17:00',
      slot_duration_minutes: 60,
      lunch_break_start: '13:00',
      lunch_break_end: '14:00',
      timezone: 'Asia/Kolkata',
      academic_year_id: 1,
      semester_id: 1,
      other_breaks: [],
      holidays: [],
      solver_weights: {},
      disruption_weights: { moved_sessions: 10, faculty_changes: 20, room_changes: 15 },
      is_active: true,
    });

    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
    render(
      <MemoryRouter initialEntries={['/admin/subjects']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('CS701')).toBeInTheDocument();
    const semFilter = screen.getByLabelText(/Filter by semester/i);
    expect(semFilter.querySelectorAll('option')).toHaveLength(9); // All Semesters + 1..8

    await user.click(screen.getByRole('button', { name: /Add Subject/i }));
    const modalSemSelect = await screen.findByLabelText(/Semester/i, { selector: 'select#s-sem' });
    expect(modalSemSelect.querySelectorAll('option')).toHaveLength(8);
    await user.click(screen.getByRole('button', { name: /Cancel/i }));

    await user.click(screen.getByRole('link', { name: /Settings/i }));
    expect(await screen.findByText(/Academic Years & Semesters \(1–8\)/i)).toBeInTheDocument();
    expect(await screen.findByText('5th Semester – Odd')).toBeInTheDocument();
    expect(screen.getByText('8th Semester – Even')).toBeInTheDocument();
  });

  it('displays Faculty login statuses/Create Login and confirms Timetable deletion', async () => {
    vi.mocked(schedulixApi.getFaculty).mockResolvedValue([
      {
        id: 1,
        name: 'Dr. Anita Sharma',
        email: 'anita.sharma@schedulix.edu',
        department_id: 1,
        designation: 'Professor',
        max_weekly_workload: 18,
        unavailable_days: [],
        unavailable_time_slots: [],
        status: 'active',
        qualified_subject_ids: [],
        qualified_subjects: [],
        availability_windows: [],
        has_account: true,
      },
      {
        id: 2,
        name: 'Prof. Rohan Kulkarni',
        email: 'rohan.kulkarni@schedulix.edu',
        department_id: 1,
        designation: 'Assistant Professor',
        max_weekly_workload: 18,
        unavailable_days: [],
        unavailable_time_slots: [],
        status: 'active',
        qualified_subject_ids: [],
        qualified_subjects: [],
        availability_windows: [],
        has_account: false,
      },
      {
        id: 3,
        name: 'Former Faculty',
        email: 'former@schedulix.edu',
        department_id: 1,
        designation: 'Lecturer',
        max_weekly_workload: 12,
        unavailable_days: [],
        unavailable_time_slots: [],
        status: 'inactive',
        qualified_subject_ids: [],
        qualified_subjects: [],
        availability_windows: [],
        has_account: false,
      },
    ]);
    vi.mocked(schedulixApi.getTimetables).mockResolvedValue([
      {
        id: 9,
        name: 'Master Academic Timetable',
        version: 2,
        academic_year_id: 1,
        semester_id: 5,
        department_id: 1,
        academic_year_name: '2026-2027',
        semester_name: '5th Semester – Odd',
        semester_number: 5,
        department_name: 'Computer Science',
        department_code: 'CSE',
        batch_names: ['CSE-5A', 'CSE-5B'],
        status: 'draft',
        solver_status: 'OPTIMAL',
        generation_time_ms: 210,
        quality_score: 90,
        soft_penalty: 0,
        required_sessions_count: 10,
        scheduled_sessions_count: 10,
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
    vi.mocked(schedulixApi.deleteTimetable).mockResolvedValue({
      deleted: true,
      id: 9,
      message: "Timetable 'Master Academic Timetable' (v2) has been deleted.",
    });

    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
    render(
      <MemoryRouter initialEntries={['/admin/faculty']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('Login Enabled')).toBeInTheDocument();
    expect(screen.getAllByText('No Login')).toHaveLength(2);
    expect(screen.getByRole('button', { name: /Create login for Prof\. Rohan Kulkarni/i })).toBeInTheDocument();

    // Navigate to Timetable Generator and delete timetable with confirmation modal details
    await user.click(screen.getByRole('link', { name: /Timetable Generator/i }));
    const deleteBtn = await screen.findByRole('button', {
      name: /Delete timetable Master Academic Timetable v2/i,
    });
    await user.click(deleteBtn);

    expect(await screen.findByText('Confirm Timetable Deletion')).toBeInTheDocument();
    expect(screen.getByText('CSE-5A, CSE-5B')).toBeInTheDocument();
    expect(screen.getAllByText(/Sem 5 — 5th Semester – Odd/i).length).toBeGreaterThanOrEqual(2);

    vi.mocked(schedulixApi.getTimetables).mockResolvedValue([]);
    await user.click(screen.getByRole('button', { name: /^Delete Timetable$/i }));
    await waitFor(() => expect(schedulixApi.deleteTimetable).toHaveBeenCalledWith(9));
  });

  it('supports Faculty deactivation, reactivation, blocked delete warning, and safe deletion', async () => {
    const activeWithHistory = {
      id: 1,
      name: 'Dr. Anita Sharma',
      email: 'anita.sharma@schedulix.edu',
      department_id: 1,
      department_name: 'Computer Science',
      designation: 'Professor',
      max_weekly_workload: 18,
      unavailable_days: [],
      unavailable_time_slots: [],
      status: 'active' as const,
      qualified_subject_ids: [],
      qualified_subjects: [],
      availability_windows: [],
      has_account: true,
      can_delete: false,
      delete_block_reason: 'Cannot permanently delete faculty: 4 scheduled timetable session(s). Deactivate instead.',
    };
    const unusedFaculty = {
      id: 2,
      name: 'Unused Guest Faculty',
      email: 'guest@schedulix.edu',
      department_id: 1,
      department_name: 'Computer Science',
      designation: 'Lecturer',
      max_weekly_workload: 10,
      unavailable_days: [],
      unavailable_time_slots: [],
      status: 'active' as const,
      qualified_subject_ids: [],
      qualified_subjects: [],
      availability_windows: [],
      has_account: false,
      can_delete: true,
      delete_block_reason: null,
    };
    const inactiveFaculty = {
      id: 3,
      name: 'Former Faculty',
      email: 'former@schedulix.edu',
      department_id: 1,
      department_name: 'Computer Science',
      designation: 'Professor',
      max_weekly_workload: 16,
      unavailable_days: [],
      unavailable_time_slots: [],
      status: 'inactive' as const,
      qualified_subject_ids: [],
      qualified_subjects: [],
      availability_windows: [],
      has_account: true,
      can_delete: false,
      delete_block_reason: 'Cannot permanently delete: historical audit history exists. Deactivate instead.',
    };

    vi.mocked(schedulixApi.getFaculty).mockResolvedValue([
      activeWithHistory,
      unusedFaculty,
      inactiveFaculty,
    ]);
    vi.mocked(schedulixApi.deactivateFaculty).mockResolvedValue({
      ...activeWithHistory,
      status: 'inactive',
    });
    vi.mocked(schedulixApi.reactivateFaculty).mockResolvedValue({
      ...inactiveFaculty,
      status: 'active',
    });
    vi.mocked(schedulixApi.deleteFaculty).mockResolvedValue({
      deleted: true,
      id: 2,
      message: "Faculty 'Unused Guest Faculty' deleted.",
    });

    const user = userEvent.setup();
    setSessionUser(mockAdminUser);
    render(
      <MemoryRouter initialEntries={['/admin/faculty']}>
        <App />
      </MemoryRouter>
    );

    expect(await screen.findByText('Blocked (Inactive)')).toBeInTheDocument();
    expect(screen.getByText('anita.sharma@schedulix.edu')).toBeInTheDocument();

    // Clicking blocked delete recommends deactivation
    await user.click(screen.getByRole('button', { name: /Delete blocked for Dr\. Anita Sharma/i }));
    expect(await screen.findByText(/Permanent deletion blocked/i)).toBeInTheDocument();

    // Deactivate active faculty via confirmation dialog
    await user.click(screen.getByRole('button', { name: /Deactivate Dr\. Anita Sharma/i }));
    expect(await screen.findByText('Deactivate Faculty Member')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^Deactivate$/i }));
    await waitFor(() => expect(schedulixApi.deactivateFaculty).toHaveBeenCalledWith(1));

    // Reactivate inactive faculty via confirmation dialog
    await user.click(screen.getByRole('button', { name: /Reactivate Former Faculty/i }));
    expect(await screen.findByText('Reactivate Faculty Member')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^Reactivate$/i }));
    await waitFor(() => expect(schedulixApi.reactivateFaculty).toHaveBeenCalledWith(3));

    // Permanently delete dependency-free faculty via confirmation dialog
    await user.click(screen.getByRole('button', { name: /^Delete Unused Guest Faculty$/i }));
    expect(await screen.findByText('Permanently Delete Faculty Member')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Delete Permanently/i }));
    await waitFor(() => expect(schedulixApi.deleteFaculty).toHaveBeenCalledWith(2));
  });
});
