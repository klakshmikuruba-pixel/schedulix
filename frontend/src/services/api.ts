import axios, { AxiosError } from 'axios';
import type {
  AcademicYear,
  AnalyticsOverview,
  ApiErrorPayload,
  AuthUser,
  Batch,
  ConflictReport,
  CsvImportPreview,
  Department,
  EntityTimetableResponse,
  Faculty,
  FacultyAccountStatus,
  FacultyDashboardData,
  FacultyRequestDetail,
  FacultyRequestItem,
  FacultyRoomOption,
  InstitutionalConfiguration,
  ReschedulingRecommendation,
  Room,
  SchedulingJob,
  Semester,
  SessionAlternative,
  StudentSelectionOptions,
  StudentTimetableResponse,
  Subject,
  Timetable,
  TimetableDetail,
  TokenResponse,
  UserRole,
  ValidationSummary,
} from '../types';

export const AUTH_TOKEN_KEY = 'schedulix_auth_token';
export const AUTH_USER_KEY = 'schedulix_auth_user';

const DEFAULT_API_BASE_URL = import.meta.env.DEV
  ? '/api'
  : 'https://schedulix-8h2x.onrender.com/api';

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, '');

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(AUTH_TOKEN_KEY);
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export interface ParsedApiError {
  message: string;
  code: string;
  details?: Record<string, unknown>;
}

export function extractApiError(err: unknown): ParsedApiError {
  if (axios.isAxiosError(err)) {
    const ax = err as AxiosError<ApiErrorPayload>;
    const payload = ax.response?.data?.error;
    if (payload) {
      return {
        message: payload.message,
        code: payload.code,
        details: payload.details,
      };
    }
    return { message: ax.message || 'Network request failed', code: 'NETWORK_ERROR' };
  }
  if (err instanceof Error) {
    return { message: err.message, code: 'CLIENT_ERROR' };
  }
  return { message: 'An unexpected error occurred', code: 'UNKNOWN' };
}

export const schedulixApi = {
  // Authentication
  login: (data: { email: string; password: string; expected_role?: UserRole }) =>
    apiClient.post<TokenResponse>('/auth/login', data).then((r) => r.data),
  getMe: () => apiClient.get<AuthUser>('/auth/me').then((r) => r.data),
  logout: () => apiClient.post<{ logged_out: boolean }>('/auth/logout').then((r) => r.data),

  // Student Portal (Public Read-Only)
  getStudentOptions: (params?: { department_id?: number; semester_id?: number }) =>
    apiClient
      .get<StudentSelectionOptions>('/student/options', { params })
      .then((r) => r.data),
  getStudentTimetable: (batchId: number) =>
    apiClient
      .get<StudentTimetableResponse>('/student/timetable', { params: { batch_id: batchId } })
      .then((r) => r.data),

  // Faculty Portal (Authenticated Faculty)
  getFacultyDashboard: () =>
    apiClient.get<FacultyDashboardData>('/faculty-portal/dashboard').then((r) => r.data),
  getFacultyPortalRooms: () =>
    apiClient.get<FacultyRoomOption[]>('/faculty-portal/rooms').then((r) => r.data),
  getFacultyRequests: () =>
    apiClient.get<FacultyRequestItem[]>('/faculty-portal/requests').then((r) => r.data),
  submitFacultyRequest: (data: {
    request_type: 'leave_unavailability' | 'timetable_change';
    requested_date?: string;
    day_of_week?: string;
    session_id?: number;
    requested_change?: string;
    reason: string;
    preferred_day?: string;
    preferred_start_time?: string;
    preferred_room_id?: number;
    preferred_alternative?: string;
    faculty_remarks?: string;
  }) => apiClient.post<FacultyRequestItem>('/faculty-portal/requests', data).then((r) => r.data),

  // Admin Faculty Requests
  getAdminFacultyRequests: (status?: string) =>
    apiClient
      .get<FacultyRequestItem[]>('/admin/faculty-requests', {
        params: status ? { status } : undefined,
      })
      .then((r) => r.data),
  getAdminFacultyRequestDetail: (requestId: number) =>
    apiClient
      .get<FacultyRequestDetail>(`/admin/faculty-requests/${requestId}`)
      .then((r) => r.data),
  decideAdminFacultyRequest: (
    requestId: number,
    data: {
      decision: 'approve' | 'reject' | 'resolve';
      admin_remarks?: string;
      target_day?: string;
      target_start_time?: string;
      target_room_id?: number;
      target_faculty_id?: number;
    }
  ) =>
    apiClient
      .post<FacultyRequestItem>(`/admin/faculty-requests/${requestId}/decide`, data)
      .then((r) => r.data),

  // Health & Config
  getHealth: () => apiClient.get<{ status: string; database: string }>('/health').then((r) => r.data),
  getConfiguration: () =>
    apiClient.get<InstitutionalConfiguration>('/configuration').then((r) => r.data),
  updateConfiguration: (data: Partial<InstitutionalConfiguration>) =>
    apiClient.put<InstitutionalConfiguration>('/configuration', data).then((r) => r.data),
  getAcademicYears: () => apiClient.get<AcademicYear[]>('/academic-years').then((r) => r.data),
  getSemesters: (academicYearId?: number) =>
    apiClient
      .get<Semester[]>('/semesters', {
        params: academicYearId ? { academic_year_id: academicYearId } : undefined,
      })
      .then((r) => r.data),
  updateSemester: (id: number, data: Partial<Semester>) =>
    apiClient.put<Semester>(`/semesters/${id}`, data).then((r) => r.data),
  seedYearSemesters: (yearId: number) =>
    apiClient.post<Semester[]>(`/academic-years/${yearId}/seed-semesters`).then((r) => r.data),

  // Departments
  getDepartments: (search?: string) =>
    apiClient.get<Department[]>('/departments', { params: { search } }).then((r) => r.data),
  createDepartment: (data: Omit<Department, 'id' | 'created_at' | 'updated_at'>) =>
    apiClient.post<Department>('/departments', data).then((r) => r.data),
  updateDepartment: (id: number, data: Partial<Department>) =>
    apiClient.put<Department>(`/departments/${id}`, data).then((r) => r.data),
  deleteDepartment: (id: number) =>
    apiClient.delete(`/departments/${id}`).then((r) => r.data),

  // Batches
  getBatches: (params?: { department_id?: number; semester_id?: number; search?: string }) =>
    apiClient.get<Batch[]>('/batches', { params }).then((r) => r.data),
  createBatch: (data: Record<string, unknown>) =>
    apiClient.post<Batch>('/batches', data).then((r) => r.data),
  updateBatch: (id: number, data: Record<string, unknown>) =>
    apiClient.put<Batch>(`/batches/${id}`, data).then((r) => r.data),
  deleteBatch: (id: number) => apiClient.delete(`/batches/${id}`).then((r) => r.data),

  // Subjects
  getSubjects: (params?: {
    department_id?: number;
    semester_id?: number;
    semester_number?: number;
    search?: string;
  }) => apiClient.get<Subject[]>('/subjects', { params }).then((r) => r.data),
  createSubject: (data: Record<string, unknown>) =>
    apiClient.post<Subject>('/subjects', data).then((r) => r.data),
  updateSubject: (id: number, data: Record<string, unknown>) =>
    apiClient.put<Subject>(`/subjects/${id}`, data).then((r) => r.data),
  deleteSubject: (id: number) => apiClient.delete(`/subjects/${id}`).then((r) => r.data),

  // Faculty
  getFaculty: (params?: { department_id?: number; status?: string; search?: string }) =>
    apiClient.get<Faculty[]>('/faculty', { params }).then((r) => r.data),
  createFaculty: (data: Record<string, unknown>) =>
    apiClient.post<Faculty>('/faculty', data).then((r) => r.data),
  updateFaculty: (id: number, data: Record<string, unknown>) =>
    apiClient.put<Faculty>(`/faculty/${id}`, data).then((r) => r.data),
  deactivateFaculty: (id: number) =>
    apiClient.post<Faculty>(`/faculty/${id}/deactivate`).then((r) => r.data),
  reactivateFaculty: (id: number) =>
    apiClient.post<Faculty>(`/faculty/${id}/reactivate`).then((r) => r.data),
  deleteFaculty: (id: number) => apiClient.delete(`/faculty/${id}`).then((r) => r.data),
  getFacultyAccount: (id: number) =>
    apiClient.get<FacultyAccountStatus>(`/faculty/${id}/account`).then((r) => r.data),
  provisionFacultyAccount: (id: number, data: { password: string; is_active?: boolean }) =>
    apiClient.post<FacultyAccountStatus>(`/faculty/${id}/account`, data).then((r) => r.data),

  // Rooms
  getRooms: (params?: { room_type?: string; operational_status?: string; search?: string }) =>
    apiClient.get<Room[]>('/rooms', { params }).then((r) => r.data),
  createRoom: (data: Record<string, unknown>) =>
    apiClient.post<Room>('/rooms', data).then((r) => r.data),
  updateRoom: (id: number, data: Record<string, unknown>) =>
    apiClient.put<Room>(`/rooms/${id}`, data).then((r) => r.data),
  deleteRoom: (id: number) => apiClient.delete(`/rooms/${id}`).then((r) => r.data),

  // CSV Import
  getImportTemplates: () =>
    apiClient
      .get<{ templates: Array<{ entity_type: string; headers: string[]; download_url: string }> }>(
        '/import/templates'
      )
      .then((r) => r.data),
  downloadImportTemplate: async (entityType: string) => {
    const res = await apiClient.get(`/import/templates/${entityType}`, { responseType: 'blob' });
    return res.data as Blob;
  },
  previewCsvImport: (entityType: string, file: File) => {
    const form = new FormData();
    form.append('entity_type', entityType);
    form.append('file', file);
    return apiClient.post<CsvImportPreview>('/import/preview', form).then((r) => r.data);
  },
  confirmCsvImport: (previewId: string) =>
    apiClient
      .post<{ imported_count: number; rejected_count: number; message: string; error_csv: string }>(
        '/import/confirm',
        { preview_id: previewId }
      )
      .then((r) => r.data),

  // Scheduling
  generateTimetable: (data: {
    name: string;
    academic_year_id?: number | null;
    semester_id?: number | null;
    department_id?: number | null;
    time_limit_seconds?: number;
  }) =>
    apiClient
      .post<{ job: SchedulingJob; timetable: Timetable }>('/scheduling/generate', data)
      .then((r) => r.data),
  getTimetables: () => apiClient.get<Timetable[]>('/scheduling/timetables').then((r) => r.data),
  getTimetableDetail: (id: number) =>
    apiClient.get<TimetableDetail>(`/scheduling/timetables/${id}`).then((r) => r.data),
  validateTimetable: (id: number) =>
    apiClient.post<ValidationSummary>(`/scheduling/timetables/${id}/validate`).then((r) => r.data),
  publishTimetable: (id: number) =>
    apiClient.post<Timetable>(`/scheduling/timetables/${id}/publish`).then((r) => r.data),
  deleteTimetable: (id: number) =>
    apiClient
      .delete<{ deleted: boolean; id: number; message: string }>(`/scheduling/timetables/${id}`)
      .then((r) => r.data),
  getTimetableVersions: (id: number) =>
    apiClient.get(`/scheduling/timetables/${id}/versions`).then((r) => r.data),

  // Timetable Views & Manual Editing
  getBatchTimetable: (batchId: number, timetableId?: number) =>
    apiClient
      .get<EntityTimetableResponse>(`/timetable/batch/${batchId}`, {
        params: { timetable_id: timetableId },
      })
      .then((r) => r.data),
  getFacultyTimetable: (facultyId: number, timetableId?: number) =>
    apiClient
      .get<EntityTimetableResponse>(`/timetable/faculty/${facultyId}`, {
        params: { timetable_id: timetableId },
      })
      .then((r) => r.data),
  getRoomTimetable: (roomId: number, timetableId?: number) =>
    apiClient
      .get<EntityTimetableResponse>(`/timetable/room/${roomId}`, {
        params: { timetable_id: timetableId },
      })
      .then((r) => r.data),
  updateSession: (
    sessionId: number,
    data: {
      day_of_week?: string;
      start_time?: string;
      room_id?: number;
      faculty_id?: number;
      notes?: string;
    }
  ) => apiClient.put(`/timetable/sessions/${sessionId}`, data).then((r) => r.data),
  getSessionAlternatives: (sessionId: number) =>
    apiClient
      .get<{ session_id: number; alternatives: SessionAlternative[] }>(
        `/timetable/sessions/${sessionId}/alternatives`
      )
      .then((r) => r.data),

  // Conflicts
  getConflicts: (timetableId?: number) =>
    apiClient
      .get<ConflictReport[]>('/conflicts', { params: { timetable_id: timetableId } })
      .then((r) => r.data),
  reportFacultyUnavailability: (data: {
    timetable_id: number;
    faculty_id: number;
    day_of_week: string;
    start_time: string;
    end_time: string;
    reason: string;
  }) => apiClient.post<ConflictReport>('/conflicts/faculty-unavailability', data).then((r) => r.data),
  reportRoomOutage: (data: {
    timetable_id: number;
    room_id: number;
    day_of_week: string;
    start_time: string;
    end_time: string;
    reason: string;
  }) => apiClient.post<ConflictReport>('/conflicts/room-outage', data).then((r) => r.data),
  regenerateRecommendations: (conflictId: number) =>
    apiClient
      .post<ReschedulingRecommendation[]>(`/conflicts/${conflictId}/recommendations`)
      .then((r) => r.data),
  approveRecommendation: (recId: number) =>
    apiClient.post(`/conflicts/recommendations/${recId}/approve`).then((r) => r.data),
  rejectRecommendation: (recId: number) =>
    apiClient.post(`/conflicts/recommendations/${recId}/reject`).then((r) => r.data),

  // Analytics
  getAnalyticsOverview: (timetableId?: number) =>
    apiClient
      .get<AnalyticsOverview>('/analytics/overview', { params: { timetable_id: timetableId } })
      .then((r) => r.data),
  getFacultyUtilization: (timetableId?: number) =>
    apiClient
      .get('/analytics/faculty-utilization', { params: { timetable_id: timetableId } })
      .then((r) => r.data),
  getRoomUtilization: (timetableId?: number) =>
    apiClient
      .get('/analytics/room-utilization', { params: { timetable_id: timetableId } })
      .then((r) => r.data),
  getSchedulingQuality: (timetableId?: number) =>
    apiClient
      .get('/analytics/scheduling-quality', { params: { timetable_id: timetableId } })
      .then((r) => r.data),

  // Export URLs & Authenticated PDF Download
  getPdfExportUrl: (timetableId: number, scope: string, entityId?: number) => {
    const qs = new URLSearchParams({ scope });
    if (entityId !== undefined) qs.set('entity_id', String(entityId));
    return `${API_BASE_URL}/export/timetable/${timetableId}/pdf?${qs.toString()}`;
  },
  downloadPdfExport: async (timetableId: number, scope: string, entityId?: number) => {
    const res = await apiClient.get(`/export/timetable/${timetableId}/pdf`, {
      params: { scope, ...(entityId !== undefined ? { entity_id: entityId } : {}) },
      responseType: 'blob',
    });
    return res.data as Blob;
  },
};
