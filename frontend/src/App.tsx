import React, { useEffect, useState } from 'react';
import { Layout } from './components/layout/Layout';
import { AuthPages } from './pages/AuthPages';
import { QuantumDashboardPage } from './pages/QuantumDashboardPage';
import { ArtifactUploadAndAssessPage } from './pages/ArtifactUploadAndAssessPage';
import { AssessmentResultsPage } from './pages/AssessmentResultsPage';
import { AlgorithmsAndEvidencePages } from './pages/AlgorithmsAndEvidencePages';
import { MigrationAndReportsPages } from './pages/MigrationAndReportsPages';
import { AccountAndAdminPages } from './pages/AccountAndAdminPages';
import { ClassicalPkiPage } from './pages/ClassicalPkiPage';
import { PostQuantumPage } from './pages/PostQuantumPage';
import { BenchmarkingPage } from './pages/BenchmarkingPage';
import { api } from './api/client';
import { AuthUser, qsApi } from './services/quantumshieldApi';
import { SystemInfo } from './types';

export const App: React.FC = () => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [currentTab, setCurrentTab] = useState<string>('dashboard');
  const [systemInfo, setSystemInfo] = useState<SystemInfo | null>(null);
  const [selectedArtifactId, setSelectedArtifactId] = useState<number | null>(null);
  const [selectedAssessmentId, setSelectedAssessmentId] = useState<number | null>(null);

  useEffect(() => {
    const token = localStorage.getItem('qs_token');
    if (token) {
      qsApi.me()
        .then(setUser)
        .catch(() => localStorage.removeItem('qs_token'))
        .finally(() => setAuthChecking(false));
    } else {
      setAuthChecking(false);
    }

    api.getSystemInfo().then(setSystemInfo).catch(() => {});
  }, []);

  const handleAuthenticated = (token: string, loggedUser: AuthUser) => {
    localStorage.setItem('qs_token', token);
    setUser(loggedUser);
    setCurrentTab('dashboard');
  };

  const handleLogout = async () => {
    try {
      await qsApi.logout();
    } catch {
      // ignore
    }
    localStorage.removeItem('qs_token');
    setUser(null);
    setAuthMode('login');
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#060B14] flex items-center justify-center text-sm text-cyan-400">
        Initializing QuantumShield...
      </div>
    );
  }

  if (!user) {
    return (
      <AuthPages
        mode={authMode}
        onSwitchMode={setAuthMode}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  return (
    <Layout
      currentTab={currentTab}
      onSelectTab={setCurrentTab}
      systemInfo={systemInfo}
      user={user}
      onLogout={handleLogout}
    >
      {currentTab === 'dashboard' && <QuantumDashboardPage onNavigate={setCurrentTab} />}
      {(currentTab === 'upload' || currentTab === 'process') && (
        <ArtifactUploadAndAssessPage
          mode={currentTab}
          selectedArtifactId={selectedArtifactId}
          onArtifactUploaded={(art) => setSelectedArtifactId(art.id)}
          onAssessmentCreated={(asm) => {
            setSelectedAssessmentId(asm.id);
            setCurrentTab('results');
          }}
        />
      )}
      {(currentTab === 'results' || currentTab === 'history' || currentTab === 'cert-details' || currentTab === 'chain-explorer') && (
        <AssessmentResultsPage
          view={currentTab}
          selectedAssessmentId={selectedAssessmentId}
          onSelectAssessment={setSelectedAssessmentId}
          onNavigate={setCurrentTab}
        />
      )}
      {(currentTab === 'comparison' || currentTab === 'evidence' || currentTab === 'suitability' || currentTab === 'hybrid') && (
        <AlgorithmsAndEvidencePages view={currentTab} />
      )}
      {(currentTab === 'recommendations' || currentTab === 'roadmap' || currentTab === 'report-center') && (
        <MigrationAndReportsPages view={currentTab} selectedAssessmentId={selectedAssessmentId} />
      )}
      {(currentTab === 'profile' || currentTab === 'admin' || currentTab === 'system-settings' || currentTab === 'about') && (
        <AccountAndAdminPages view={currentTab} user={user} />
      )}
      {currentTab === 'classical' && <ClassicalPkiPage />}
      {currentTab === 'pqc' && <PostQuantumPage />}
      {currentTab === 'benchmark' && <BenchmarkingPage />}
    </Layout>
  );
};

export default App;
