import { DocumentReaderPage } from './features/documents/DocumentReaderPage';
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router';
import { Layout } from './components/Layout';
import { AuthProvider } from './features/auth/AuthProvider';
import { LoginPage } from './features/auth/LoginPage';
import { RegisterPage } from './features/auth/RegisterPage';
import { RequireAuth } from './features/auth/RequireAuth';
import { ClassesPage } from './features/classes/ClassesPage';
import { PlayerPage } from './features/player/PlayerPage';
import { RemediationPage } from './features/remediation/RemediationPage';
import { ClassDashboardPage } from './features/stats/ClassDashboardPage';
import { ClassDetailPage } from './features/sessions/ClassDetailPage';
import { SessionEditorPage } from './features/sessions/SessionEditorPage';
import { SessionPage } from './features/sessions/SessionPage';
import { ROUTES } from './lib/constants';

const router = createBrowserRouter([
  { path: ROUTES.login, element: <LoginPage /> },
  { path: ROUTES.register, element: <RegisterPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <Layout />,
        children: [
          { path: ROUTES.classes, element: <ClassesPage /> },
          { path: ROUTES.classDetail, element: <ClassDetailPage /> },
          { path: ROUTES.classDashboard, element: <ClassDashboardPage /> },
          { path: ROUTES.sessionDetail, element: <SessionPage /> },
          { path: ROUTES.sessionEditor, element: <SessionEditorPage /> },
          { path: ROUTES.sessionPlayer, element: <PlayerPage /> },
          { path: ROUTES.review, element: <RemediationPage /> },
          { path: ROUTES.documentReader, element: <DocumentReaderPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <Navigate to={ROUTES.classes} replace /> },
]);

/** Root component: authentication context and routes. */
export default function App() {
  return (
    <AuthProvider>
      <RouterProvider router={router} />
    </AuthProvider>
  );
}
