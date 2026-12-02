import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import AppLayout from './layouts/AppLayout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import EmployeesPage from './pages/EmployeesPage';
import EmployeeDetailPage from './pages/EmployeeDetailPage';
import BrandsPage from './pages/BrandsPage';
import ProcessesPage from './pages/ProcessesPage';
import PodsPage from './pages/PodsPage';
import AssignmentsPage from './pages/AssignmentsPage';
import WorkingRulesPage from './pages/WorkingRulesPage';
import LeaveManagementPage from './pages/LeaveManagementPage';
import HolidaysPage from './pages/HolidaysPage';
import MonthlyRosterPage from './pages/MonthlyRosterPage';
import ConflictsPage from './pages/ConflictsPage';
import ReportsPage from './pages/ReportsPage';
import SettingsPage from './pages/SettingsPage';

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-600">
        Loading SmartRoster...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="employees" element={<EmployeesPage />} />
              <Route path="employees/:id" element={<EmployeeDetailPage />} />
              <Route path="brands" element={<BrandsPage />} />
              <Route path="processes" element={<ProcessesPage />} />
              <Route path="pods" element={<PodsPage />} />
              <Route path="assignments" element={<AssignmentsPage />} />
              <Route path="working-rules" element={<WorkingRulesPage />} />
              <Route path="leaves" element={<LeaveManagementPage />} />
              <Route path="holidays" element={<HolidaysPage />} />
              <Route path="rosters" element={<MonthlyRosterPage />} />
              <Route path="conflicts" element={<ConflictsPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
