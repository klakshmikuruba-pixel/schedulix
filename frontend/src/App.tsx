import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { ToastProvider } from './contexts/ToastContext';
import { RequireRole } from './components/RequireRole';
import { AppLayout } from './layouts/AppLayout';
import { LandingPage } from './pages/LandingPage';
import { GetStartedPage } from './pages/GetStartedPage';
import { StudentPortalPage } from './pages/StudentPortalPage';
import { LoginPage } from './pages/LoginPage';
import { FacultyDashboardPage } from './pages/FacultyDashboardPage';
import { DashboardPage } from './pages/DashboardPage';
import { DepartmentsPage } from './pages/DepartmentsPage';
import { BatchesPage } from './pages/BatchesPage';
import { SubjectsPage } from './pages/SubjectsPage';
import { FacultyPage } from './pages/FacultyPage';
import { RoomsPage } from './pages/RoomsPage';
import { DataImportPage } from './pages/DataImportPage';
import { TimetableGeneratorPage } from './pages/TimetableGeneratorPage';
import { TimetableExplorerPage } from './pages/TimetableExplorerPage';
import { ConflictsPage } from './pages/ConflictsPage';
import { AdminFacultyRequestsPage } from './pages/AdminFacultyRequestsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { ExportCenterPage } from './pages/ExportCenterPage';
import { SettingsPage } from './pages/SettingsPage';

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Routes>
          {/* Public Landing, Role Selection & Student Portal */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/get-started" element={<GetStartedPage />} />
          <Route path="/student" element={<StudentPortalPage />} />

          {/* Portal Authentication */}
          <Route path="/faculty/login" element={<LoginPage role="faculty" />} />
          <Route path="/admin/login" element={<LoginPage role="admin" />} />

          {/* Authenticated Faculty Portal */}
          <Route path="/faculty" element={<RequireRole role="faculty" />}>
            <Route index element={<Navigate to="/faculty/dashboard" replace />} />
            <Route path="dashboard" element={<FacultyDashboardPage />} />
          </Route>

          {/* Authenticated Administrator Portal */}
          <Route path="/admin" element={<RequireRole role="admin" />}>
            <Route element={<AppLayout />}>
              <Route index element={<Navigate to="/admin/dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="departments" element={<DepartmentsPage />} />
              <Route path="batches" element={<BatchesPage />} />
              <Route path="subjects" element={<SubjectsPage />} />
              <Route path="faculty" element={<FacultyPage />} />
              <Route path="rooms" element={<RoomsPage />} />
              <Route path="import" element={<DataImportPage />} />
              <Route path="generator" element={<TimetableGeneratorPage />} />
              <Route path="explorer" element={<TimetableExplorerPage />} />
              <Route path="conflicts" element={<ConflictsPage />} />
              <Route path="faculty-requests" element={<AdminFacultyRequestsPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="exports" element={<ExportCenterPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ToastProvider>
    </AuthProvider>
  );
}
