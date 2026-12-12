import { Navigate, Route, Routes } from 'react-router-dom';
import { ToastProvider } from './contexts/ToastContext';
import { AppLayout } from './layouts/AppLayout';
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
import { OptimizationPage } from './pages/OptimizationPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { ExportCenterPage } from './pages/ExportCenterPage';
import { SettingsPage } from './pages/SettingsPage';

export default function App() {
  return (
    <ToastProvider>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/departments" element={<DepartmentsPage />} />
          <Route path="/batches" element={<BatchesPage />} />
          <Route path="/subjects" element={<SubjectsPage />} />
          <Route path="/faculty" element={<FacultyPage />} />
          <Route path="/rooms" element={<RoomsPage />} />
          <Route path="/import" element={<DataImportPage />} />
          <Route path="/generator" element={<TimetableGeneratorPage />} />
          <Route path="/explorer" element={<TimetableExplorerPage />} />
          <Route path="/conflicts" element={<ConflictsPage />} />
          <Route path="/optimization" element={<OptimizationPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/exports" element={<ExportCenterPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </ToastProvider>
  );
}
